import requests
from django.core.management.base import BaseCommand, CommandError
from marketplace.models import MAX_DEMO_UPLOAD_BYTES
from marketplace.storage import BASE, KEY, configured, headers
BUCKETS=[
 {'id':'musician-avatars','name':'musician-avatars','public':True,'file_size_limit':5*1024*1024,'allowed_mime_types':['image/jpeg','image/png','image/webp']},
 {'id':'musician-demos','name':'musician-demos','public':False,'file_size_limit':MAX_DEMO_UPLOAD_BYTES,'allowed_mime_types':['video/mp4','video/webm','video/quicktime','video/ogg']},
]
class Command(BaseCommand):
    help='Create or verify Instro Supabase Storage buckets.'
    def handle(self,*args,**kwargs):
        if not configured(): raise CommandError('Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY first.')
        try: existing=requests.get(f'{BASE}/storage/v1/bucket',headers=headers(),timeout=15)
        except requests.RequestException as exc: raise CommandError(f'Could not reach Supabase Storage: {exc}')
        if existing.status_code>=300: raise CommandError(f'Supabase returned {existing.status_code} while listing buckets.')
        ids={b.get('id') for b in existing.json()}
        for bucket in BUCKETS:
            if bucket['id'] in ids:
                self.stdout.write(f"Exists: {bucket['id']} (check its access and size settings in Supabase)"); continue
            try: result=requests.post(f'{BASE}/storage/v1/bucket',headers=headers(),json=bucket,timeout=15)
            except requests.RequestException as exc: raise CommandError(f"Could not create {bucket['id']}: {exc}")
            if result.status_code>=300: raise CommandError(f"Could not create {bucket['id']}: {result.text[:250]}")
            self.stdout.write(self.style.SUCCESS(f"Created {bucket['id']} ({'public' if bucket['public'] else 'private'})"))
