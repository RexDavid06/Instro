from rest_framework import serializers
from decimal import Decimal
from .models import Instrument, MusicianProfile, Booking, Feedback, MAX_DEMO_UPLOAD_BYTES
class InstrumentSerializer(serializers.ModelSerializer):
    class Meta: model=Instrument; fields=['id','name','slug']

class FeedbackSerializer(serializers.ModelSerializer):
    class Meta:
        model=Feedback
        fields=['id','user','role_snapshot','category','subject','description','page_url','device_info','status','admin_notes','created_at','updated_at']
        read_only_fields=['id','user','role_snapshot','status','admin_notes','created_at','updated_at']
    def validate_subject(self,value):
        value=value.strip()
        if not value: raise serializers.ValidationError('Enter a subject.')
        return value
    def validate_description(self,value):
        value=value.strip()
        if not value: raise serializers.ValidationError('Enter a description.')
        return value
    def to_representation(self,instance):
        data=super().to_representation(instance)
        request=self.context.get('request')
        if not (request and getattr(request.user,'is_staff',False)): data.pop('admin_notes',None)
        return data
class MusicianSerializer(serializers.ModelSerializer):
    display_name=serializers.CharField(source='user.display_name',read_only=True)
    instruments=InstrumentSerializer(many=True,read_only=True)
    primary_instrument=InstrumentSerializer(read_only=True)
    demo_video_url=serializers.SerializerMethodField()
    distance_km=serializers.SerializerMethodField()
    profile_complete=serializers.BooleanField(source='is_complete',read_only=True)
    class Meta: model=MusicianProfile; fields=['id','display_name','instruments','primary_instrument','years_experience','bio','city','country','avatar_url','created_at','profile_complete','demo_video_url','distance_km']
    def get_distance_km(self,obj):
        distance=(self.context.get('distance_by_profile') or {}).get(obj.pk)
        return round(distance,1) if distance is not None else None
    def get_demo_video_url(self,obj) -> str | None:
        if self.context.get('view') and getattr(self.context['view'],'action',None) in ('list','nearby'): return None
        if not hasattr(obj,'demo_video'): return None
        from .storage import signed_read_url
        return signed_read_url(obj.demo_video.storage_path)
class MusicianWriteSerializer(serializers.ModelSerializer):
    instrument_ids=serializers.PrimaryKeyRelatedField(queryset=Instrument.objects.filter(is_active=True),many=True,write_only=True)
    primary_instrument_id=serializers.PrimaryKeyRelatedField(source='primary_instrument',queryset=Instrument.objects.filter(is_active=True),write_only=True)
    display_name=serializers.CharField(write_only=True,max_length=120)
    class Meta: model=MusicianProfile; fields=['display_name','instrument_ids','primary_instrument_id','years_experience','bio','city','country','avatar_url','latitude','longitude']
    def validate_avatar_url(self,value):
        if not value: return value
        from .storage import BASE
        expected=f"{BASE}/storage/v1/object/public/musician-avatars/users/{self.context['request'].user.id}/"
        if not BASE or not value.startswith(expected): raise serializers.ValidationError('Choose a profile image uploaded to your Instro media account.')
        return value
    def validate(self,data):
        instruments=data.get('instrument_ids',list(self.instance.instruments.all()) if self.instance else [])
        primary=data.get('primary_instrument',self.instance.primary_instrument if self.instance else None)
        if primary and primary not in instruments: raise serializers.ValidationError({'instrument_ids':'Include your primary instrument in the selected instruments.'})
        latitude=data.get('latitude',self.instance.latitude if self.instance else None)
        longitude=data.get('longitude',self.instance.longitude if self.instance else None)
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError({'latitude':'Set both location coordinates, or clear both.'})
        if latitude is not None and (not -90 <= latitude <= 90 or not -180 <= longitude <= 180):
            raise serializers.ValidationError({'latitude':'Enter valid latitude and longitude values.'})
        return data
    def create(self,data):
        instruments=data.pop('instrument_ids'); display=data.pop('display_name'); profile=MusicianProfile.objects.create(user=self.context['request'].user,**data); profile.instruments.set(instruments); profile.musicianinstrument_set.filter(instrument=profile.primary_instrument).update(is_primary=True); profile.user.display_name=display; profile.user.save(update_fields=['display_name']); return profile
    def update(self,instance,data):
        instruments=data.pop('instrument_ids',None); display=data.pop('display_name',None)
        for k,v in data.items(): setattr(instance,k,v)
        instance.save()
        if instruments is not None: instance.instruments.set(instruments)
        instance.musicianinstrument_set.update(is_primary=False); instance.musicianinstrument_set.filter(instrument=instance.primary_instrument).update(is_primary=True)
        if display is not None: instance.user.display_name=display; profile=instance.user; profile.save(update_fields=['display_name'])
        return instance

class NearbyMusicianSearchSerializer(serializers.Serializer):
    latitude=serializers.DecimalField(max_digits=9,decimal_places=6,min_value=-90,max_value=90)
    longitude=serializers.DecimalField(max_digits=9,decimal_places=6,min_value=-180,max_value=180)
    search=serializers.CharField(required=False,allow_blank=True,max_length=120)
    instrument=serializers.SlugField(required=False,allow_blank=True,max_length=80)
    city=serializers.CharField(required=False,allow_blank=True,max_length=100)
    min_years=serializers.IntegerField(required=False,min_value=0,max_value=80)
    within_km=serializers.ChoiceField(choices=['','5','10','25','50'],required=False,allow_blank=True)
    ordering=serializers.ChoiceField(choices=['distance','-created_at','years_experience','-years_experience'],required=False)

class BookingSerializer(serializers.ModelSerializer):
    musician_name=serializers.CharField(source='musician.user.display_name',read_only=True)
    musician_id=serializers.IntegerField(write_only=True)
    offered_fee=serializers.DecimalField(max_digits=12,decimal_places=2,min_value=Decimal('0.01'),required=True,allow_null=False)
    currency=serializers.ChoiceField(choices=Booking.Currency.choices,required=False,default=Booking.Currency.NGN)
    class Meta: model=Booking; fields=['id','musician_id','musician_name','client_name','event_name','event_type','event_date','start_time','end_time','location','notes','offered_fee','currency','status','created_at','updated_at']; read_only_fields=['status','created_at','updated_at']
    def validate_offered_fee(self,value):
        if not value.is_finite() or value<=Decimal('0.00'): raise serializers.ValidationError('Enter a valid offered fee greater than zero.')
        return value
    def validate(self,data):
        request=self.context['request']; musician=data.pop('musician_id',None)
        if request.user.role!='client': raise serializers.ValidationError('Only clients can create bookings.')
        if musician is None: raise serializers.ValidationError({'musician_id':'This field is required.'})
        try: profile=MusicianProfile.objects.select_related('user').get(pk=musician,is_active=True,user__role='musician',user__is_active=True,user__is_suspended=False)
        except MusicianProfile.DoesNotExist: raise serializers.ValidationError({'musician_id':'Musician is unavailable.'})
        if profile.user_id==request.user.id: raise serializers.ValidationError('You cannot book yourself.')
        if not profile.is_complete: raise serializers.ValidationError({'musician_id':'This musician is not currently available for bookings.'})
        data['musician']=profile
        if data['end_time']<=data['start_time']: raise serializers.ValidationError({'end_time':'End time must be after start time.'})
        return data
    def create(self,data): return Booking.objects.create(client=self.context['request'].user,**data)

class DashboardSerializer(serializers.Serializer):
    counts=serializers.DictField(child=serializers.IntegerField())
    total=serializers.IntegerField()
    recent=BookingSerializer(many=True)
    profile_complete=serializers.BooleanField(required=False)
    profile_id=serializers.IntegerField(required=False)
class UploadAuthorizeSerializer(serializers.Serializer):
    filename=serializers.CharField(max_length=180)
    content_type=serializers.CharField(max_length=100)
    kind=serializers.ChoiceField(choices=['demo','avatar'])
class UploadAuthorizationResultSerializer(serializers.Serializer):
    path=serializers.CharField()
    signed_url=serializers.URLField(allow_null=True)
    bucket=serializers.CharField()
class DemoConfirmSerializer(serializers.Serializer):
    path=serializers.CharField()
    size_bytes=serializers.IntegerField(min_value=1,max_value=MAX_DEMO_UPLOAD_BYTES)
    content_type=serializers.ChoiceField(choices=['video/mp4','video/webm','video/quicktime','video/ogg'])
class DemoConfirmResultSerializer(serializers.Serializer):
    url=serializers.URLField(allow_null=True)
    duration_seconds=serializers.IntegerField()
