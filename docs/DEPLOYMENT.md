# RoadResQ Deployment Guide (Skeleton)

## Local / Academic Demo
1. Copy `.env.example` to `.env` and set local `SECRET_KEY` and `JWT_SECRET_KEY`.
2. Install backend dependencies in `backend/.venv`.
3. Run migrations (`flask db upgrade`) and seed fake demo data (`python scripts/seed.py`).
4. Start the Flask server (`python run.py`).

## Hosted Deployment Checklist (Stage 6 / Stage 10)
- Enforce HTTPS (`SESSION_COOKIE_SECURE=True`).
- Use PostgreSQL via `DATABASE_URL`.
- Store uploads on persistent non-static storage.
- Supply all secrets via environment variables; never commit `.env`.
- Verify `reset_db.py` refuses to run when `FLASK_ENV=production`.
