from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
@admin.register(User)
class InstroUserAdmin(UserAdmin):
    fieldsets=UserAdmin.fieldsets+(('Instro',{'fields':('role','display_name','is_suspended')}),)
    add_fieldsets=UserAdmin.add_fieldsets+(('Instro',{'fields':('email','role','display_name','is_suspended')}),)
    list_display=('username','email','display_name','role','is_staff','is_active','is_suspended','date_joined')
    list_filter=('role','is_staff','is_active','is_suspended','date_joined')
    search_fields=('username','email','display_name')
    ordering=('username',)
    list_select_related=True
