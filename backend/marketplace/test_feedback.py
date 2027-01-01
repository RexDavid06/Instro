from django.contrib.admin.sites import AdminSite
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APITestCase

from accounts.models import User
from .admin import FeedbackAdmin
from .models import Feedback


class FeedbackApiTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.client_user=User.objects.create_user(username='client',email='client@example.com',password='StrongPassword#8',role='client')
        self.musician=User.objects.create_user(username='musician',email='musician@example.com',password='StrongPassword#8',role='musician')
        self.other=User.objects.create_user(username='other',email='other@example.com',password='StrongPassword#8',role='client')

    def auth(self,user): self.client.force_authenticate(user=user)
    def payload(self): return {'category':'bug_report','subject':'Search results are empty','description':'Searching for piano returns no results.','page_url':'/discover','device_info':'Browser test'}

    def test_client_can_submit_feedback(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',self.payload(),format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['user'],self.client_user.id); self.assertEqual(response.data['role_snapshot'],'client')

    def test_musician_can_submit_feedback(self):
        self.auth(self.musician); response=self.client.post('/api/v1/feedback/',self.payload(),format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['role_snapshot'],'musician')

    def test_unauthenticated_users_cannot_submit_feedback(self):
        self.assertIn(self.client.post('/api/v1/feedback/',self.payload(),format='json').status_code,(401,403))

    def test_user_cannot_submit_on_behalf_of_another_user_or_set_role(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',{**self.payload(),'user':self.other.id,'role_snapshot':'musician'},format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['user'],self.client_user.id); self.assertEqual(response.data['role_snapshot'],'client')

    def test_invalid_category_is_rejected(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',{**self.payload(),'category':'testimonial'},format='json')
        self.assertEqual(response.status_code,400); self.assertIn('category',response.data)

    def test_empty_subject_is_rejected(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',{**self.payload(),'subject':'   '},format='json')
        self.assertEqual(response.status_code,400); self.assertIn('subject',response.data)

    def test_empty_description_is_rejected(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',{**self.payload(),'description':'  '},format='json')
        self.assertEqual(response.status_code,400); self.assertIn('description',response.data)

    def test_users_cannot_manipulate_status_or_admin_notes(self):
        self.auth(self.client_user); response=self.client.post('/api/v1/feedback/',{**self.payload(),'status':'resolved','admin_notes':'secret'},format='json')
        self.assertEqual(response.status_code,201); self.assertEqual(response.data['status'],'new'); self.assertNotIn('admin_notes',response.data)

    def test_internal_admin_notes_are_not_exposed_to_submitters(self):
        Feedback.objects.create(user=self.client_user,role_snapshot='client',category='bug_report',subject='Private note',description='Details.',admin_notes='Internal triage note')
        self.auth(self.client_user); response=self.client.get('/api/v1/feedback/')
        self.assertEqual(response.status_code,200); self.assertEqual(len(response.data),1); self.assertNotIn('admin_notes',response.data[0])

    def test_users_can_only_retrieve_their_own_submissions(self):
        own=Feedback.objects.create(user=self.client_user,role_snapshot='client',category='bug_report',subject='Mine',description='My report.')
        other=Feedback.objects.create(user=self.other,role_snapshot='client',category='bug_report',subject='Private',description='Another report.')
        self.auth(self.client_user); response=self.client.get('/api/v1/feedback/')
        self.assertEqual(response.status_code,200); self.assertEqual([item['id'] for item in response.data],[own.id]); self.assertNotIn(other.id,[item['id'] for item in response.data])

    def test_admin_can_review_and_update_feedback(self):
        feedback=Feedback.objects.create(user=self.client_user,role_snapshot='client',category='bug_report',subject='Review me',description='Details.')
        User.objects.create_superuser(username='admin',email='admin@example.com',password='StrongPassword#8',role='client')
        self.client.force_authenticate(user=None); self.client.login(username='admin',password='StrongPassword#8')
        response=self.client.post(f'/admin/marketplace/feedback/{feedback.id}/change/',{'status':'resolved','admin_notes':'Fixed in the latest release.','_save':'Save'})
        self.assertEqual(response.status_code,302); feedback.refresh_from_db(); self.assertEqual(feedback.status,'resolved'); self.assertEqual(feedback.admin_notes,'Fixed in the latest release.')

    def test_feedback_submission_rate_limit(self):
        self.auth(self.client_user)
        for i in range(5):
            response=self.client.post('/api/v1/feedback/',{**self.payload(),'subject':f'Report {i}'},format='json')
            self.assertEqual(response.status_code,201)
        blocked=self.client.post('/api/v1/feedback/',self.payload(),format='json')
        self.assertEqual(blocked.status_code,429)


class FeedbackAdminConfigurationTests(TestCase):
    def test_submission_fields_are_read_only_but_status_and_notes_are_editable(self):
        admin=FeedbackAdmin(Feedback,AdminSite())
        self.assertIn('subject',admin.readonly_fields); self.assertIn('user',admin.readonly_fields)
        self.assertIn('status',admin.list_editable); self.assertNotIn('admin_notes',admin.readonly_fields)
