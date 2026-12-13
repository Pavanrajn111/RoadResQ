# RoadResQ

**Smart Vehicle Breakdown and Roadside Assistance Management Platform**

> **Safety Notice:** RoadResQ is a roadside-assistance coordination platform, **not** an emergency service. In immediate danger or a medical/police/fire emergency, contact your local emergency services. The initial version has no live GPS tracking, no guaranteed ETA, and no online payments. All prices shown are **estimates** until a quotation is confirmed.

## Stack
- **Backend:** Python 3.12 (3.11+ compatible), Flask (application factory + blueprints), SQLAlchemy 2.x, Flask-Migrate (Alembic), Marshmallow, Flask-Limiter, Pillow, Argon2 (`argon2-cffi`), pytest.
- **Database:** SQLite (`PRAGMA foreign_keys=ON`) for local development/demo; PostgreSQL-compatible schema & queries for hosted deployment.
- **Web:** Jinja2 + Bootstrap 5 + vanilla JS (Palette: Navy `#0B1F3A`, Amber `#FF9F1C`, Off-white `#F6F8FB`).
- **Mobile (Stage 7+):** Flutter / Dart (Android only), using the same `/api/v1` backend.

## Local Setup (Backend)
```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy ..\.env.example ..\.env
```

## Running the App
```powershell
cd backend
python run.py
```
- Web health check: `http://127.0.0.1:5000/health`
- API health check: `http://127.0.0.1:5000/api/v1/health`

## Running Tests
```powershell
cd backend
pytest
```

## Generating API Docs from OpenAPI
```powershell
cd backend
python scripts/gen_api_docs.py
```

## Documentation
- [Requirements](docs/REQUIREMENTS.md)
- [OpenAPI Spec](docs/openapi.yaml)
- [API Reference](docs/API_SPEC.md)
- [Database Design](docs/DATABASE.md)
- [Test Plan](docs/TEST_PLAN.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Demo Provider Mode](docs/DEMO_PROVIDER_MODE.md)
- [Decisions Log](docs/DECISIONS.md)
- [Team Roles](docs/TEAM.md)
