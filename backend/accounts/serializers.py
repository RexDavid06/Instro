from rest_framework import serializers
from .models import User
class UserSerializer(serializers.ModelSerializer):
    google_linked=serializers.SerializerMethodField()
    def get_google_linked(self,obj): return bool(obj.google_sub)
    class Meta: model=User; fields=['id','username','email','display_name','role','google_linked']; read_only_fields=['role','google_linked']
class RegisterSerializer(serializers.ModelSerializer):
    password=serializers.CharField(write_only=True,min_length=8)
    class Meta: model=User; fields=['id','username','email','password','display_name','role']
    def create(self,data):
        password=data.pop('password'); user=User(**data); user.set_password(password); user.save(); return user

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
class EmailTokenSerializer(TokenObtainPairSerializer):
    email=serializers.EmailField(write_only=True)

    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.fields.pop(self.username_field,None)

    def validate(self,attrs):
        email=attrs.pop('email')
        found=User.objects.filter(email__iexact=email).values_list('username',flat=True).first()
        if found:
            attrs[self.username_field]=found
        else:
            # Preserve the normal invalid-credentials response for unknown email addresses.
            attrs[self.username_field]=email
        return super().validate(attrs)
