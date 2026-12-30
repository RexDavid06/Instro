import os, uuid, requests
from django.core.exceptions import ValidationError
BASE=os.getenv('SUPABASE_URL','').rstrip('/'); KEY=os.getenv('SUPABASE_SERVICE_ROLE_KEY','')
def configured(): return bool(BASE and KEY)
def headers(): return {'apikey':KEY,'Authorization':f'Bearer {KEY}','Content-Type':'application/json'}
def sign_upload(bucket,filename,content_type,user_id):
    if not configured(): raise ValidationError('Supabase Storage is not configured.')
    ext=filename.rsplit('.',1)[-1].lower() if '.' in filename else ''; path=f'users/{user_id}/{uuid.uuid4().hex}.{ext}'
    r=requests.post(f'{BASE}/storage/v1/object/upload/sign/{bucket}/{path}',headers=headers(),json={'contentType':content_type},timeout=15)
    if r.status_code>=300: raise ValidationError('Storage could not authorize this upload.')
    result=r.json(); url=result.get('url') or result.get('signedURL')
    if url and url.startswith('/'): url=BASE+'/storage/v1'+url if not url.startswith('/storage') else BASE+url
    return path,url
def signed_read_url(path):
    if not configured() or not path: return None
    try:
        r=requests.post(f'{BASE}/storage/v1/object/sign/musician-demos/{path}',headers=headers(),json={'expiresIn':900},timeout=10)
        if r.status_code>=300: return None
        url=r.json().get('signedURL'); return (BASE+'/storage/v1'+url) if url and url.startswith('/') else url
    except requests.RequestException: return None
