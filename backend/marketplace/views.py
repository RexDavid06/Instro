import os, subprocess, tempfile, requests, logging
from django.utils import timezone
from django.http import Http404
from django.db.models import Q
from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.throttling import UserRateThrottle
from drf_spectacular.utils import extend_schema
from .models import Instrument, MusicianProfile, MusicianDemoVideo, Booking, Feedback, MAX_DEMO_UPLOAD_BYTES
from .location import haversine_km
from .serializers import InstrumentSerializer, MusicianSerializer, MusicianWriteSerializer, NearbyMusicianSearchSerializer, BookingSerializer, FeedbackSerializer, DashboardSerializer, UploadAuthorizeSerializer, UploadAuthorizationResultSerializer, DemoConfirmSerializer, DemoConfirmResultSerializer
from .storage import sign_upload, signed_read_url, StorageAuthorizationError, BASE, KEY
logger=logging.getLogger(__name__)
class IsMusician(permissions.BasePermission):
    def has_permission(self,r,v): return bool(r.user.is_authenticated and r.user.role=='musician' and not r.user.is_suspended)
class IsClient(permissions.BasePermission):
    message='Only clients can access this resource.'
    def has_permission(self,r,v): return bool(r.user.is_authenticated and r.user.role=='client' and not r.user.is_suspended)
class UploadThrottle(UserRateThrottle):
    rate='10/hour'

    def allow_request(self,request,view):
        self.key=self.get_cache_key(request,view)
        if self.key is None: return True
        self.history=self.cache.get(self.key,[])
        self.now=self.timer()
        while self.history and self.history[-1]<=self.now-self.duration:
            self.history.pop()
        return len(self.history)<self.num_requests

    def record_success(self):
        if self.key is None: return
        self.history.insert(0,self.now)
        self.cache.set(self.key,self.history,self.duration)

class FeedbackThrottle(UserRateThrottle):
    rate='5/hour'

class FeedbackView(APIView):
    permission_classes=[permissions.IsAuthenticated]
    throttle_classes=[FeedbackThrottle]

    def get(self,r):
        if r.user.is_suspended or r.user.role not in ('client','musician'): raise PermissionDenied()
        items=Feedback.objects.filter(user=r.user)
        return Response(FeedbackSerializer(items,many=True).data)

    def post(self,r):
        if r.user.is_suspended or r.user.role not in ('client','musician'): raise PermissionDenied()
        serializer=FeedbackSerializer(data=r.data)
        serializer.is_valid(raise_exception=True)
        item=serializer.save(user=r.user,role_snapshot=r.user.role)
        return Response(FeedbackSerializer(item).data,status=201)

class InstrumentViewSet(viewsets.ReadOnlyModelViewSet): queryset=Instrument.objects.filter(is_active=True); serializer_class=InstrumentSerializer; permission_classes=[permissions.AllowAny]
class MusicianViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class=MusicianSerializer; permission_classes=[IsClient]; search_fields=['user__display_name','primary_instrument__name','instruments__name','city','country']; ordering_fields=['created_at','years_experience']; ordering='-created_at'; filterset_fields=['primary_instrument__slug','country','city']
    def get_queryset(self):
        qs=MusicianProfile.objects.filter(is_active=True,user__role='musician',user__is_active=True,user__is_suspended=False,user__display_name__gt='',bio__gt='',city__gt='',country__gt='',instruments__isnull=False).select_related('user','primary_instrument').prefetch_related('instruments').distinct()
        min_years=self.request.query_params.get('min_years'); max_years=self.request.query_params.get('max_years')
        if min_years:
            try: qs=qs.filter(years_experience__gte=max(0,int(min_years)))
            except ValueError: raise ValidationError({'min_years':'Must be an integer.'})
        if max_years:
            try: qs=qs.filter(years_experience__lte=max(0,int(max_years)))
            except ValueError: raise ValidationError({'max_years':'Must be an integer.'})
        return qs
    def list(self,request,*a,**kw):
        qs=self.filter_queryset(self.get_queryset())
        return self._respond_with_distance(qs)

    @action(detail=False,methods=['post'],url_path='nearby')
    def nearby(self,request):
        serializer=NearbyMusicianSearchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data=serializer.validated_data
        qs=self.get_queryset()
        search=data.get('search','').strip()
        if search:
            qs=qs.filter(Q(user__display_name__icontains=search)|Q(primary_instrument__name__icontains=search)|Q(instruments__name__icontains=search)|Q(city__icontains=search)|Q(country__icontains=search)).distinct()
        instrument=data.get('instrument','').strip()
        if instrument:
            qs=qs.filter(primary_instrument__slug=instrument)
        city=data.get('city','').strip()
        if city:
            qs=qs.filter(city__icontains=city)
        if 'min_years' in data:
            qs=qs.filter(years_experience__gte=data['min_years'])
        radius=float(data['within_km']) if data.get('within_km') else None
        ordering=data.get('ordering','distance')
        if ordering!='distance':
            qs=qs.order_by(ordering,'pk')
        return self._respond_with_distance(qs,(float(data['latitude']),float(data['longitude'])),radius,ordering in ('distance',''))

    def _respond_with_distance(self,qs,origin=None,radius=None,nearest_first=False):
        self.distance_by_profile={}
        if origin is not None or radius is not None:
            rows=[]
            for profile in qs:
                distance=haversine_km(*origin,float(profile.latitude),float(profile.longitude)) if origin and profile.latitude is not None and profile.longitude is not None else None
                if distance is not None:
                    self.distance_by_profile[profile.pk]=distance
                if radius is None or (distance is not None and distance<=radius):
                    rows.append((profile,distance))
            if nearest_first:
                rows.sort(key=lambda item:(item[1] is None,item[1] if item[1] is not None else float('inf'),item[0].pk))
            qs=[profile for profile,_ in rows]
        page=self.paginate_queryset(qs)
        serializer=self.get_serializer(page,many=True,context={**self.get_serializer_context(),'distance_by_profile':self.distance_by_profile})
        return self.get_paginated_response(serializer.data)
    def retrieve(self,request,*a,**kw):
        obj=self.get_object()
        if not obj.is_complete: raise Http404
        return Response(self.get_serializer(obj).data)
class MyProfileView(APIView):
    permission_classes=[IsMusician]
    def get_profile(self,user): return MusicianProfile.objects.filter(user=user).first()
    @extend_schema(responses=MusicianSerializer(allow_null=True))
    def get(self,r):
        p=self.get_profile(r.user)
        return Response(MusicianSerializer(p).data if p else None)
    @extend_schema(request=MusicianWriteSerializer,responses=MusicianSerializer)
    def put(self,r):
        p=self.get_profile(r.user); s=MusicianWriteSerializer(instance=p,data=r.data,context={'request':r}); s.is_valid(raise_exception=True); p=s.save(); return Response(MusicianSerializer(p).data)
    patch=put
class BookingViewSet(viewsets.ModelViewSet):
    serializer_class=BookingSerializer; permission_classes=[permissions.IsAuthenticated]
    def get_permissions(self):
        if getattr(self,'action',None)=='create': return [IsClient()]
        return super().get_permissions()
    def get_queryset(self):
        u=self.request.user
        if getattr(self,'swagger_fake_view',False): return Booking.objects.none()
        if not u.is_authenticated: return Booking.objects.none()
        if u.is_suspended: return Booking.objects.none()
        if u.role=='client': return Booking.objects.filter(client=u).select_related('musician__user')
        if u.role=='musician': return Booking.objects.filter(musician__user=u).select_related('client','musician__user')
        return Booking.objects.none()
    def create(self,r,*a,**kw):
        if r.user.role!='client': raise PermissionDenied('Only clients may submit booking requests.')
        return super().create(r,*a,**kw)
    def update(self,r,*a,**kw): raise PermissionDenied('Booking details cannot be edited after submission.')
    partial_update=update
    def destroy(self,r,pk=None): raise PermissionDenied('Bookings are retained in booking history.')
    @action(detail=True,methods=['post'])
    def respond(self,r,pk=None):
        if r.user.role!='musician': raise PermissionDenied('Only the booked musician can respond.')
        b=self.get_object()
        if b.musician.user_id!=r.user.id: raise PermissionDenied()
        if b.status!='pending': raise ValidationError('Only pending requests can be answered.')
        decision=r.data.get('decision')
        if decision not in ('accepted','declined'): raise ValidationError({'decision':'Choose accepted or declined.'})
        b.status=decision; b.save(update_fields=['status','updated_at']); return Response(self.get_serializer(b).data)
    @action(detail=True,methods=['post'])
    def complete(self,r,pk=None):
        b=self.get_object()
        if b.status!='accepted': raise ValidationError('Only accepted bookings can be completed.')
        if b.event_date>timezone.localdate(): raise ValidationError('This booking cannot be completed before the event date.')
        b.status='completed'; b.save(update_fields=['status','updated_at']); return Response(self.get_serializer(b).data)
    @action(detail=True,methods=['post'])
    def cancel(self,r,pk=None):
        if r.user.role!='client': raise PermissionDenied('Only the client can cancel a request.')
        b=self.get_object()
        if b.client_id!=r.user.id: raise PermissionDenied()
        if b.status not in ('pending','accepted'): raise ValidationError('Only pending or accepted bookings can be cancelled.')
        b.status='cancelled'; b.save(update_fields=['status','updated_at']); return Response(self.get_serializer(b).data)
class DashboardView(APIView):
    serializer_class=DashboardSerializer
    permission_classes=[permissions.IsAuthenticated]
    @extend_schema(responses=DashboardSerializer)
    def get(self,r):
        u=r.user
        if u.is_suspended: raise PermissionDenied()
        if u.role=='musician':
            qs=Booking.objects.filter(musician__user=u); profile=MusicianProfile.objects.filter(user=u).first()
        else: qs=Booking.objects.filter(client=u); profile=None
        counts={key:qs.filter(status=key).count() for key,_ in Booking.Status.choices}
        data={'counts':counts,'total':qs.count(),'recent':BookingSerializer(qs.order_by('-created_at')[:5],many=True).data}
        if profile: data['profile_complete']=profile.is_complete; data['profile_id']=profile.id
        return Response(data)
class UploadAuthorizeView(APIView):
    serializer_class=UploadAuthorizeSerializer
    permission_classes=[IsMusician]
    throttle_classes=[UploadThrottle]
    def get_throttles(self):
        self.upload_throttle=UploadThrottle()
        return [self.upload_throttle]
    @extend_schema(request=UploadAuthorizeSerializer,responses=UploadAuthorizationResultSerializer)
    def post(self,r):
        name=r.data.get('filename',''); typ=r.data.get('content_type',''); kind=r.data.get('kind','demo')
        if kind=='demo':
            if typ not in ('video/mp4','video/webm','video/quicktime','video/ogg'): raise ValidationError({'content_type':'Use MP4, WebM, MOV, or Ogg video.'})
            bucket='musician-demos'
        elif kind=='avatar':
            if typ not in ('image/jpeg','image/png','image/webp'): raise ValidationError({'content_type':'Use JPEG, PNG, or WebP.'})
            bucket='musician-avatars'
        else: raise ValidationError({'kind':'Unknown upload type.'})
        try:
            path,url=sign_upload(bucket,name,typ,user_id=r.user.id)
        except StorageAuthorizationError as exc:
            logger.error('Media upload authorization failed: category=%s upstream_status=%s',exc.category,exc.upstream_status or 'none')
            detail='Uploads are not configured on the server. Please contact support.' if exc.category.endswith('_missing') else 'Storage could not authorize this upload. Please try again later.'
            return Response({'detail':detail},status=503)
        self.upload_throttle.record_success()
        return Response({'path':path,'signed_url':url,'bucket':bucket},status=201)
class DemoConfirmView(APIView):
    serializer_class=DemoConfirmSerializer
    permission_classes=[IsMusician]
    @extend_schema(request=DemoConfirmSerializer,responses=DemoConfirmResultSerializer)
    def post(self,r):
        path=r.data.get('path'); size=r.data.get('size_bytes'); typ=r.data.get('content_type')
        if not path or not path.startswith(f'users/{r.user.id}/') or typ not in ('video/mp4','video/webm','video/quicktime','video/ogg') or not isinstance(size,int) or size<=0 or size>MAX_DEMO_UPLOAD_BYTES: raise ValidationError('Invalid uploaded file metadata.')
        if not BASE or not KEY: raise ValidationError('Storage is not configured.')
        url=f'{BASE}/storage/v1/object/musician-demos/{path}'
        try:
            resp=requests.get(url,headers={'apikey':KEY,'Authorization':f'Bearer {KEY}'},stream=True,timeout=30)
            if resp.status_code!=200: raise ValidationError('Uploaded object could not be verified.')
            with tempfile.NamedTemporaryFile(suffix=os.path.splitext(path)[1]) as f:
                actual=0
                for chunk in resp.iter_content(1024*1024):
                    actual+=len(chunk)
                    if actual>MAX_DEMO_UPLOAD_BYTES: raise ValidationError('Video exceeds the 45 MB limit.')
                    f.write(chunk)
                f.flush()
                if actual==0 or abs(actual-size)>max(1024,size*.02): raise ValidationError('Uploaded file size did not match.')
                probe=os.getenv('FFPROBE_PATH','ffprobe')
                result=subprocess.run([probe,'-v','error','-show_entries','format=duration','-of','default=noprint_wrappers=1:nokey=1',f.name],capture_output=True,text=True,timeout=20)
                duration=float(result.stdout.strip()) if result.returncode==0 else 0
                if duration<=0 or duration>60: raise ValidationError('Video must be verifiably 1–60 seconds long.')
        except FileNotFoundError: raise ValidationError('Video verification is unavailable: install ffprobe on the backend host.')
        except (requests.RequestException,ValueError,subprocess.TimeoutExpired): raise ValidationError('Could not verify the uploaded video.')
        profile=MusicianProfile.objects.filter(user=r.user).first()
        if not profile: raise ValidationError('Save your musician profile first.')
        MusicianDemoVideo.objects.update_or_create(profile=profile,defaults={'storage_path':path,'content_type':typ or 'video/mp4','size_bytes':actual,'duration_seconds':int(duration)})
        return Response({'url':signed_read_url(path),'duration_seconds':int(duration)},status=201)
