import os
from unittest.mock import patch

from django.core.cache import cache
from django.db import IntegrityError
from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import Instrument, MusicianProfile
from .models import User


class GoogleAuthTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client=APIClient()
        self.url='/api/v1/auth/google/'
        self.environment=patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'web-client-id'})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        # Leave the default primary key unused to catch hard-coded instrument ID assumptions.
        Instrument.objects.create(id=2,name='Piano',slug='piano')

    @patch('accounts.views.verify_google_credential')
    def test_first_time_google_musician_registration_creates_user_profile_and_jwts(self,verify):
        verify.return_value={'sub':'google-sub-1','email':'new@example.com','email_verified':True,'name':'New Musician'}
        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,200)
        self.assertTrue(response.data['access'])
        self.assertTrue(response.data['refresh'])
        self.assertTrue(response.data['created'])
        self.assertEqual(response.data['user']['role'],User.Role.MUSICIAN)
        user=User.objects.get(google_sub='google-sub-1')
        self.assertEqual(user.email,'new@example.com')
        self.assertEqual(user.display_name,'New Musician')
        self.assertEqual(user.role,User.Role.MUSICIAN)
        self.assertTrue(MusicianProfile.objects.filter(user=user,primary_instrument__name='Piano').exists())
        self.assertEqual(MusicianProfile.objects.filter(user=user).count(),1)

    @patch('accounts.views.verify_google_credential')
    def test_first_time_google_client_registration_creates_user_without_profile(self,verify):
        verify.return_value={'sub':'google-client-1','email':'client@example.com','email_verified':True,'name':'New Client'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'client'},format='json')

        self.assertEqual(response.status_code,200)
        self.assertTrue(response.data['created'])
        self.assertEqual(response.data['user']['role'],User.Role.CLIENT)
        user=User.objects.get(google_sub='google-client-1')
        self.assertEqual(user.role,User.Role.CLIENT)
        self.assertFalse(MusicianProfile.objects.filter(user=user).exists())

    @patch('accounts.views.verify_google_credential')
    def test_existing_google_client_login_reuses_user(self,verify):
        user=User.objects.create_user(username='client',email='client@example.com',password='password123',role=User.Role.CLIENT,google_sub='google-client-2')
        verify.return_value={'sub':'google-client-2','email':'client@example.com','email_verified':True,'name':'Client'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,200)
        self.assertFalse(response.data['created'])
        self.assertEqual(response.data['user']['id'],user.id)
        self.assertEqual(response.data['user']['role'],User.Role.CLIENT)
        self.assertEqual(User.objects.filter(google_sub='google-client-2').count(),1)

    @patch('accounts.views.verify_google_credential')
    def test_existing_google_musician_login_reuses_user_and_profile(self,verify):
        user=User.objects.create_user(username='musician',email='musician@example.com',password='password123',role=User.Role.MUSICIAN,google_sub='google-musician-2')
        profile=MusicianProfile.objects.create(user=user,primary_instrument=Instrument.objects.get(name='Piano'),bio='',city='',country='')
        verify.return_value={'sub':'google-musician-2','email':'musician@example.com','email_verified':True,'name':'Musician'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'client'},format='json')

        self.assertEqual(response.status_code,200)
        self.assertFalse(response.data['created'])
        self.assertEqual(response.data['user']['id'],user.id)
        self.assertEqual(response.data['user']['role'],User.Role.MUSICIAN)
        self.assertEqual(MusicianProfile.objects.filter(user=user).get().id,profile.id)

    @patch('accounts.views.verify_google_credential')
    def test_repeated_google_musician_login_does_not_duplicate_user_or_profile(self,verify):
        verify.return_value={'sub':'google-musician-repeat','email':'repeat@example.com','email_verified':True,'name':'Repeat Musician'}
        payload={'credential':'google-id-token','role':'musician'}

        first=self.client.post(self.url,payload,format='json')
        second=self.client.post(self.url,{'credential':'google-id-token','role':'client'},format='json')

        self.assertEqual(first.status_code,200)
        self.assertEqual(second.status_code,200)
        self.assertTrue(first.data['created'])
        self.assertFalse(second.data['created'])
        self.assertEqual(second.data['user']['role'],User.Role.MUSICIAN)
        self.assertEqual(User.objects.filter(google_sub='google-musician-repeat').count(),1)
        self.assertEqual(MusicianProfile.objects.filter(user__google_sub='google-musician-repeat').count(),1)

    @patch('accounts.views.verify_google_credential')
    def test_new_google_registration_requires_explicit_role(self,verify):
        verify.return_value={'sub':'google-no-role','email':'no-role@example.com','email_verified':True,'name':'No Role'}

        response=self.client.post(self.url,{'credential':'google-id-token'},format='json')

        self.assertEqual(response.status_code,400)
        self.assertEqual(User.objects.filter(google_sub='google-no-role').count(),0)

    @patch('accounts.views.verify_google_credential')
    def test_musician_registration_without_active_instrument_returns_json_and_rolls_back(self,verify):
        Instrument.objects.filter(is_active=True).update(is_active=False)
        verify.return_value={'sub':'google-no-instrument','email':'no-instrument@example.com','email_verified':True,'name':'No Instrument'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json()['detail'],'Musician registration is temporarily unavailable. Please try again later.')
        self.assertFalse(User.objects.filter(google_sub='google-no-instrument').exists())

    @patch('accounts.views.get_or_create_google_user',side_effect=IntegrityError('constraint failure'))
    @patch('accounts.views.verify_google_credential')
    def test_account_setup_database_error_returns_json(self,verify,_create_user):
        verify.return_value={'sub':'google-db-error','email':'db-error@example.com','email_verified':True,'name':'DB Error'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json()['detail'],'Google sign-in could not complete account setup. Please try again.')

    @patch('accounts.views.verify_google_credential')
    def test_verified_google_sign_in_links_existing_password_account_and_preserves_role(self,verify):
        user=User.objects.create_user(username='existing',email='existing@example.com',password='password123',role=User.Role.CLIENT)
        verify.return_value={'sub':'google-sub-2','email':'EXISTING@example.com','email_verified':True,'name':'Changed Name'}
        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,200)
        user.refresh_from_db()
        self.assertEqual(user.google_sub,'google-sub-2')
        self.assertEqual(user.role,User.Role.CLIENT)
        self.assertEqual(response.data['user']['role'],User.Role.CLIENT)
        self.assertIn('access',response.data)
        self.assertIn('refresh',response.data)
        self.assertEqual(User.objects.count(),1)

    @patch('accounts.views.verify_google_credential')
    def test_google_identity_linked_to_another_user_is_rejected(self,verify):
        identity_owner=User.objects.create_user(username='identity-owner',email='owner@example.com',password='password123',role=User.Role.MUSICIAN,google_sub='google-sub-owned')
        email_owner=User.objects.create_user(username='email-owner',email='email-owner@example.com',password='password123',role=User.Role.CLIENT)
        verify.return_value={'sub':'google-sub-owned','email':'email-owner@example.com','email_verified':True,'name':'Email Owner'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'client'},format='json')

        self.assertEqual(response.status_code,409)
        identity_owner.refresh_from_db()
        email_owner.refresh_from_db()
        self.assertEqual(identity_owner.google_sub,'google-sub-owned')
        self.assertIsNone(email_owner.google_sub)
        self.assertEqual(User.objects.count(),2)

    @patch('accounts.views.verify_google_credential')
    def test_signed_in_user_can_link_matching_verified_google_identity(self,verify):
        user=User.objects.create_user(username='existing',email='existing@example.com',password='password123',role=User.Role.CLIENT)
        self.client.force_authenticate(user=user)
        verify.return_value={'sub':'google-sub-4','email':'EXISTING@example.com','email_verified':True}
        response=self.client.post('/api/v1/auth/google/link/',{'credential':'google-id-token'},format='json')

        self.assertEqual(response.status_code,200)
        user.refresh_from_db()
        self.assertEqual(user.google_sub,'google-sub-4')
        self.assertTrue(response.data['google_linked'])

    @patch('accounts.views.verify_google_credential')
    def test_rejects_unverified_google_email(self,verify):
        verify.return_value={'sub':'google-sub-3','email':'unverified@example.com','email_verified':False}
        response=self.client.post(self.url,{'credential':'google-id-token'},format='json')

        self.assertEqual(response.status_code,400)
        self.assertEqual(User.objects.count(),0)

    @patch('accounts.views.verify_google_credential')
    def test_unverified_google_identity_does_not_link_existing_account(self,verify):
        user=User.objects.create_user(username='unverified-target',email='target@example.com',password='password123',role=User.Role.MUSICIAN)
        verify.return_value={'sub':'google-unverified','email':'target@example.com','email_verified':False,'name':'Target'}

        response=self.client.post(self.url,{'credential':'google-id-token','role':'client'},format='json')

        self.assertEqual(response.status_code,400)
        user.refresh_from_db()
        self.assertIsNone(user.google_sub)
        self.assertEqual(user.role,User.Role.MUSICIAN)


class EmailPasswordLoginTests(TestCase):
    def setUp(self):
        self.client=APIClient()
        self.user=User.objects.create_user(
            username='instro-owner',email='owner@example.com',password='UniquePassword#92',
            role=User.Role.CLIENT,is_staff=True,is_superuser=True,
        )

    def test_login_requires_email_and_password_and_issues_jwts(self):
        response=self.client.post(
            '/api/v1/auth/token/',
            {'email':'OWNER@example.com','password':'UniquePassword#92'},
            format='json',
        )

        self.assertEqual(response.status_code,200)
        self.assertIn('access',response.data)
        self.assertIn('refresh',response.data)

    def test_login_rejects_username_field_without_email(self):
        response=self.client.post(
            '/api/v1/auth/token/',
            {'username':'instro-owner','password':'UniquePassword#92'},
            format='json',
        )

        self.assertEqual(response.status_code,400)
        self.assertIn('email',response.data)

