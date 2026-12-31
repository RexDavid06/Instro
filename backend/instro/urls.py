from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from accounts.views import RegisterView, GoogleAuthView, GoogleLinkView, MeView, TokenLoginView, TokenRefreshThrottledView
urlpatterns=[path('admin/',admin.site.urls),path('api/v1/auth/register/',RegisterView.as_view()),path('api/v1/auth/google/',GoogleAuthView.as_view()),path('api/v1/auth/google/link/',GoogleLinkView.as_view()),path('api/v1/auth/token/',TokenLoginView.as_view()),path('api/v1/auth/token/refresh/',TokenRefreshThrottledView.as_view()),path('api/v1/auth/me/',MeView.as_view()),path('api/v1/',include('marketplace.urls')),path('api/schema/',SpectacularAPIView.as_view(),name='schema'),path('api/docs/',SpectacularSwaggerView.as_view(url_name='schema'),name='swagger-ui')]
