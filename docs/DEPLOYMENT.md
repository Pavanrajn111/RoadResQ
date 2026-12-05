# RoadResQ — Deployment & Operations Guide

## 1. Local Academic Demo
1. Create virtual environment and install pinned dependencies:
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set strong random `SECRET_KEY` and `JWT_SECRET_KEY`.
3. Apply Alembic migrations and seed fake Bengaluru demo data:
   ```powershell
   .\.venv\Scripts\python.exe -m flask --app run.py db upgrade
   .\.venv\Scripts\python.exe scripts/seed.py
   ```
4. Start the backend + web server:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
5. To point the Android app (`mobile/`) at the local backend on an Android emulator:
   ```bash
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:5000/api/v1
   ```

---

## 2. Hosted Deployment Requirements
- **HTTPS:** Terminate TLS at the reverse proxy and run with `FLASK_ENV=production` (`SESSION_COOKIE_SECURE=True`).
- **Database:** Set `DATABASE_URL` to a managed PostgreSQL instance; run `flask --app run.py db upgrade` during release.
- **Secrets:** Supply `SECRET_KEY`, `JWT_SECRET_KEY`, and `DATABASE_URL` strictly via environment variables; never commit `.env`.
- **Uploads:** Mount persistent private storage at `UPLOAD_FOLDER` (outside `static/`).
- **Safety Guard:** `backend/scripts/reset_db.py` explicitly refuses to execute when `FLASK_ENV=production`.
