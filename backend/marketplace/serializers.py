from rest_framework import serializers
from .models import Instrument, MusicianProfile, Booking, MAX_DEMO_UPLOAD_BYTES
class InstrumentSerializer(serializers.ModelSerializer):
    class Meta: model=Instrument; fields=['id','name','slug']
class MusicianSerializer(serializers.ModelSerializer):
    display_name=serializers.CharField(source='user.display_name',read_only=True)
    instruments=InstrumentSerializer(many=True,read_only=True)
    primary_instrument=InstrumentSerializer(read_only=True)
    demo_video_url=serializers.SerializerMethodField()
    profile_complete=serializers.BooleanField(source='is_complete',read_only=True)
    class Meta: model=MusicianProfile; fields=['id','display_name','instruments','primary_instrument','years_experience','bio','city','country','avatar_url','created_at','profile_complete','demo_video_url']
    def get_demo_video_url(self,obj) -> str | None:
        if self.context.get('view') and getattr(self.context['view'],'action',None)=='list': return None
        if not hasattr(obj,'demo_video'): return None
        from .storage import signed_read_url
        return signed_read_url(obj.demo_video.storage_path)
class MusicianWriteSerializer(serializers.ModelSerializer):
    instrument_ids=serializers.PrimaryKeyRelatedField(queryset=Instrument.objects.filter(is_active=True),many=True,write_only=True)
    primary_instrument_id=serializers.PrimaryKeyRelatedField(source='primary_instrument',queryset=Instrument.objects.filter(is_active=True),write_only=True)
    display_name=serializers.CharField(write_only=True,max_length=120)
    class Meta: model=MusicianProfile; fields=['display_name','instrument_ids','primary_instrument_id','years_experience','bio','city','country','avatar_url']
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
class BookingSerializer(serializers.ModelSerializer):
    musician_name=serializers.CharField(source='musician.user.display_name',read_only=True)
    musician_id=serializers.IntegerField(write_only=True)
    class Meta: model=Booking; fields=['id','musician_id','musician_name','client_name','event_name','event_type','event_date','start_time','end_time','location','notes','status','created_at','updated_at']; read_only_fields=['status','created_at','updated_at']
    def validate(self,data):
        request=self.context['request']; musician=data.pop('musician_id',None)
        if request.user.role!='client': raise serializers.ValidationError('Only clients can create bookings.')
        if musician is None: raise serializers.ValidationError({'musician_id':'This field is required.'})
        try: profile=MusicianProfile.objects.select_related('user').get(pk=musician,is_active=True,user__is_active=True,user__is_suspended=False)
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
