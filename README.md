# EPSS AA01 Refill Monitoring, Management and Analysis System

Full-stack web application for **Ethiopian Pharmaceuticals Supply Service (EPSS) — Addis Ababa Branch 1 (AA01)** to record, review, approve and analyze pharmaceutical refills received from EPSS Head Office.

**Central design rule:** the same pharmaceutical item may be refilled many times in the same month (even the same day, with identical or different expiry dates). Every delivery/lot is a separate, uniquely identified transaction; records are **never** merged or overwritten.

## Implemented features

- Complete master catalogue of **1,014 pharmaceutical items** (description, annual quantity, quarter quantity, AMC, plus unit and product type), each with a stable unique `item_code`.
- Role-based individual accounts: **Demand Officer**, **Store Manager Leader**, **Administrator** (JWT login, password hashing).
- Add Refill Entry: master data auto-filled and read-only; only SOH, expiry date, refill quantity, refill date and recommendation entered manually; recommendation options exactly as specified; optional justification; accidental-duplicate warning that can be confirmed (legitimate repeats always allowed); status `PENDING` on submission.
- Review & Approval: manager independently accepts or rejects each transaction with a required decision remark; reviewer and timestamp stored in a separate `ReviewRecord` table plus audit log; officers cannot approve their own entries; managers cannot alter original quantities/expiry dates.
- Dashboard: 7 indicators, month/status/search filters, product-type bars, approval-status bars, recent entries.
- Refill Register: full history with filters (month, status, item/text, sort by refill date or expiry date), individual transaction detail modal (including review history), CSV export preserving every transaction.
- Monthly Analysis: overall summary, item-level analysis (annual/quarter/AMC, total transactions/quantity, individual refill & expiry dates, quantity by expiry date, statuses), repeated-refill analysis, expiry-date analysis with **actual reporting date** categories (Within 3 months / Within 6 months / More than 6 months) and identical/different expiry detection.
- Reports: downloadable **Excel (.xlsx)** and **PDF** monthly reports with 5–6 sections, including individual transactions sheet/section.
- Master Data admin management: edit catalogue items or import an updated official Excel workbook without deleting historical transactions.
- User Management & Audit Trail (admin): create/edit users, view all important actions with user and date/time.
- Responsive EPSS-styled interface (desktop, tablet, mobile).

## Project structure

```
New folder/
├── backend/                  # Django 5 + Django REST Framework + SimpleJWT
│   ├── config/               # settings, urls, pagination, SPA serving
│   ├── apps/
│   │   ├── accounts/         # custom User model, roles, permissions, user API
│   │   ├── masterdata/       # PharmaceuticalItem, Excel import, seed command
│   │   ├── refills/          # RefillTransaction, ReviewRecord, dashboard, analysis, XLSX/PDF reports
│   │   └── audit/            # AuditLog model, middleware, API
│   ├── fixtures/master_items.json  # the 1,014-item initial catalogue
│   ├── requirements.txt
│   └── manage.py
├── frontend/                 # React 18 + Vite
│   └── src/pages/            # Dashboard, MasterData, AddRefill, RefillRegister,
│                             # ReviewApproval, MonthlyAnalysis, Reports, UserManagement
└── EPSS_AA01_Refill_Monitoring_System_v2.html  # original single-file reference app (kept)
```

## Quick start (Windows / local development)

From the project root (`C:\Users\LAPTOP W10 64B\New folder`) you can also run:
- `npm run setup` — install Python + JS dependencies, migrate DB, seed 1,014 items, create default users.
- `npm run dev` — start the React dev server (same as `npm --prefix frontend run dev`).
- `npm run dev:backend` — start Django on port 8000 (run this in a second terminal).
- `npm run start` — build React and serve everything from Django on port 8000.

### 1. Backend

```powershell
cd "C:\Users\LAPTOP W10 64B\New folder\backend"
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_master_data
python manage.py create_default_users
python manage.py runserver 0.0.0.0:8000
```

The SQLite database (`backend/db.sqlite3`) is created automatically and already seeded with 1,014 items and the default accounts.

### 2. Frontend

```powershell
cd "C:\Users\LAPTOP W10 64B\New folder\frontend"
npm install
npm run dev
```

Open **http://localhost:5173**. Vite proxies `/api` to `http://127.0.0.1:8000`.

### Single-server mode (production-like)

Build the React app and browse **http://localhost:8000** directly (Django serves the SPA):

```powershell
cd "C:\Users\LAPTOP W10 64B\New folder\frontend"
npm run build
cd "..\backend"
python manage.py runserver 0.0.0.0:8000
```

## Default accounts (change before deployment)

| Username | Password | Role |
|---|---|---|
| `demand_officer` | `Demand@AA01!2026` | Demand Officer |
| `store_manager` | `Manager@AA01!2026` | Store Manager Leader |
| `admin` | `Admin@AA01!2026` | Administrator |

Create additional individual accounts under **User Management** (admin only).

## PostgreSQL / centralized deployment

Set environment variables (or a `backend/.env` file — see `backend/.env.example`):

```
DJANGO_SECRET_KEY=<long-random-secret>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=epss-aa01-server,localhost
CORS_ALLOWED_ORIGINS=http://epss-aa01-server
POSTGRES_DB=epss_aa01
POSTGRES_USER=epss_user
POSTGRES_PASSWORD=<password>
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

Then run `python manage.py migrate`, `python manage.py seed_master_data`, `python manage.py create_default_users`, `python manage.py collectstatic`, and serve with a production WSGI server (e.g. Gunicorn/Waitress) behind HTTPS. Schedule regular database backups (`pg_dump`).

To load master data from the official Excel workbook instead of the bundled JSON:

```powershell
python manage.py seed_master_data --excel "C:\path\to\workbook.xlsx"
```

Administrators can also upload a new official workbook through **Master Data → Import master data**; items are matched by normalized description so item codes and refill history are preserved.

## API endpoints

| Endpoint | Purpose |
|---|---|
| `POST /api/auth/token/`, `/refresh/` | JWT login / refresh |
| `GET /api/auth/me/` | Current user and role |
| `/api/auth/users/` | User management (admin) |
| `/api/master-data/items/` | Searchable catalogue (read-only for non-admins) |
| `/api/master-data/import/` | Admin Excel import |
| `/api/refills/transactions/` | Create/list/detail refill transactions (no uniqueness on item/date/expiry) |
| `POST /api/refills/transactions/{id}/review/` | Manager accept/reject with remark |
| `GET /api/refills/dashboard/?month=YYYY-MM` | Dashboard indicators |
| `GET /api/refills/analysis/?month=YYYY-MM` | Full item-level, repeated and expiry analysis |
| `GET /api/refills/reports/xlsx/?month=YYYY-MM` | Excel report |
| `GET /api/refills/reports/pdf/?month=YYYY-MM` | PDF report |
| `/api/audit/logs/` | Audit trail (admin) |

## Tests

```powershell
cd "C:\Users\LAPTOP W10 64B\New folder\backend"
python manage.py test apps.refills.tests
```

Tests cover repeated transactions in the same month, accidental-duplicate confirmation, role permissions, review workflow, dashboard/analysis accuracy, and XLSX/PDF generation.
