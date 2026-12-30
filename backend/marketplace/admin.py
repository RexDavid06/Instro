from django.contrib import admin
from .models import Instrument, MusicianProfile, MusicianInstrument, MusicianDemoVideo, Booking
@admin.register(Instrument)
class InstrumentAdmin(admin.ModelAdmin): list_display=('name','slug','is_active'); prepopulated_fields={'slug':('name',)}; search_fields=('name',)
class MusicianInstrumentInline(admin.TabularInline): model=MusicianInstrument; extra=0
@admin.register(MusicianProfile)
class MusicianProfileAdmin(admin.ModelAdmin): list_display=('user','primary_instrument','city','country','is_active','created_at'); list_filter=('is_active','primary_instrument','country'); search_fields=('user__display_name','city','country'); inlines=[MusicianInstrumentInline]
@admin.register(MusicianDemoVideo)
class MusicianDemoVideoAdmin(admin.ModelAdmin): list_display=('profile','duration_seconds','size_bytes','created_at')
@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin): list_display=('event_name','client','musician','event_date','status','created_at'); list_filter=('status','event_type','event_date'); search_fields=('event_name','client_name','musician__user__display_name')
