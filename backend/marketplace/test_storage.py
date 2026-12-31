from unittest.mock import patch

from django.test import SimpleTestCase
import requests

from marketplace import storage
from marketplace.management.commands.setup_storage import BUCKETS
from marketplace.models import MAX_DEMO_UPLOAD_BYTES


class SignUploadTests(SimpleTestCase):
    def setUp(self):
        self.base = 'https://project.supabase.co'

    def test_missing_configuration_has_safe_diagnostic_category(self):
        with patch.object(storage, 'BASE', ''), patch.object(storage, 'KEY', ''):
            with self.assertRaises(storage.StorageAuthorizationError) as raised:
                storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertEqual(
            raised.exception.category,
            'supabase_url_missing_and_supabase_service_role_key_missing',
        )

    @patch('marketplace.storage.requests.post')
    def test_supabase_rejection_is_categorized_without_response_body(self, post):
        post.return_value.status_code = 403
        post.return_value.text = 'sensitive upstream response'
        with patch.object(storage, 'BASE', self.base), patch.object(storage, 'KEY', 'never-log-this'):
            with self.assertRaises(storage.StorageAuthorizationError) as raised:
                storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertEqual(raised.exception.category, 'storage_rejected_request')
        self.assertEqual(raised.exception.upstream_status, 403)
        self.assertNotIn('sensitive upstream response', str(raised.exception))
        self.assertNotIn('never-log-this', str(raised.exception))

    @patch('marketplace.storage.requests.post', side_effect=requests.Timeout)
    def test_supabase_timeout_is_categorized(self, _post):
        with patch.object(storage, 'BASE', self.base), patch.object(storage, 'KEY', 'test-key'):
            with self.assertRaises(storage.StorageAuthorizationError) as raised:
                storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertEqual(raised.exception.category, 'storage_request_timeout')

    @patch('marketplace.storage.requests.post', side_effect=requests.ConnectionError)
    def test_supabase_connection_failure_is_categorized(self, _post):
        with patch.object(storage, 'BASE', self.base), patch.object(storage, 'KEY', 'test-key'):
            with self.assertRaises(storage.StorageAuthorizationError) as raised:
                storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertEqual(raised.exception.category, 'storage_connection_error')

    @patch('marketplace.storage.requests.post')
    def test_valid_signed_upload_response_returns_same_project_url(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = {
            'url': '/object/upload/sign/musician-avatars/users/7/avatar.png?token=opaque',
        }
        with patch.object(storage, 'BASE', self.base), patch.object(storage, 'KEY', 'test-key'):
            path, url = storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertTrue(path.startswith('users/7/'))
        self.assertEqual(
            url,
            f'{self.base}/storage/v1/object/upload/sign/musician-avatars/users/7/avatar.png?token=opaque',
        )

    @patch('marketplace.storage.requests.post')
    def test_non_object_json_response_is_categorized(self, post):
        post.return_value.status_code = 200
        post.return_value.json.return_value = ['unexpected']
        with patch.object(storage, 'BASE', self.base), patch.object(storage, 'KEY', 'test-key'):
            with self.assertRaises(storage.StorageAuthorizationError) as raised:
                storage.sign_upload('musician-avatars', 'avatar.png', 'image/png', 7)

        self.assertEqual(raised.exception.category, 'storage_invalid_response')

    def test_bucket_configuration_keeps_demos_private_at_supported_limit(self):
        demos = next(bucket for bucket in BUCKETS if bucket['id'] == 'musician-demos')

        self.assertFalse(demos['public'])
        self.assertEqual(demos['file_size_limit'], MAX_DEMO_UPLOAD_BYTES)
