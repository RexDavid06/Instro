from django.contrib.auth.models import AbstractUser
from django.db import models
class User(AbstractUser):
    class Role(models.TextChoices):
        MUSICIAN='musician','Musician'
        CLIENT='client','Client'
    role=models.CharField(max_length=12,choices=Role.choices)
    display_name=models.CharField(max_length=120,blank=True)
    is_suspended=models.BooleanField(default=False)
    google_sub=models.CharField(max_length=255,blank=True,null=True,unique=True)
    def __str__(self): return self.display_name or self.username
