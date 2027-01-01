from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

MAX_DEMO_UPLOAD_BYTES=45*1024*1024

class Instrument(models.Model):
    name=models.CharField(max_length=80,unique=True)
    slug=models.SlugField(unique=True)
    is_active=models.BooleanField(default=True)
    class Meta: ordering=['name']
    def __str__(self): return self.name

class MusicianProfile(models.Model):
    user=models.OneToOneField(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='musician_profile')
    instruments=models.ManyToManyField(Instrument,through='MusicianInstrument',related_name='musicians')
    primary_instrument=models.ForeignKey(Instrument,on_delete=models.PROTECT,related_name='primary_profiles')
    years_experience=models.PositiveSmallIntegerField(default=0)
    bio=models.TextField(max_length=2000)
    city=models.CharField(max_length=100)
    country=models.CharField(max_length=100)
    latitude=models.DecimalField(max_digits=9,decimal_places=6,null=True,blank=True)
    longitude=models.DecimalField(max_digits=9,decimal_places=6,null=True,blank=True)
    avatar_url=models.URLField(blank=True)
    is_active=models.BooleanField(default=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta: indexes=[models.Index(fields=['is_active','-created_at']),models.Index(fields=['country','city'])]
    @property
    def is_complete(self): return bool(self.user.display_name and self.primary_instrument_id and self.bio and self.city and self.country and self.instruments.exists())
    def __str__(self): return f'{self.user} — {self.primary_instrument}'

class MusicianInstrument(models.Model):
    profile=models.ForeignKey(MusicianProfile,on_delete=models.CASCADE)
    instrument=models.ForeignKey(Instrument,on_delete=models.PROTECT)
    is_primary=models.BooleanField(default=False)
    class Meta:
        constraints=[models.UniqueConstraint(fields=['profile','instrument'],name='unique_musician_instrument'),models.UniqueConstraint(fields=['profile'],condition=Q(is_primary=True),name='one_primary_per_musician')]
    def clean(self):
        if self.is_primary and self.profile.primary_instrument_id != self.instrument_id: raise ValidationError('Primary instrument must match musician profile.')

class MusicianDemoVideo(models.Model):
    profile=models.OneToOneField(MusicianProfile,on_delete=models.CASCADE,related_name='demo_video')
    storage_path=models.CharField(max_length=500)
    content_type=models.CharField(max_length=100)
    size_bytes=models.PositiveBigIntegerField()
    duration_seconds=models.PositiveSmallIntegerField()
    created_at=models.DateTimeField(auto_now_add=True)
    def clean(self):
        if self.duration_seconds>60: raise ValidationError('Demo videos cannot exceed 60 seconds.')
        if self.size_bytes>MAX_DEMO_UPLOAD_BYTES: raise ValidationError('Video exceeds the 45 MB limit.')

class Booking(models.Model):
    class Status(models.TextChoices):
        PENDING='pending','Pending'; ACCEPTED='accepted','Accepted'; DECLINED='declined','Declined'; CANCELLED='cancelled','Cancelled'; COMPLETED='completed','Completed'
    class Currency(models.TextChoices):
        NGN='NGN','Nigerian Naira (₦)'; GHS='GHS','Ghanaian Cedi (₵)'; KES='KES','Kenyan Shilling (KSh)'; ZAR='ZAR','South African Rand (R)'; USD='USD','US Dollar ($)'; GBP='GBP','British Pound (£)'; EUR='EUR','Euro (€)'
    class EventType(models.TextChoices):
        CHURCH='church_service','Church service'; WEDDING='wedding','Wedding'; BIRTHDAY='birthday','Birthday'; CONCERT='concert','Concert'; CORPORATE='corporate_event','Corporate event'; RECORDING='recording_session','Recording session'; REHEARSAL='rehearsal','Rehearsal'; PRIVATE='private_event','Private event'; OTHER='other','Other'
    client=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='client_bookings')
    musician=models.ForeignKey(MusicianProfile,on_delete=models.PROTECT,related_name='bookings')
    client_name=models.CharField(max_length=120)
    event_name=models.CharField(max_length=160)
    event_type=models.CharField(max_length=32,choices=EventType.choices)
    event_date=models.DateField()
    start_time=models.TimeField()
    end_time=models.TimeField()
    location=models.CharField(max_length=240)
    notes=models.TextField(max_length=2000,blank=True)
    offered_fee=models.DecimalField(max_digits=12,decimal_places=2,null=True,blank=True,validators=[MinValueValidator(Decimal('0.01'))])
    currency=models.CharField(max_length=3,choices=Currency.choices,default=Currency.NGN)
    status=models.CharField(max_length=12,choices=Status.choices,default=Status.PENDING)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)
    class Meta:
        ordering=['-created_at']
        indexes=[models.Index(fields=['client','-created_at']),models.Index(fields=['musician','status'])]
        constraints=[models.CheckConstraint(condition=Q(offered_fee__isnull=True)|Q(offered_fee__gte=Decimal('0.01')),name='booking_offered_fee_positive')]
    def clean(self):
        if self.start_time and self.end_time and self.end_time<=self.start_time: raise ValidationError({'end_time':'End time must be after start time.'})
        if self.event_date and self.event_date<timezone.localdate(): raise ValidationError({'event_date':'Event date must be today or later.'})
        if self.offered_fee is not None and self.offered_fee<Decimal('0.01'): raise ValidationError({'offered_fee':'Offered fee must be greater than zero.'})

class Feedback(models.Model):
    class Category(models.TextChoices):
        BUG='bug_report','Bug Report'
        FEATURE='feature_suggestion','Feature Suggestion'
        GENERAL='general_feedback','General Feedback'
        SAFETY='user_safety_report','User or Safety Report'
    class Status(models.TextChoices):
        NEW='new','New'
        REVIEWING='reviewing','Reviewing'
        PLANNED='planned','Planned'
        RESOLVED='resolved','Resolved'
        REJECTED='rejected','Rejected'

    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name='feedback_submissions')
    role_snapshot=models.CharField(max_length=12,choices=[('client','Client'),('musician','Musician')])
    category=models.CharField(max_length=24,choices=Category.choices)
    subject=models.CharField(max_length=160)
    description=models.TextField(max_length=5000)
    page_url=models.CharField(max_length=500,blank=True)
    device_info=models.CharField(max_length=500,blank=True)
    status=models.CharField(max_length=12,choices=Status.choices,default=Status.NEW)
    admin_notes=models.TextField(blank=True)
    created_at=models.DateTimeField(auto_now_add=True)
    updated_at=models.DateTimeField(auto_now=True)

    class Meta:
        ordering=['-created_at']
        indexes=[models.Index(fields=['user','-created_at']),models.Index(fields=['status','-created_at'])]
        constraints=[models.CheckConstraint(condition=~models.Q(subject=''),name='feedback_subject_not_empty'),models.CheckConstraint(condition=~models.Q(description=''),name='feedback_description_not_empty')]

    def __str__(self): return self.subject
