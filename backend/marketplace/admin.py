from django.contrib import admin
from .models import Instrument, MusicianProfile, MusicianInstrument, MusicianDemoVideo, Booking, Feedback
@admin.register(Instrument)
class InstrumentAdmin(admin.ModelAdmin):
    list_display=('name','slug','is_active')
    list_filter=('is_active',)
    search_fields=('name','slug')
    ordering=('name',)
    prepopulated_fields={'slug':('name',)}

class MusicianInstrumentInline(admin.TabularInline):
    model=MusicianInstrument
    extra=0
    autocomplete_fields=('instrument',)

@admin.register(MusicianProfile)
class MusicianProfileAdmin(admin.ModelAdmin):
    list_display=('user','primary_instrument','city','country','years_experience','is_active','created_at')
    list_filter=('is_active','primary_instrument','country')
    search_fields=('user__username','user__email','user__display_name','city','country')
    ordering=('-created_at',)
    date_hierarchy='created_at'
    list_select_related=('user','primary_instrument')
    readonly_fields=('created_at','updated_at')
    autocomplete_fields=('user','primary_instrument')
    inlines=[MusicianInstrumentInline]

@admin.register(MusicianDemoVideo)
class MusicianDemoVideoAdmin(admin.ModelAdmin):
    list_display=('profile','content_type','duration_seconds','size_bytes','created_at')
    search_fields=('profile__user__username','profile__user__email','profile__user__display_name')
    ordering=('-created_at',)
    date_hierarchy='created_at'
    list_select_related=('profile','profile__user')
    readonly_fields=('profile','content_type','size_bytes','duration_seconds','created_at')
    exclude=('storage_path',)

@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display=('event_name','client_name','client','musician','event_date','event_type','offered_fee','currency','status','created_at')
    list_filter=('status','event_type','event_date')
    search_fields=('event_name','client_name','location','client__username','client__email','musician__user__username','musician__user__email','musician__user__display_name')
    ordering=('-created_at',)
    date_hierarchy='created_at'
    list_select_related=('client','musician','musician__user')
    readonly_fields=('created_at','updated_at')
    autocomplete_fields=('client','musician')

@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display=('subject','user','role_snapshot','category','status','created_at')
    list_filter=('category','role_snapshot','status','created_at')
    search_fields=('subject','description','user__username','user__email')
    ordering=('-created_at',)
    date_hierarchy='created_at'
    list_select_related=('user',)
    readonly_fields=('user','role_snapshot','category','subject','description','page_url','device_info','created_at','updated_at')
    fields=('user','role_snapshot','category','subject','description','page_url','device_info','status','admin_notes','created_at','updated_at')
    list_editable=('status',)
