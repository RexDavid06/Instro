from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.core.cache import cache
from django.db import transaction
from rest_framework.test import APITestCase
from unittest.mock import patch
from accounts.models import User
from .models import Instrument, MusicianProfile, MusicianInstrument, MusicianDemoVideo, Booking
from .models import MAX_DEMO_UPLOAD_BYTES
from .storage import StorageAuthorizationError
from .location import haversine_km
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
    def payload(self): return {'musician_id':self.profile.id,'client_name':'Event Host','event_name':'Evening session','event_type':'concert','event_date':(timezone.localdate()+timedelta(days=5)).isoformat(),'start_time':'18:00','end_time':'21:00','location':'Accra Arts Centre','notes':'Bring a keyboard amp.','offered_fee':'150000.00','currency':'NGN'}
    def add_musician_profile(self,username,latitude=None,longitude=None,role='musician'):
        user=User.objects.create_user(username=username,email=f'{username}@example.com',password='StrongPassword#8',role=role,display_name=username.title())
        profile=MusicianProfile.objects.create(user=user,primary_instrument=self.piano,years_experience=5,bio='A complete profile for location-aware marketplace tests.',city='Accra',country='Ghana',latitude=latitude,longitude=longitude)
        profile.instruments.set([self.piano])
        MusicianInstrument.objects.filter(profile=profile,instrument=self.piano).update(is_primary=True)
        return profile
    def test_registration_jwt_and_current_user(self):
        response=self.client.post('/api/v1/auth/register/',{'username':'new@example.com','email':'new@example.com','display_name':'New Client','password':'ValidPassword#33','role':'client'},format='json'); self.assertEqual(response.status_code,201)
        token=self.client.post('/api/v1/auth/token/',{'email':'new@example.com','password':'ValidPassword#33'},format='json'); self.assertEqual(token.status_code,200); self.assertIn('refresh',token.data); self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.data['access']}"); self.assertEqual(self.client.get('/api/v1/auth/me/').status_code,200)
    def test_discovery_filters_to_complete_profiles(self):
        self.auth(self.client_user)
        response=self.client.get('/api/v1/musicians/'); self.assertEqual(response.status_code,200); self.assertEqual(response.data['count'],1); self.assertEqual(response.data['results'][0]['primary_instrument']['name'],'Piano')
    def test_client_profile_is_not_listed_or_retrievable_as_a_musician(self):
        client_profile=self.add_musician_profile('client-profile',role='client')
        self.auth(self.client_user)
        listing=self.client.get('/api/v1/musicians/')
        self.assertEqual(listing.status_code,200)
        self.assertEqual([item['id'] for item in listing.data['results']],[self.profile.id])
        self.assertEqual(self.client.get(f'/api/v1/musicians/{client_profile.id}/').status_code,404)
        self.auth(self.client_user)
        self.assertEqual(self.client.get('/api/v1/musicians/me/profile/').status_code,403)
    def test_nearby_musicians_are_sorted_and_exact_coordinates_are_hidden(self):
        near=self.add_musician_profile('near-musician',latitude='0.010000',longitude='0.000000')
        far=self.add_musician_profile('far-musician',latitude='0.100000',longitude='0.000000')
        from .models import MusicianDemoVideo
        MusicianDemoVideo.objects.create(profile=near,storage_path=f'users/{near.user_id}/demo.mp4',content_type='video/mp4',size_bytes=1000,duration_seconds=30)
        self.auth(self.client_user)
        with patch('marketplace.storage.signed_read_url') as signed_read_url:
            response=self.client.post('/api/v1/musicians/nearby/',{'latitude':0,'longitude':0},format='json')
        signed_read_url.assert_not_called()
        self.assertEqual(response.status_code,200)
        results=response.data['results']
        self.assertEqual([item['id'] for item in results[:2]],[near.id,far.id])
        self.assertAlmostEqual(results[0]['distance_km'],1.1,places=1)
        self.assertAlmostEqual(results[1]['distance_km'],11.1,places=1)
        self.assertIsNone(results[2]['distance_km'])
        self.assertNotIn('latitude',results[0]); self.assertNotIn('longitude',results[0])
    def test_nearby_radius_preserves_instrument_city_and_experience_filters(self):
        near=self.add_musician_profile('near-piano',latitude='0.010000',longitude='0.000000')
        self.add_musician_profile('far-piano',latitude='0.100000',longitude='0.000000')
        self.auth(self.client_user)
        response=self.client.post('/api/v1/musicians/nearby/',{'latitude':0,'longitude':0,'within_km':'5','instrument':'piano','city':'Acc','min_years':3},format='json')
        self.assertEqual(response.status_code,200)
        self.assertEqual([item['id'] for item in response.data['results']],[near.id])
    def test_nearby_search_rejects_invalid_coordinates_and_radius(self):
        self.auth(self.client_user)
        bad_coords=self.client.post('/api/v1/musicians/nearby/',{'latitude':91,'longitude':0},format='json')
        bad_radius=self.client.post('/api/v1/musicians/nearby/',{'latitude':0,'longitude':0,'within_km':'15'},format='json')
        self.assertEqual(bad_coords.status_code,400)
        self.assertEqual(bad_radius.status_code,400)
    def test_only_authenticated_clients_can_access_marketplace_discovery_and_profiles(self):
        for url,method in (('/api/v1/musicians/','get'),('/api/v1/musicians/nearby/','post'),(f'/api/v1/musicians/{self.profile.id}/','get')):
            response=getattr(self.client,method)(url,{'latitude':0,'longitude':0} if method=='post' else None,format='json')
            self.assertIn(response.status_code,(401,403))
        self.auth(self.musician)
        for url,method in (('/api/v1/musicians/','get'),('/api/v1/musicians/nearby/','post'),(f'/api/v1/musicians/{self.profile.id}/','get')):
            response=getattr(self.client,method)(url,{'latitude':0,'longitude':0} if method=='post' else None,format='json')
            self.assertEqual(response.status_code,403)
        self.auth(self.client_user)
        self.assertEqual(self.client.get(f'/api/v1/musicians/{self.profile.id}/').status_code,200)
    def test_distance_calculation_and_missing_coordinates(self):
        self.assertAlmostEqual(haversine_km(0,0,0,1),111.2,places=1)
        self.assertIsNone(haversine_km(0,0,None,None))
    def test_client_creates_and_musician_accepts(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.assertEqual(created.status_code,201)
        self.auth(self.musician); response=self.client.post(f"/api/v1/bookings/{created.data['id']}/respond/",{'decision':'accepted'},format='json'); self.assertEqual(response.status_code,200); self.assertEqual(response.data['status'],'accepted')
    def test_musician_cannot_book_another_musician_or_self(self):
        another_profile=self.add_musician_profile('another-musician')
        self.auth(self.musician)
        for profile in (self.profile,another_profile):
            payload=self.payload(); payload['musician_id']=profile.id
            response=self.client.post('/api/v1/bookings/',payload,format='json')
            self.assertEqual(response.status_code,403)
            self.assertEqual(response.data['detail'],'Only clients can access this resource.')
        self.assertEqual(Booking.objects.count(),0)
    def test_unauthenticated_user_cannot_create_booking(self):
        response=self.client.post('/api/v1/bookings/',self.payload(),format='json')
        self.assertIn(response.status_code,(401,403))
        self.assertEqual(Booking.objects.count(),0)
    def test_client_cannot_book_profile_attached_to_client_account(self):
        client_profile=self.add_musician_profile('client-profile',role='client')
        self.auth(self.client_user)
        payload=self.payload(); payload['musician_id']=client_profile.id
        response=self.client.post('/api/v1/bookings/',payload,format='json')
        self.assertEqual(response.status_code,400)
        self.assertEqual(Booking.objects.count(),0)
    def test_client_cannot_book_themselves_or_another_client_and_role_is_immutable(self):
        own=self.add_musician_profile('client-own-profile',role='client')
        other=self.add_musician_profile('client-other-profile',role='client')
        self.auth(self.client_user)
        for profile in (own,other):
            payload=self.payload(); payload['musician_id']=profile.id
            self.assertEqual(self.client.post('/api/v1/bookings/',payload,format='json').status_code,400)
        response=self.client.patch('/api/v1/auth/me/',{'role':'musician','display_name':'New Name'},format='json')
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data['role'],'client')
        self.client_user.refresh_from_db(); self.assertEqual(self.client_user.role,'client')
        self.assertEqual(Booking.objects.count(),0)
    def test_musician_declines_and_booking_is_private(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.auth(self.other); self.assertEqual(self.client.get(f"/api/v1/bookings/{created.data['id']}/").status_code,404)
        self.auth(self.musician); response=self.client.post(f"/api/v1/bookings/{created.data['id']}/respond/",{'decision':'declined'},format='json'); self.assertEqual(response.data['status'],'declined')
    def test_cancel_allowed_only_for_pending_or_accepted(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); result=self.client.post(f"/api/v1/bookings/{created.data['id']}/cancel/"); self.assertEqual(result.data['status'],'cancelled')
        newer=self.client.post('/api/v1/bookings/',self.payload(),format='json'); self.auth(self.musician); self.client.post(f"/api/v1/bookings/{newer.data['id']}/respond/",{'decision':'declined'},format='json'); self.auth(self.client_user); self.assertEqual(self.client.post(f"/api/v1/bookings/{newer.data['id']}/cancel/").status_code,400)
    def test_accepted_booking_can_be_completed_on_or_after_event_date(self):
        self.auth(self.client_user); created=self.client.post('/api/v1/bookings/',self.payload(),format='json'); bid=created.data['id']
        self.auth(self.musician); accepted=self.client.post(f"/api/v1/bookings/{bid}/respond/",{'decision':'accepted'},format='json'); self.assertEqual(accepted.status_code,200)
        self.assertEqual(self.client.post(f"/api/v1/bookings/{bid}/complete/").status_code,400)
        booking=Booking.objects.get(pk=bid); booking.event_date=timezone.localdate(); booking.save(update_fields=['event_date'])
        completed=self.client.post(f"/api/v1/bookings/{bid}/complete/"); self.assertEqual(completed.status_code,200); self.assertEqual(completed.data['status'],'completed'); self.assertEqual(Decimal(completed.data['offered_fee']),Decimal('150000.00'))
        self.auth(self.other); self.assertEqual(self.client.post(f"/api/v1/bookings/{bid}/complete/").status_code,404)
    def test_profile_setup_saves_multiple_instruments_and_primary(self):
        user=User.objects.create_user(username='newmusician',email='newmusician@example.com',password='StrongPassword#8',role='musician'); self.auth(user)
        response=self.client.put('/api/v1/musicians/me/profile/',{'display_name':'New Keys','instrument_ids':[self.piano.id,self.drums.id],'primary_instrument_id':self.drums.id,'years_experience':4,'bio':'I play keys and percussion for churches, studios, and events.','city':'Kumasi','country':'Ghana'},format='json')
        self.assertEqual(response.status_code,200); self.assertEqual(response.data['primary_instrument']['name'],'Drums'); self.assertEqual(len(response.data['instruments']),2); self.assertTrue(response.data['profile_complete'])
    def test_musician_can_set_private_location_coordinates(self):
        self.auth(self.musician)
        payload={'display_name':'Keys Pro','instrument_ids':[self.piano.id],'primary_instrument_id':self.piano.id,'years_experience':8,'bio':'Experienced pianist for live events and recording sessions.','city':'Accra','country':'Ghana','latitude':5.6037,'longitude':-0.187}
        response=self.client.put('/api/v1/musicians/me/profile/',payload,format='json')
        self.assertEqual(response.status_code,200)
        self.profile.refresh_from_db()
        self.assertEqual(float(self.profile.latitude),5.6037)
        self.assertEqual(float(self.profile.longitude),-0.187)
        self.assertNotIn('latitude',response.data); self.assertNotIn('longitude',response.data)
    @patch('marketplace.views.sign_upload',return_value=('users/1/test.mp4','https://storage.test/signed'))
    def test_demo_upload_authorization_is_musician_only(self,sign):
        self.auth(self.musician); response=self.client.post('/api/v1/media/authorize/',{'filename':'demo.mp4','content_type':'video/mp4','kind':'demo'},format='json'); self.assertEqual(response.status_code,201); self.assertEqual(response.data['bucket'],'musician-demos'); sign.assert_called_once()
        self.auth(self.client_user); self.assertEqual(self.client.post('/api/v1/media/authorize/',{'filename':'demo.mp4','content_type':'video/mp4','kind':'demo'},format='json').status_code,403)
    @patch('marketplace.views.sign_upload',return_value=('users/1/avatar.png','https://storage.test/signed'))
    def test_avatar_upload_authorization_uses_public_bucket(self,sign):
        self.auth(self.musician)
        response=self.client.post('/api/v1/media/authorize/',{'filename':'avatar.png','content_type':'image/png','kind':'avatar'},format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['bucket'],'musician-avatars'); sign.assert_called_once_with('musician-avatars','avatar.png','image/png',user_id=self.musician.id)
    @patch('marketplace.views.sign_upload',side_effect=StorageAuthorizationError('supabase_url_missing'))
    def test_upload_signing_failure_returns_safe_json_and_diagnostic(self,sign):
        self.auth(self.musician)
        with self.assertLogs('marketplace.views',level='ERROR') as logs:
            response=self.client.post('/api/v1/media/authorize/',{'filename':'avatar.png','content_type':'image/png','kind':'avatar'},format='json')
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.data['detail'],'Uploads are not configured on the server. Please contact support.')
        self.assertIn('category=supabase_url_missing',logs.output[0])
        self.assertNotIn('avatar.png',' '.join(logs.output))
        sign.assert_called_once()
    @patch('marketplace.views.sign_upload')
    def test_failed_authorizations_do_not_consume_success_rate_limit(self,sign):
        self.auth(self.musician)
        sign.side_effect=StorageAuthorizationError('storage_request_timeout')
        payload={'filename':'avatar.png','content_type':'image/png','kind':'avatar'}
        for _ in range(3): self.assertEqual(self.client.post('/api/v1/media/authorize/',payload,format='json').status_code,503)
        sign.side_effect=None; sign.return_value=('users/1/avatar.png','https://storage.test/signed')
        for _ in range(10): self.assertEqual(self.client.post('/api/v1/media/authorize/',payload,format='json').status_code,201)
        self.assertEqual(self.client.post('/api/v1/media/authorize/',payload,format='json').status_code,429)
        self.assertEqual(sign.call_count,13)
    @patch('marketplace.views.subprocess.run')
    @patch('marketplace.views.requests.get')
    def test_demo_confirmation_checks_actual_duration_and_accepts_one_minute(self,storage_get,probe):
        self.auth(self.musician)
        storage_response=storage_get.return_value; storage_response.status_code=200; storage_response.iter_content.return_value=[b'video bytes']
        probe.return_value.returncode=0; probe.return_value.stdout='60.0'
        response=self.client.post('/api/v1/media/demo/confirm/',{'path':f'users/{self.musician.id}/one-minute.mp4','size_bytes':11,'content_type':'video/mp4','duration_seconds':1},format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['duration_seconds'],60)
        self.assertEqual(self.musician.musician_profile.demo_video.duration_seconds,60)
        probe.assert_called_once()
    @patch('marketplace.views.subprocess.run')
    @patch('marketplace.views.requests.get')
    def test_demo_confirmation_rejects_actual_duration_over_one_minute(self,storage_get,probe):
        self.auth(self.musician)
        storage_response=storage_get.return_value; storage_response.status_code=200; storage_response.iter_content.return_value=[b'video bytes']
        probe.return_value.returncode=0; probe.return_value.stdout='60.01'
        response=self.client.post('/api/v1/media/demo/confirm/',{'path':f'users/{self.musician.id}/too-long.mp4','size_bytes':11,'content_type':'video/mp4','duration_seconds':60},format='json')
        self.assertEqual(response.status_code,400)
        self.assertFalse(hasattr(self.musician.musician_profile,'demo_video'))
    def test_demo_size_limit_matches_bucket_at_45_mib(self):
        self.assertEqual(MAX_DEMO_UPLOAD_BYTES,45*1024*1024)
        self.auth(self.musician)
        with patch('marketplace.views.requests.get') as storage_get:
            response=self.client.post('/api/v1/media/demo/confirm/',{'path':f'users/{self.musician.id}/too-large.mp4','size_bytes':MAX_DEMO_UPLOAD_BYTES+1,'content_type':'video/mp4','duration_seconds':10},format='json')
        self.assertEqual(response.status_code,400)
        storage_get.assert_not_called()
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

class BookingOfferedFeeTests(InstroApiTests):
    def create_booking(self,payload=None):
        self.auth(self.client_user)
        response=self.client.post('/api/v1/bookings/',payload or self.payload(),format='json')
        return response
    def test_client_submits_valid_offered_fee_with_default_and_explicit_currency(self):
        payload=self.payload(); payload['offered_fee']='150000.50'; payload.pop('currency',None)
        created=self.create_booking(payload)
        self.assertEqual(created.status_code,201)
        self.assertEqual(Decimal(created.data['offered_fee']),Decimal('150000.50'))
        self.assertEqual(created.data['currency'],'NGN')
        booking=Booking.objects.get(pk=created.data['id'])
        self.assertEqual(booking.offered_fee,Decimal('150000.50'))
        self.assertEqual(booking.currency,'NGN')
        payload=self.payload(); payload['offered_fee']='2500.75'; payload['currency']='GHS'
        usd=self.create_booking(payload)
        self.assertEqual(usd.status_code,201)
        self.assertEqual(usd.data['currency'],'GHS')
        self.assertEqual(Decimal(usd.data['offered_fee']),Decimal('2500.75'))
    def test_missing_or_null_offered_fee_is_rejected(self):
        payload=self.payload(); payload.pop('offered_fee')
        response=self.create_booking(payload)
        self.assertEqual(response.status_code,400)
        self.assertIn('offered_fee',response.data)
        payload=self.payload(); payload['offered_fee']=None
        response=self.create_booking(payload)
        self.assertEqual(response.status_code,400)
        self.assertIn('offered_fee',response.data)
        self.assertEqual(Booking.objects.count(),0)
    def test_zero_and_negative_offered_fees_are_rejected(self):
        for value in ('0','0.00','-1','-0.01','-150000.50'):
            payload=self.payload(); payload['offered_fee']=value
            response=self.create_booking(payload)
            self.assertEqual(response.status_code,400,value)
            self.assertIn('offered_fee',response.data)
        self.assertEqual(Booking.objects.count(),0)
    def test_malformed_and_out_of_range_offered_fees_are_rejected(self):
        for value in ('abc','NaN','Infinity','-Infinity','1,000','12.345','12345678901.00',True,[]):
            payload=self.payload(); payload['offered_fee']=value
            response=self.create_booking(payload)
            self.assertEqual(response.status_code,400,repr(value))
            self.assertIn('offered_fee',response.data)
        self.assertEqual(Booking.objects.count(),0)
    def test_currency_is_validated(self):
        for value in ('XYZ','NG','ngn','NGN ','',None,123):
            payload=self.payload(); payload['currency']=value
            response=self.create_booking(payload)
            self.assertEqual(response.status_code,400,repr(value))
            self.assertIn('currency',response.data)
        self.assertEqual(Booking.objects.count(),0)
    def test_musician_sees_offered_fee_on_incoming_requests_and_dashboard(self):
        payload=self.payload(); payload['offered_fee']='150000'; payload['currency']='NGN'
        created=self.create_booking(payload)
        self.assertEqual(created.status_code,201)
        self.auth(self.musician)
        detail=self.client.get(f"/api/v1/bookings/{created.data['id']}/")
        self.assertEqual(detail.status_code,200)
        self.assertEqual(Decimal(detail.data['offered_fee']),Decimal('150000.00'))
        self.assertEqual(detail.data['currency'],'NGN')
        listing=self.client.get('/api/v1/bookings/')
        self.assertEqual(listing.status_code,200)
        row=next(item for item in listing.data['results'] if item['id']==created.data['id'])
        self.assertEqual(Decimal(row['offered_fee']),Decimal('150000.00'))
        self.assertEqual(row['currency'],'NGN')
        dashboard=self.client.get('/api/v1/dashboard/')
        self.assertEqual(dashboard.status_code,200)
        self.assertEqual(Decimal(dashboard.data['recent'][0]['offered_fee']),Decimal('150000.00'))
        respond=self.client.post(f"/api/v1/bookings/{created.data['id']}/respond/",{'decision':'accepted'},format='json')
        self.assertEqual(respond.status_code,200)
        self.assertEqual(Decimal(respond.data['offered_fee']),Decimal('150000.00'))
    def test_client_sees_offered_fee_on_sent_requests_and_dashboard(self):
        payload=self.payload(); payload['offered_fee']='85000.25'; payload['currency']='USD'
        created=self.create_booking(payload)
        self.assertEqual(created.status_code,201)
        detail=self.client.get(f"/api/v1/bookings/{created.data['id']}/")
        self.assertEqual(detail.status_code,200)
        self.assertEqual(Decimal(detail.data['offered_fee']),Decimal('85000.25'))
        self.assertEqual(detail.data['currency'],'USD')
        listing=self.client.get('/api/v1/bookings/')
        row=next(item for item in listing.data['results'] if item['id']==created.data['id'])
        self.assertEqual(Decimal(row['offered_fee']),Decimal('85000.25'))
        dashboard=self.client.get('/api/v1/dashboard/')
        self.assertEqual(Decimal(dashboard.data['recent'][0]['offered_fee']),Decimal('85000.25'))
    def test_offered_fee_cannot_be_changed_after_submission_or_by_musicians(self):
        created=self.create_booking()
        self.assertEqual(created.status_code,201)
        self.assertEqual(self.client.patch(f"/api/v1/bookings/{created.data['id']}/",{'offered_fee':'1.00'}).status_code,403)
        self.assertEqual(self.client.put(f"/api/v1/bookings/{created.data['id']}/",self.payload()).status_code,403)
        self.auth(self.musician)
        self.assertEqual(self.client.patch(f"/api/v1/bookings/{created.data['id']}/",{'offered_fee':'1.00'}).status_code,403)
        booking=Booking.objects.get(pk=created.data['id'])
        self.assertEqual(booking.offered_fee,Decimal('150000.00'))
        self.assertEqual(booking.currency,'NGN')
    def test_legacy_booking_without_offered_fee_remains_readable(self):
        payload=self.payload()
        created=self.create_booking(payload)
        self.assertEqual(created.status_code,201)
        Booking.objects.filter(pk=created.data['id']).update(offered_fee=None)
        detail=self.client.get(f"/api/v1/bookings/{created.data['id']}/")
        self.assertEqual(detail.status_code,200)
        self.assertIsNone(detail.data['offered_fee'])
        self.assertEqual(detail.data['currency'],'NGN')
        with self.assertRaises(Exception):
            with transaction.atomic(): Booking.objects.filter(pk=created.data['id']).update(offered_fee=Decimal('0.00'))

class PublicProfilePreviewTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client.defaults['REMOTE_ADDR']='127.0.0.1'
        self.piano=Instrument.objects.create(name='Piano',slug='piano')
        self.drums=Instrument.objects.create(name='Drums',slug='drums')
        self.musician=User.objects.create_user(username='keys@example.com',email='keys@example.com',password='StrongPassword#8',role='musician',display_name='Keys Pro')
        self.profile=MusicianProfile.objects.create(user=self.musician,primary_instrument=self.piano,years_experience=8,bio='Experienced pianist for live events and recording sessions.',city='Accra',country='Ghana',avatar_url='https://storage.test/avatars/keys.webp',latitude='5.603700',longitude='-0.187000')
        self.profile.instruments.set([self.piano,self.drums])
        MusicianInstrument.objects.filter(profile=self.profile,instrument=self.piano).update(is_primary=True)
        MusicianDemoVideo.objects.create(profile=self.profile,storage_path=f'users/{self.musician.id}/demo.mp4',content_type='video/mp4',size_bytes=1000,duration_seconds=30)
        self.other_musician=User.objects.create_user(username='other@example.com',email='other@example.com',password='StrongPassword#8',role='musician',display_name='Other Drummer')
        self.other_profile=MusicianProfile.objects.create(user=self.other_musician,primary_instrument=self.drums,years_experience=3,bio='A different musician on the platform.',city='Kumasi',country='Ghana')
        self.other_profile.instruments.set([self.drums])
        MusicianInstrument.objects.filter(profile=self.other_profile,instrument=self.drums).update(is_primary=True)
        self.client_user=User.objects.create_user(username='host@example.com',email='host@example.com',password='StrongPassword#8',role='client',display_name='Event Host')
    def auth(self,user):
        response=self.client.post('/api/v1/auth/token/',{'email':user.email,'password':'StrongPassword#8'},format='json')
        self.assertEqual(response.status_code,200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")
    def test_musician_preview_uses_own_public_serializer_data(self):
        self.auth(self.musician)
        with patch('marketplace.storage.signed_read_url',return_value='https://storage.test/signed-demo'):
            preview=self.client.get('/api/v1/musicians/me/profile/')
        self.assertEqual(preview.status_code,200)
        data=preview.data
        self.assertEqual(data['display_name'],'Keys Pro')
        self.assertEqual(data['bio'],self.profile.bio)
        self.assertEqual(data['city'],'Accra')
        self.assertEqual(data['country'],'Ghana')
        self.assertEqual(data['years_experience'],8)
        self.assertEqual(data['avatar_url'],self.profile.avatar_url)
        self.assertEqual(data['primary_instrument']['name'],'Piano')
        self.assertEqual({i['name'] for i in data['instruments']},{'Piano','Drums'})
        self.assertTrue(data['profile_complete'])
        self.assertEqual(data['demo_video_url'],'https://storage.test/signed-demo')
        self.assertNotIn('latitude',data)
        self.assertNotIn('longitude',data)
        self.assertNotIn('is_active',data)
        self.auth(self.client_user)
        public=self.client.get(f'/api/v1/musicians/{self.profile.id}/')
        self.assertEqual(public.status_code,200)
        self.assertEqual(set(data),set(public.data))
        for key in data:
            if key!='demo_video_url': self.assertEqual(data[key],public.data[key],key)
    def test_preview_works_with_no_profile_and_incomplete_profile(self):
        empty_user=User.objects.create_user(username='new@example.com',email='new@example.com',password='StrongPassword#8',role='musician',display_name='New Musician')
        self.auth(empty_user)
        self.assertEqual(self.client.get('/api/v1/musicians/me/profile/').status_code,200)
        self.assertIsNone(self.client.get('/api/v1/musicians/me/profile/').data)
        MusicianProfile.objects.create(user=empty_user,primary_instrument=self.piano,years_experience=0,bio='',city='',country='')
        response=self.client.get('/api/v1/musicians/me/profile/')
        self.assertEqual(response.status_code,200)
        self.assertFalse(response.data['profile_complete'])
        self.assertEqual(response.data['display_name'],'New Musician')
    def test_preview_endpoint_is_musician_only_and_marketplace_stays_client_only(self):
        self.assertEqual(self.client.get('/api/v1/musicians/me/profile/').status_code,401)
        self.auth(self.client_user)
        self.assertEqual(self.client.get('/api/v1/musicians/me/profile/').status_code,403)
        self.auth(self.musician)
        for url,method in (('/api/v1/musicians/','get'),('/api/v1/musicians/nearby/','post'),(f'/api/v1/musicians/{self.other_profile.id}/','get')):
            response=getattr(self.client,method)(url,{'latitude':0,'longitude':0} if method=='post' else None,format='json')
            self.assertIn(response.status_code,(401,403))
        payload={'musician_id':self.other_profile.id,'client_name':'Event Host','event_name':'Show','event_type':'concert','event_date':(timezone.localdate()+timedelta(days=5)).isoformat(),'start_time':'18:00','end_time':'21:00','location':'Accra','offered_fee':'5000.00','currency':'NGN'}
        self.assertEqual(self.client.post('/api/v1/bookings/',payload,format='json').status_code,403)
        self.assertEqual(Booking.objects.count(),0)
        preview=self.client.get('/api/v1/musicians/me/profile/')
        self.assertEqual(preview.status_code,200)
        self.assertEqual(preview.data['display_name'],'Keys Pro')
        self.assertNotEqual(preview.data['display_name'],'Other Drummer')
