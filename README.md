# Instro

**Discover. Connect. Book.** A marketplace for instrumental musicians, with public discovery, musician profiles, performance demos, role-aware booking management, and separate musician and client dashboards.

## Stack

- React, Vite, TypeScript, Tailwind CSS, React Router, TanStack Query, React Hook Form, Zod, Lucide React
- Django, Django REST Framework, Simple JWT, django-filter, drf-spectacular
- Supabase PostgreSQL and private Supabase Storage buckets

## Local development

Requirements: Python 3.11+, Node.js 20+, npm, and `ffprobe` (FFmpeg) for server-side video duration verification.

### Backend

```bash
cd backend
python -m venv .venv
. .venv/bin/activate           # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env           # fill values if using Supabase; SQLite works without it
python manage.py migrate
python manage.py seed_instruments
python manage.py setup_storage  # after configuring Supabase credentials
python manage.py test
python manage.py runserver
```

Django serves the API at `http://localhost:8000/api/v1/`. Admin is at `/admin/` and Swagger is at `/api/docs/`.

The default local DB is SQLite. Set `DATABASE_URL` to the direct Supabase PostgreSQL URI to use Supabase. Set `DB_SSL_REQUIRE=true` for hosted PostgreSQL.

### Frontend

```bash
cd frontend
npm install
cp .env.example .env.local
npm run build
npm test
npm run dev
```

Open `http://localhost:5173`. `VITE_API_URL` defaults to the local Django API. `VITE_SUPABASE_URL` is used to display public avatar URLs and is safe to expose. Never add a service-role key to frontend variables.

### Google authentication

Create a **Web application** OAuth client ID in Google Cloud Console. Add `http://localhost:5173` and the production frontend origin (for example, `https://instro.onrender.com`) to its authorized JavaScript origins. This integration uses Google Identity Services' ID-token button; it does not need a redirect URI.

Set the same client ID in both environments:

- Frontend build environment: `VITE_GOOGLE_CLIENT_ID`
- Django backend environment: `GOOGLE_CLIENT_ID`

For local development, put the frontend value in `frontend/.env.local` and the backend value in `backend/.env`. On Render, set `VITE_GOOGLE_CLIENT_ID` on the Static Site and `GOOGLE_CLIENT_ID` on the Django Web Service, then redeploy both. The client ID is public browser configuration; do not put a Google client secret in the frontend. Run `python manage.py migrate` after deploying the backend to add the Google subject field.

The Google button is available on both login and registration. New users who register through Google receive the selected role. Google sign-in does not silently claim an existing password account by email: sign in with that account first, then connect Google from Account Settings. Existing account roles stay unchanged.

## Supabase setup

1. Create a Supabase project and copy its project URL and database password.
2. Set `DATABASE_URL` to the project's direct PostgreSQL connection string (port 5432), URL-encoding special characters in the password. For IPv4-only hosts, use the provider's session pooler connection details instead.
3. Set `SUPABASE_URL` and the **service-role key** in the backend environment only. Set `DB_SSL_REQUIRE=true`.
4. Create two Storage buckets: `musician-avatars` and `musician-demos`. Keep `musician-demos` private. `musician-avatars` is public so profile cards can load images without per-card signed URL requests.
5. Run `python manage.py setup_storage` from `backend/` to create both buckets with the expected public/private visibility, size limits, and MIME types. Existing buckets are reported for manual settings review. Configure bucket limits: avatar images 5 MB and `image/jpeg`, `image/png`, `image/webp`; demo videos 100 MB and `video/mp4`, `video/webm`, `video/quicktime`, `video/ogg`.
6. The backend signs uploads using the service role. Upload paths are namespaced per user. Demo playback URLs are signed for 15 minutes. Install `ffprobe` on the backend host; demo confirmation downloads the uploaded object and checks its actual duration using `ffprobe` before making it active.
7. Run Django migrations and `seed_instruments` against the Supabase database.

The frontend uploads directly using short-lived Supabase signed upload URLs; the service-role key stays on the backend. Profile avatars use the public bucket URL. Demos stay private and are delivered with signed read URLs.

## API outline

- `POST /api/v1/auth/register/`, `POST /api/v1/auth/google/`, authenticated `POST /api/v1/auth/google/link/`, `POST /auth/token/`, `POST /auth/token/refresh/`, `GET/PATCH /auth/me/`
- `GET /instruments/`
- `GET /musicians/` with `search`, `primary_instrument__slug`, `city`, `country`, `min_years`, `max_years`, `ordering`, and `page`
- `GET /musicians/{id}/`
- `GET/PUT /musicians/me/profile/`
- `POST /media/authorize/`, `POST /media/demo/confirm/`
- `GET/POST /bookings/`, `GET /bookings/{id}/`, `POST /bookings/{id}/respond/`, `POST /bookings/{id}/cancel/`
- `GET /dashboard/`
- OpenAPI JSON at `/api/schema/`, Swagger UI at `/api/docs/`

## Deployment

Build the frontend with `npm run build` and deploy `frontend/dist` to Vercel or another static host. Set `VITE_API_URL` to the deployed API base and `VITE_SUPABASE_URL` to the Supabase project URL.

Run Django on a Python host with `gunicorn instro.wsgi:application` from `backend/`. Configure the backend environment variables from `backend/.env.example`, set `DJANGO_DEBUG=false`, set production `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `CORS_ALLOWED_ORIGINS`, then run migrations and `collectstatic`. Ensure the host includes `ffprobe` for video confirmation. Configure TLS and use the host's recommended PostgreSQL network settings. No deployment has been performed by this repository setup.

Free-tier limits and availability differ by provider and can change; monitor database, storage, and egress usage.

## Troubleshooting

- **CORS error:** Add the exact frontend origin to `CORS_ALLOWED_ORIGINS` and restart Django.
- **Database connection failure:** Check the URL, escaped password characters, SSL requirement, and host networking. The direct DB host may require IPv6; use Supabase's session pooler when necessary.
- **Uploads fail:** Confirm the exact bucket names, file size and content-type limits, `SUPABASE_URL`, and backend-only service-role key.
- **Demo cannot be verified:** Install `ffprobe` on the backend host and set `FFPROBE_PATH` if it is not on `PATH`.
- **Profile is not discoverable:** Fill the display name, instrument selection including the primary instrument, biography, city, and country.

## Security notes

JWT tokens are stored in browser local storage for this MVP. The backend enforces account role, booking ownership, profile ownership, upload namespace, and duration/size checks. Use HTTPS in deployment. Storage credentials must remain server-side. Authentication and upload-authorization endpoints are throttled.
