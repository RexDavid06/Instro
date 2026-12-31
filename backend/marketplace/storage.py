import os, uuid, requests
from urllib.parse import urlparse

BASE=os.getenv('SUPABASE_URL','').rstrip('/'); KEY=os.getenv('SUPABASE_SERVICE_ROLE_KEY','')

class StorageAuthorizationError(Exception):
    def __init__(self,category,upstream_status=None):
        self.category=category
        self.upstream_status=upstream_status
        super().__init__(category)

def configured(): return bool(BASE and KEY)
def headers(): return {'apikey':KEY,'Authorization':f'Bearer {KEY}','Content-Type':'application/json'}
def sign_upload(bucket,filename,content_type,user_id):
    if not configured():
        missing=[]
        if not BASE: missing.append('supabase_url_missing')
        if not KEY: missing.append('supabase_service_role_key_missing')
        raise StorageAuthorizationError('_and_'.join(missing))
    ext=filename.rsplit('.',1)[-1].lower() if '.' in filename else ''; path=f'users/{user_id}/{uuid.uuid4().hex}.{ext}'
    try:
        r=requests.post(f'{BASE}/storage/v1/object/upload/sign/{bucket}/{path}',headers=headers(),json={'contentType':content_type},timeout=15)
    except requests.Timeout:
        raise StorageAuthorizationError('storage_request_timeout') from None
    except requests.ConnectionError:
        raise StorageAuthorizationError('storage_connection_error') from None
    except requests.RequestException:
        raise StorageAuthorizationError('storage_request_error') from None
    if r.status_code>=300: raise StorageAuthorizationError('storage_rejected_request',r.status_code)
    try:
        result=r.json()
    except ValueError:
        raise StorageAuthorizationError('storage_invalid_response') from None
    if not isinstance(result,dict):
        raise StorageAuthorizationError('storage_invalid_response')
    url=result.get('url') or result.get('signedURL')
    if not isinstance(url,str) or not url:
        raise StorageAuthorizationError('storage_missing_signed_url')
    if url.startswith('/'):
        url=BASE+url if url.startswith('/storage/') else BASE+'/storage/v1'+url
    parsed=urlparse(url)
    if parsed.scheme not in ('http','https') or not parsed.netloc or parsed.netloc!=urlparse(BASE).netloc:
        raise StorageAuthorizationError('storage_invalid_signed_url')
    return path,url
def signed_read_url(path):
    if not configured() or not path: return None
    try:
        r=requests.post(f'{BASE}/storage/v1/object/sign/musician-demos/{path}',headers=headers(),json={'expiresIn':900},timeout=10)
        if r.status_code>=300: return None
        url=r.json().get('signedURL'); return (BASE+'/storage/v1'+url) if url and url.startswith('/') else url
    except requests.RequestException: return None
