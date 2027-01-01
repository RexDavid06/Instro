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
5. Run `python manage.py setup_storage` from `backend/` to create both buckets with the expected public/private visibility, size limits, and MIME types. Existing buckets are reported for manual settings review and are not modified. Configure bucket limits: avatar images 5 MB and `image/jpeg`, `image/png`, `image/webp`; private demo videos 45 MiB and `video/mp4`, `video/webm`, `video/quicktime`, `video/ogg`.
6. The backend signs uploads using the service role. Upload paths are namespaced per user. Demo playback URLs are signed for 15 minutes. Demo confirmation downloads the uploaded object and checks its actual size and duration with `ffprobe` before making it active. Render's native runtime includes FFmpeg and its `ffprobe` utility; set `FFPROBE_PATH` only if deploying to a host where it is not on `PATH`.
7. Run Django migrations and `seed_instruments` against the Supabase database.

The frontend uploads directly using short-lived Supabase signed upload URLs; the service-role key stays on the backend. Profile avatars use the public bucket URL. Demos stay private and are delivered with signed read URLs.

## API outline

- `POST /api/v1/auth/register/`, `POST /api/v1/auth/google/`, authenticated `POST /api/v1/auth/google/link/`, `POST /api/v1/auth/token/` (email and password), `POST /api/v1/auth/token/refresh/`, `GET/PATCH /auth/me/`
- `GET /instruments/`
- `GET /musicians/` with `search`, `primary_instrument__slug`, `city`, `country`, `min_years`, `max_years`, `ordering`, and `page`
- `GET /musicians/{id}/`
- `GET/PUT /musicians/me/profile/`
- `POST /media/authorize/`, `POST /media/demo/confirm/`
- `GET/POST /bookings/`, `GET /bookings/{id}/`, `POST /bookings/{id}/respond/`, `POST /bookings/{id}/complete/`, `POST /bookings/{id}/cancel/`
- `GET/POST /feedback/` (authenticated, private to the submitting user; admin review is in Django Admin)
- `GET /dashboard/`
- OpenAPI JSON at `/api/schema/`, Swagger UI at `/api/docs/`

## Deployment

Build the frontend with `npm run build` and deploy `frontend/dist` to Vercel or another static host. Set `VITE_API_URL` to the deployed API base and `VITE_SUPABASE_URL` to the Supabase project URL.

For Render, set the service Root Directory to `backend`. The committed `Procfile` runs migrations, bootstraps the initial admin when needed, collects Django static files, and then starts Gunicorn. A Render dashboard Start Command override replaces the Procfile, so set the override to the full command below. Omitting `collectstatic` leaves the manifest-backed admin static storage empty and can make `/admin/login/` return HTTP 500:

```bash
python manage.py migrate --noinput && python manage.py seed_instruments && python manage.py bootstrap_admin && python manage.py collectstatic --noinput && gunicorn instro.wsgi:application
```

Set `DJANGO_DEBUG=false`, a unique production `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS=instro-backend-1sf2.onrender.com`, the production Supabase `DATABASE_URL`, and `DB_SSL_REQUIRE=true`. Keep the existing application settings for CORS, Google sign-in, and Supabase Storage as needed. WhiteNoise serves the collected Django admin assets through the same Render service. Configure TLS and use the host's recommended PostgreSQL network settings.

### Required environment variables

Backend (Render Web Service, root directory `backend`; see `backend/.env.example`):

- `DJANGO_SECRET_KEY` — unique strong secret.
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS` — comma-separated Render backend host(s).
- `CORS_ALLOWED_ORIGINS` — comma-separated exact frontend origin(s).
- `DATABASE_URL` — direct Supabase PostgreSQL URI (port 5432, URL-encoded password).
- `DB_SSL_REQUIRE=true`
- `SUPABASE_URL` — Supabase project URL.
- `SUPABASE_SERVICE_ROLE_KEY` — backend only; never expose to the browser.
- `GOOGLE_CLIENT_ID` — same Web OAuth client ID as the frontend.
- `FFPROBE_PATH` — optional if `ffprobe` is on `PATH` (Render's native runtime includes it).
- `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` — needed only to create the first Django admin on startup; see below.

Frontend (Vercel or static host build; see `frontend/.env.example`):

- `VITE_API_URL` — production API base, e.g. `https://instro-backend-1sf2.onrender.com/api/v1` (defaults to that URL automatically in production builds).
- `VITE_SUPABASE_URL` — public Supabase project URL for avatar URLs.
- `VITE_GOOGLE_CLIENT_ID` — Google Web OAuth client ID.

### Create a production admin account

Set these backend-only Render environment variables before the next deploy:

```text
DJANGO_SUPERUSER_USERNAME=<the admin login name you choose>
DJANGO_SUPERUSER_EMAIL=<the admin email you control>
DJANGO_SUPERUSER_PASSWORD=<a unique strong password>
```

On startup, `bootstrap_admin` creates the first Django superuser with those credentials and the ordinary `client` marketplace role. Django superuser status grants the admin permissions; it does not add an admin role to public registration. If any superuser already exists in the production database, the command reports that fact and leaves every account and password unchanged. After confirming the first admin can log in, you can remove `DJANGO_SUPERUSER_PASSWORD` from Render; subsequent starts will see the existing superuser and skip credential validation. Never put real credentials in GitHub, the README, or frontend variables.

Open [https://instro-backend-1sf2.onrender.com/admin/](https://instro-backend-1sf2.onrender.com/admin/) and log in with the configured username and password. The admin uses Django's session authentication and CSRF protection over HTTPS.

Free-tier limits and availability differ by provider and can change; monitor database, storage, and egress usage.

## Troubleshooting

- **CORS error:** Add the exact frontend origin to `CORS_ALLOWED_ORIGINS` and restart Django.
- **Database connection failure:** Check the URL, escaped password characters, SSL requirement, and host networking. The direct DB host may require IPv6; use Supabase's session pooler when necessary.
- **Uploads fail:** Confirm the exact bucket names, file size and content-type limits, `SUPABASE_URL`, and backend-only service-role key.
- **Demo cannot be verified:** Confirm `ffprobe -version` works in the backend environment and set `FFPROBE_PATH` if the executable is not on `PATH`.
- **Profile is not discoverable:** Fill the display name, instrument selection including the primary instrument, biography, city, and country.

## Security notes

JWT tokens are stored in browser local storage for this MVP. The backend enforces account role, booking ownership, profile ownership, upload namespace, and duration/size checks. Use HTTPS in deployment. Storage credentials must remain server-side. Authentication and upload-authorization endpoints are throttled.
