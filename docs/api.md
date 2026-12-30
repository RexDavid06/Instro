# Instro API

The generated OpenAPI schema and Swagger interface are served by Django at `/api/schema/` and `/api/docs/`. The API is versioned under `/api/v1/`.

Booking status changes are role-limited: a musician may accept or decline a pending request assigned to their profile; its client may cancel pending or accepted requests. Booking fields cannot be edited after submission. Every list endpoint is paginated.
