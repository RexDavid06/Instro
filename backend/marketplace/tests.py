from datetime import timedelta
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction
from rest_framework.test import APITestCase
from unittest.mock import patch
from accounts.models import User
from .models import Instrument, MusicianProfile, MusicianInstrument
class InstroApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client.defaults['REMOTE_ADDR']='127.0.0.1'
        self.piano=Instrument.objects.create(name='Piano',slug='piano'); self.drums=Instrument.objects.create(name='Drums',slug='drums')
        self.musician=User.objects.create_user(username='keys@example.com',email='keys@example.com',password='StrongPassword#8',role='musician',display_name='Keys Pro')
        self.profile=MusicianProfile.objects.create(user=self.musician,primary_instrument=self.piano,years_experience=8,bio='Experienced pianist for live events and recording sessions.',city='Accra',country='Ghana'); self.profile.instruments.set([self.piano,self.drums]); MusicianInstrument.objects.filter(profile=self.profile,instrument=self.piano).update(is_primary=True)
        self.client_user=User.objects.create_user(username='client@example.com',email='client@example.com',password='StrongPassword#8',role='client',display_name='Event Host'); self.other=User.objects.create_user(username='other@example.com',email='other@example.com',password='StrongPassword#8',role='client',display_name='Other Host')
    def auth(self,user):
        response=self.client.post('/api/v1/auth/token/',{'email':user.email,'password':'StrongPassword#8'},format='json'); self.assertEqual(response.status_code,200); self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    def payload(self): return {'musician_id':self.profile.id,'client_name':'Event Host','event_name':'Evening session','event_type':'concert','event_date':(timezone.localdate()+timedelta(days=5)).isoformat(),'start_time':'18:00','end_time':'21:00','location':'Accra Arts Centre','notes':'Bring a keyboard amp.'}
    def test_registration_jwt_and_current_user(self):
        response=self.client.post('/api/v1/auth/register/',{'username':'new@example.com','email':'new@example.com','display_name':'New Client','password':'ValidPassword#33','role':'client'},format='json'); self.assertEqual(response.status_code,201)
        token=self.client.post('/api/v1/auth/token/',{'email':'new@example.com','password':'ValidPassword#33'},format='json'); self.assertEqual(token.status_code,200); self.assertIn('refresh',token.data); self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.data['access']}"); self.assertEqual(self.client.get('/api/v1/auth/me/').status_code,200)
    def test_discovery_filters_to_complete_profiles(self):
        response=self.client.get('/api/v1/musicians/'); self.assertEqual(response.status_code,200); self.assertEqual(response.data['count'],1); self.assertEqual(response.data['results'][0]['primary_instrument']['name'],'Piano')
    def test_client_creates_and_musician_accepts(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.assertEqual(created.status_code,201)
        self.auth(self.musician); response=self.client.post(f"/api/v1/bookings/{created.data['id']}/respond/",{'decision':'accepted'},format='json'); self.assertEqual(response.status_code,200); self.assertEqual(response.data['status'],'accepted')
    def test_musician_declines_and_booking_is_private(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.auth(self.other); self.assertEqual(self.client.get(f"/api/v1/bookings/{created.data['id']}/").status_code,404)
        self.auth(self.musician); response=self.client.post(f"/api/v1/bookings/{created.data['id']}/respond/",{'decision':'declined'},format='json'); self.assertEqual(response.data['status'],'declined')
    def test_cancel_allowed_only_for_pending_or_accepted(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); result=self.client.post(f"/api/v1/bookings/{created.data['id']}/cancel/"); self.assertEqual(result.data['status'],'cancelled')
        newer=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.auth(self.musician); self.client.post(f"/api/v1/bookings/{newer.data['id']}/respond/",{'decision':'declined'},format='json'); self.auth(self.client_user); self.assertEqual(self.client.post(f"/api/v1/bookings/{newer.data['id']}/cancel/").status_code,400)
    def test_profile_setup_saves_multiple_instruments_and_primary(self):
        user=User.objects.create_user(username='newmusician',email='newmusician@example.com',password='StrongPassword#8',role='musician'); self.auth(user)
        response=self.client.put('/api/v1/musicians/me/profile/',{'display_name':'New Keys','instrument_ids':[self.piano.id,self.drums.id],'primary_instrument_id':self.drums.id,'years_experience':4,'bio':'I play keys and percussion for churches, studios, and events.','city':'Kumasi','country':'Ghana'},format='json')
        self.assertEqual(response.status_code,200); self.assertEqual(response.data['primary_instrument']['name'],'Drums'); self.assertEqual(len(response.data['instruments']),2); self.assertTrue(response.data['profile_complete'])
    @patch('marketplace.views.sign_upload',return_value=('users/1/test.mp4','https://storage.test/signed'))
    def test_demo_upload_authorization_is_musician_only(self,sign):
        self.auth(self.musician); response=self.client.post('/api/v1/media/authorize/',{'filename':'demo.mp4','content_type':'video/mp4','kind':'demo'},format='json'); self.assertEqual(response.status_code,201); self.assertEqual(response.data['bucket'],'musician-demos'); sign.assert_called_once()
        self.auth(self.client_user); self.assertEqual(self.client.post('/api/v1/media/authorize/',{'filename':'demo.mp4','content_type':'video/mp4','kind':'demo'},format='json').status_code,403)
    def test_musician_has_one_demo_record(self):
        from .models import MusicianDemoVideo
        first=MusicianDemoVideo.objects.create(profile=self.profile,storage_path='users/1/a.mp4',content_type='video/mp4',size_bytes=1000,duration_seconds=59)
        with self.assertRaises(Exception):
            with transaction.atomic(): MusicianDemoVideo.objects.create(profile=self.profile,storage_path='users/1/b.mp4',content_type='video/mp4',size_bytes=1000,duration_seconds=45)
        self.assertEqual(MusicianDemoVideo.objects.get(pk=first.pk).profile_id,self.profile.id)
    def test_role_permissions_and_invalid_time(self):
        self.auth(self.client_user); self.assertEqual(self.client.get('/api/v1/musicians/me/profile/').status_code,403)
        p=self.payload(); p['end_time']='18:00'; self.assertEqual(self.client.post('/api/v1/bookings/',p,format='json').status_code,400)
        self.auth(self.musician); self.assertEqual(self.client.post('/api/v1/bookings/',self.payload(),format='json').status_code,403)
