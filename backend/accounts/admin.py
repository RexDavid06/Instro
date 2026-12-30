from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
@admin.register(User)
class InstroUserAdmin(UserAdmin):
    fieldsets=UserAdmin.fieldsets+(('Instro',{'fields':('role','display_name','is_suspended')}),)
    list_display=('username','email','display_name','role','is_active','is_suspended')
    list_filter=('role','is_active','is_suspended')
