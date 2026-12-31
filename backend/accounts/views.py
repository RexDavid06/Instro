import os
import re
import logging
from django.db import IntegrityError, transaction
from rest_framework import generics, permissions, serializers, status
from rest_framework.throttling import AnonRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from rest_framework_simplejwt.tokens import RefreshToken
from .models import User
from .serializers import RegisterSerializer, UserSerializer, EmailTokenSerializer
from drf_spectacular.utils import extend_schema
class AuthThrottle(AnonRateThrottle): rate='10/minute'
logger=logging.getLogger(__name__)

class GoogleMusicianSetupUnavailable(Exception):
    pass

class GoogleAccountConflict(Exception):
    pass

class GoogleRoleRequired(Exception):
    pass

def verify_google_credential(credential,client_id):
    from google.auth.transport.requests import Request as GoogleRequest
    from google.oauth2 import id_token
    return id_token.verify_oauth2_token(credential,GoogleRequest(),audience=client_id)

class TokenLoginView(TokenObtainPairView):
    serializer_class=EmailTokenSerializer; permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
class TokenRefreshThrottledView(TokenRefreshView):
    permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
class RegisterView(generics.CreateAPIView):
    serializer_class=RegisterSerializer; permission_classes=[permissions.AllowAny]; throttle_classes=[AuthThrottle]
    def perform_create(self,serializer):
        user=serializer.save()
        if user.role=='musician':
            from marketplace.models import MusicianProfile
            MusicianProfile.objects.create(user=user,primary_instrument_id=1,bio='',city='',country='')

class GoogleAuthSerializer(serializers.Serializer):
    credential=serializers.CharField(trim_whitespace=True)
    role=serializers.ChoiceField(choices=User.Role.choices,required=False)

@transaction.atomic
def get_or_create_google_user(claims,role=None):
    subject=claims['sub']
    email=claims['email'].strip().lower()
    user=User.objects.filter(google_sub=subject).first()
    email_matches=list(User.objects.filter(email__iexact=email).order_by('pk')[:2])
    email_user=email_matches[0] if email_matches else None
    if len(email_matches)>1:
        raise GoogleAccountConflict
    if user and email_user and user.pk!=email_user.pk:
        raise GoogleAccountConflict
    created=False
    if user is None:
        if email_user:
            if email_user.google_sub and email_user.google_sub!=subject:
                raise GoogleAccountConflict
            user=email_user
            user.google_sub=subject
            user.save(update_fields=['google_sub'])
        else:
            if role is None:
                raise GoogleRoleRequired
            base=re.sub(r'[^a-zA-Z0-9@.+_-]','',email.split('@',1)[0])[:130] or 'googleuser'
            username=base
            suffix=1
            while User.objects.filter(username__iexact=username).exists():
                username=f'{base[:140-len(str(suffix))]}{suffix}'
                suffix+=1
            display_name=(claims.get('name') or email.split('@',1)[0])[:120]
            user=User.objects.create_user(username=username,email=email,display_name=display_name,role=role,google_sub=subject)
            created=True

    if user.role==User.Role.MUSICIAN:
        from marketplace.models import Instrument, MusicianProfile
        if not MusicianProfile.objects.filter(user=user).exists():
            instrument=Instrument.objects.filter(is_active=True).order_by('pk').first()
            if instrument is None:
                raise GoogleMusicianSetupUnavailable
            MusicianProfile.objects.get_or_create(
                user=user,
                defaults={
                    'primary_instrument':instrument,
                    'bio':'',
                    'city':'',
                    'country':'',
                },
            )
    return user,created

class GoogleAuthView(APIView):
    permission_classes=[permissions.AllowAny]
    throttle_classes=[AuthThrottle]
    serializer_class=GoogleAuthSerializer

    def post(self,request):
        serializer=self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        client_id=os.getenv('GOOGLE_CLIENT_ID','').strip()
        if not client_id:
            return Response({'detail':'Google sign-in is not configured.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            claims=verify_google_credential(serializer.validated_data['credential'],client_id)
        except ValueError:
            return Response({'detail':'Google credential is invalid or expired.'},status=status.HTTP_400_BAD_REQUEST)
        except ImportError:
            return Response({'detail':'Google sign-in is unavailable on this server.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception:
            return Response({'detail':'Google sign-in could not be verified right now.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)

        subject=claims.get('sub')
        email=claims.get('email')
        if not subject or not email or claims.get('email_verified') is not True:
            return Response({'detail':'Google must provide a verified email address.'},status=status.HTTP_400_BAD_REQUEST)

        try:
            user,created=get_or_create_google_user(claims,serializer.validated_data.get('role'))
        except GoogleMusicianSetupUnavailable:
            return Response({'detail':'Musician registration is temporarily unavailable. Please try again later.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except GoogleRoleRequired:
            return Response({'detail':'Choose an account role to create a new Instro account.'},status=status.HTTP_400_BAD_REQUEST)
        except GoogleAccountConflict:
            return Response({'detail':'This Google identity conflicts with an existing Instro account. Sign in to that account and connect Google from account settings.'},status=status.HTTP_409_CONFLICT)
        except IntegrityError:
            logger.exception('Google sign-in could not complete account setup.')
            return Response({'detail':'Google sign-in could not complete account setup. Please try again.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception:
            logger.exception('Unexpected error while completing Google sign-in.')
            return Response({'detail':'Google sign-in could not be completed right now.'},status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        if not user.is_active or user.is_suspended:
            return Response({'detail':'This account is unavailable.'},status=status.HTTP_403_FORBIDDEN)
        refresh=RefreshToken.for_user(user)
        return Response({'access':str(refresh.access_token),'refresh':str(refresh),'user':UserSerializer(user).data,'created':created})

class GoogleLinkView(APIView):
    permission_classes=[permissions.IsAuthenticated]
    throttle_classes=[AuthThrottle]
    serializer_class=GoogleAuthSerializer

    def post(self,request):
        serializer=self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        client_id=os.getenv('GOOGLE_CLIENT_ID','').strip()
        if not client_id:
            return Response({'detail':'Google sign-in is not configured.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            claims=verify_google_credential(serializer.validated_data['credential'],client_id)
        except ValueError:
            return Response({'detail':'Google credential is invalid or expired.'},status=status.HTTP_400_BAD_REQUEST)
        except ImportError:
            return Response({'detail':'Google sign-in is unavailable on this server.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        except Exception:
            return Response({'detail':'Google sign-in could not be verified right now.'},status=status.HTTP_503_SERVICE_UNAVAILABLE)
        email=(claims.get('email') or '').strip().lower()
        if not claims.get('sub') or not email or claims.get('email_verified') is not True:
            return Response({'detail':'Google must provide a verified email address.'},status=status.HTTP_400_BAD_REQUEST)
        if not request.user.email or request.user.email.lower()!=email:
            return Response({'detail':'Sign in with the Google account that matches your Instro email.'},status=status.HTTP_400_BAD_REQUEST)
        linked=User.objects.filter(google_sub=claims['sub']).exclude(pk=request.user.pk).exists()
        if linked or (request.user.google_sub and request.user.google_sub!=claims['sub']):
            return Response({'detail':'This Google account is already linked to another Instro account.'},status=status.HTTP_409_CONFLICT)
        request.user.google_sub=claims['sub']
        request.user.save(update_fields=['google_sub'])
        return Response(UserSerializer(request.user).data)

class MeView(APIView):
    serializer_class=UserSerializer
    permission_classes=[permissions.IsAuthenticated]
    @extend_schema(responses=UserSerializer)
    def get(self,request): return Response(UserSerializer(request.user).data)
    @extend_schema(request=UserSerializer,responses=UserSerializer)
    def patch(self,request):
        s=UserSerializer(request.user,data=request.data,partial=True); s.is_valid(raise_exception=True); s.save(); return Response(s.data)
