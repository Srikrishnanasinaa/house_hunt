# House Hunt

A full stack property marketplace built with **Python and Flask**. People list homes for sale or rent, search and filter them, save favourites, message sellers, and track their listings on a dashboard.

![CI](https://github.com/Srikrishnanasinaa/house_hunt/actions/workflows/ci.yml/badge.svg)

> Based on a Java Spring Boot project (`house_hunt`) by a friend. I ported the backend to Python, kept its layered structure, fixed several bugs, built a web frontend, and added many new features (see "What I added").

**Stack:** Python 3.12, Flask, SQLite, JWT (PyJWT), vanilla JavaScript, Docker, GitHub Actions, unittest/pytest

![Browse](docs/browse.png)
![Listing with EMI calculator](docs/listing.png)
![Seller dashboard](docs/dashboard.png)


## Features
- Register and log in (hashed passwords, JWT, login lockout after 5 failures)
- Listings with photo, price, bedrooms, bathrooms, area, type and sale or rent
- Search by location, max price, bedrooms, type and sale/rent; sorting and pagination
- Listing page with view counter, EMI calculator and similar listings
- Save favourites, message sellers, seller inbox
- Seller dashboard (listings, views, saves, messages) and "mark as sold or rented"
- Auto-generated API docs at `/api/docs`, health check at `/api/health`
- Security headers (CSP, nosniff, frame denial), parameterised SQL, image-only uploads
- Automatic database upgrades and a one-command demo data loader

## Quick start
```bash
python -m venv .venv
.venv\Scripts\activate           # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
flask --app wsgi seed-demo       # optional: 12 demo listings (demo_seller / demo_buyer, password demo1234)
flask --app wsgi run --debug     # http://127.0.0.1:5000
python -m pytest -q              # 19 tests
```
Docker: `docker compose up --build`, then open http://localhost:8000. Deploy: `render.yaml` is included.

## Architecture
```mermaid
flowchart LR
  B[Browser: HTML, CSS, JS] -->|JSON + JWT| C[Controllers]
  C --> S[Services: rules, ownership]
  S --> R[Repositories: SQL]
  R --> D[(SQLite)]
  S --> F[File storage: uploads]
```
| Layer | Files |
|---|---|
| Controllers (HTTP) | `auth_controller.py`, `property_controller.py`, `engagement_controller.py`, `docs.py` |
| Services (rules) | `services.py` |
| Repositories (SQL) | `repositories.py` |
| Schema and upgrades | `db.py` |
| Auth | `security.py` |
| Demo data | `seed.py` |

## API
Full list with auth requirements: run the app and open `/api/docs`. A test fails if a route is added without being documented.

## What I added to the original
Python port; web frontend; listing details; filters, sorting, pagination; favourites; messaging; dashboard; sold/rented status; EMI calculator; similar listings; login lockout; security headers; API docs; demo data; Docker and CI; database migration; 19 tests.

Bugs fixed from the Java version: password hashes in API responses, crash on `/my-properties` when logged out, photo erased on edit, 500 errors instead of 403/404, JWT key regenerated on every restart, any file type uploadable, database password hard-coded.

## Limits and next steps
SQLite suits a demo, not heavy traffic (next: SQLAlchemy + PostgreSQL). The login lockout is stored in memory, so a multi-server deployment needs Redis. Uploaded photos live on local disk (next: S3). Search is a SQL `LIKE` (next: full-text search).

See `docs/INTERVIEW_GUIDE.md` for resume bullets and interview answers.
