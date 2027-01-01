# Instro API

The generated OpenAPI schema and Swagger interface are served by Django at `/api/schema/` and `/api/docs/`. The API is versioned under `/api/v1/`.

Booking status changes are role-limited: a musician may accept or decline a pending request assigned to their profile; its client may cancel pending or accepted requests. Accepted bookings can be completed on or after their event date by a participant. Booking fields, including the required `offered_fee` and default `NGN` `currency`, cannot be edited after submission. Every list endpoint is paginated.

Discovery (`GET /musicians/`, `GET /musicians/{id}/`, `POST /musicians/nearby/`) and booking creation (`POST /bookings/`) are client-only. Profile management (`GET/PUT /musicians/me/profile/`) and media authorization/confirmation are musician-only.

`GET/POST /feedback/` requires authentication and is limited to the authenticated user's own submissions (5/hour per user). Internal admin notes are never returned to non-staff users; administrators review feedback and update status/notes in Django Admin.
