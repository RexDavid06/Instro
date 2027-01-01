from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import InstrumentViewSet, MusicianViewSet, BookingViewSet, MyProfileView, DashboardView, UploadAuthorizeView, DemoConfirmView, FeedbackView
router=DefaultRouter(); router.register('instruments',InstrumentViewSet,basename='instrument'); router.register('musicians',MusicianViewSet,basename='musician'); router.register('bookings',BookingViewSet,basename='booking')
urlpatterns=[path('',include(router.urls)),path('feedback/',FeedbackView.as_view()),path('musicians/me/profile/',MyProfileView.as_view()),path('dashboard/',DashboardView.as_view()),path('media/authorize/',UploadAuthorizeView.as_view()),path('media/demo/confirm/',DemoConfirmView.as_view())]
