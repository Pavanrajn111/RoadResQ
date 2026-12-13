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
   The idempotent seed includes representative request states and a fictional in-review complaint; it does not create fake identity/licence files.
4. Start the backend + web server:
   ```powershell
   .\.venv\Scripts\python.exe run.py
   ```
5. To point the Android debug app (`mobile/`) at the local backend on an Android emulator:
   ```bash
   flutter run --dart-define=API_BASE_URL=http://10.0.2.2:5000/api/v1
   ```

---

## 2. Hosted Deployment Requirements
- **HTTPS:** Terminate TLS at the reverse proxy and run with `FLASK_ENV=production` (`SESSION_COOKIE_SECURE=True`).
- **Runtime:** Install `backend/requirements.txt` and run the WSGI app with Gunicorn from `backend/`:
  ```sh
  gunicorn --workers 3 --bind 0.0.0.0:8000 'run:app'
  ```
- **Database:** Set `DATABASE_URL` to a managed PostgreSQL URL (`postgresql://...`; psycopg 3 is installed). Run `flask --app run.py db upgrade` as a release step before starting new workers.
- **Secrets and canonical URL:** Supply strong, independently generated `SECRET_KEY` and `JWT_SECRET_KEY` values, `DATABASE_URL`, and `PUBLIC_BASE_URL` (trusted HTTPS origin) via environment/secret manager; startup rejects missing or placeholder secrets and invalid public origins in production. Reset links use this configured origin rather than the incoming Host header. Never commit `.env`.
- **Uploads:** Mount durable private storage at an absolute `UPLOAD_FOLDER` path (outside `static/`) and share it across app instances, or use a durable network volume. Back it up and restrict filesystem access.
- **Password reset:** Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_SENDER`, and `PASSWORD_RESET_TOKEN_MINUTES`. SMTP with STARTTLS is used; reset links are single-use, expire, and invalidate previous sessions. Reset requests return an explicit service-unavailable error when email is not configured.
- **Location lookup:** "Use my location" is opt-in and requests browser/device permission only after a tap. It sends coordinates to OpenStreetMap Nominatim to suggest a PIN and locality; users can always enter these manually. The public Nominatim endpoint is suitable only for low-volume demos and is subject to its usage policy. Before production, configure a geocoding service with appropriate capacity/terms, privacy disclosure, and rate limiting; do not rely on the public endpoint for production traffic.
- **Android API URL:** Set the GitHub Actions repository variable `ROADRESQ_API_BASE_URL` to the deployed HTTPS API base (for example `https://api.example.com/api/v1`) before a CI APK build. CI deliberately fails if it is missing or not HTTPS, instead of producing an APK pointed at the Android emulator. Cleartext traffic is enabled only in the Android debug manifest for local development.
- **Release health:** Verify API `/api/v1/health`, migration success, writable persistent upload volume, HTTPS cookies, SMTP delivery, and PostgreSQL connectivity before directing traffic.
- **Safety Guard:** `backend/scripts/reset_db.py` explicitly refuses to execute when `FLASK_ENV=production`.

## 3. Android Release APK
- CI runs Flutter analysis/tests and `flutter build apk --release` with the required HTTPS URL; the APK is uploaded as the `roadresq-android-release` workflow artifact.
- Local release build from `mobile/`: `flutter pub get` followed by `flutter build apk --release --dart-define=API_BASE_URL=https://your-deployed-host/api/v1`.
