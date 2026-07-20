# Trek — Trekking Management Application

A role-based web app (Flask + SQLite) for managing treks and bookings.
Three roles: **Admin**, **Trek Staff**, and **Trekker (User)**.

## Requirements
- Python 3.11+
- pip

## How to run

```bash
pip install -r requirements.txt
python run.py
```

Open **http://127.0.0.1:5000/** in your browser.
The database (`trek.db`) and admin account are created automatically on first run.

## Login

**Admin** (pre-created):
- Email: `admin@trek.com`
- Password: `admin123`

Staff and trekkers sign up via **Register**. Staff accounts need admin approval
before they can log in; trekkers can log in immediately.

## Files
- `run.py` — starts the app
- `config.py` — settings and admin credentials
- `app/` — application code (models, routes, templates)
- `api.yaml` — API definition (OpenAPI)
