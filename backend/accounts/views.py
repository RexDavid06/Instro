from rest_framework import generics, permissions, serializers
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .models import User
from .serializers import RegisterSerializer, UserSerializer, EmailOrUsernameTokenSerializer
from drf_spectacular.utils import extend_schema
class AuthThrottle(AnonRateThrottle): rate='10/minute'
class TokenLoginView(TokenObtainPairView):
    serializer_class=EmailOrUsernameTokenSerializer; permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
class TokenRefreshThrottledView(TokenRefreshView):
    permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
class RegisterView(generics.CreateAPIView):
    serializer_class=RegisterSerializer; permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
    def perform_create(self,serializer):
        user=serializer.save()
        if user.role=='musician':
            from marketplace.models import MusicianProfile
            MusicianProfile.objects.create(user=user,primary_instrument_id=1,bio='',city='',country='')
class MeView(APIView):
    serializer_class=UserSerializer
    permission_classes=[permissions.IsAuthenticated]
    @extend_schema(responses=UserSerializer)
    def get(self,request): return Response(UserSerializer(request.user).data)
    @extend_schema(request=UserSerializer,responses=UserSerializer)
    def patch(self,request):
        s=UserSerializer(request.user,data=request.data,partial=True); s.is_valid(raise_exception=True); s.save(); return Response(s.data)
