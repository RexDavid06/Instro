import os
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from marketplace.models import Instrument, MusicianProfile
from .models import User


class GoogleAuthTests(TestCase):
    def setUp(self):
        self.client=APIClient()
        self.url='/api/v1/auth/google/'
        self.environment=patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'web-client-id'})
        self.environment.start()
        self.addCleanup(self.environment.stop)
        Instrument.objects.create(name='Piano',slug='piano')

    @patch('accounts.views.verify_google_credential')
    def test_verified_google_identity_creates_user_and_issues_jwts(self,verify):
        verify.return_value={'sub':'google-sub-1','email':'new@example.com','email_verified':True,'name':'New Musician'}
        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,200)
        self.assertTrue(response.data['access'])
        self.assertTrue(response.data['refresh'])
        self.assertTrue(response.data['created'])
        user=User.objects.get(google_sub='google-sub-1')
        self.assertEqual(user.email,'new@example.com')
        self.assertEqual(user.display_name,'New Musician')
        self.assertEqual(user.role,User.Role.MUSICIAN)
        self.assertTrue(MusicianProfile.objects.filter(user=user,primary_instrument_id=1).exists())

    @patch('accounts.views.verify_google_credential')
    def test_google_sign_in_does_not_automatically_claim_existing_email(self,verify):
        user=User.objects.create_user(username='existing',email='existing@example.com',password='password123',role=User.Role.CLIENT)
        verify.return_value={'sub':'google-sub-2','email':'EXISTING@example.com','email_verified':True,'name':'Changed Name'}
        response=self.client.post(self.url,{'credential':'google-id-token','role':'musician'},format='json')

        self.assertEqual(response.status_code,409)
        user.refresh_from_db()
        self.assertIsNone(user.google_sub)
        self.assertEqual(user.role,User.Role.CLIENT)
        self.assertEqual(User.objects.count(),1)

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

