# StockRoom: multi-tenant inventory management

Django REST Framework + PostgreSQL + React (Vite).

## Quickest way (SQLite, only Python and Node needed)
Keep `USE_SQLITE=1` in `.env` and follow "Run without Docker". PostgreSQL is the intended database:
set `USE_SQLITE=0` to use it. On SQLite, row locking does not exist, so the parallel-sales test is
skipped.

## Run with Docker
```bash
cp .env.example .env        # then edit SECRET_KEY and POSTGRES_PASSWORD
docker compose up --build
```
- App: http://localhost:5173
- API docs: http://localhost:8000/api/docs/

## Run without Docker
Needs Python 3.10+ and Node 22.12+. With `USE_SQLITE=0` also PostgreSQL (the user needs `CREATEDB`).
```bash
cp .env.example .env
cd backend
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate && python manage.py seed_demo && python manage.py runserver
# second terminal
cd frontend && npm ci && npm run dev
```

## Demo logins (created by `seed_demo`, password `DemoPass@123`)
| Email | Role |
|---|---|
| admin@demo.com | Admin |
| manager@demo.com | Manager |
| staff@demo.com | Staff |

## Tests and linting
```bash
cd backend && python manage.py test && ruff check .
cd frontend && npm run lint && npm run build
```

## Architecture decisions
- **One Django app (`stock`)** so the code is easy to follow.
- **Shared database, `company` column on every business table.** Isolation is enforced in
  `TenantViewSet` (queryset), `TenantRelatedField` (ids in request bodies), permission classes and
  the stock logic.
- **Ledger plus `StockLevel` table**, updated in one transaction: history is kept and reads are fast.
- **Row lock on the product** during a movement, to prevent overselling.
- **Weighted average cost per product per company.**
- **JWT:** 15 minute access token, 7 day refresh token.
- **Vite proxy**, so no CORS setup is needed.

## Choices I made where the task was open
- Staff may record `PURCHASE_IN` and `SALE_OUT` only, and see only their own movement history.
- `ADJUSTMENT` and `RETURN` take exactly one warehouse: `from` removes stock, `to` adds it.
- One email belongs to one company.
- The invite link is logged and returned to the admin instead of being emailed.

## Known limits
- Refresh tokens are not rotated or blacklisted, so logout only removes them from the browser.
- The stock summary report runs one query per warehouse.
- Tokens are in `localStorage`, which a script injected by XSS could read. httpOnly cookies would be safer.
- Dropdowns load at most 100 items; a search-as-you-type box is needed beyond that.
- Ledger immutability is enforced by the application, not by a database trigger.
- The auth rate limit (10 per minute per IP) is counted in memory per process. Behind the Vite
  proxy, all users share one IP.
- Docker runs development servers. Production needs gunicorn, a built frontend and `DEBUG=0`.
- An inactive warehouse cannot receive or send stock, so move its stock out first.
- Log out before opening an invite link in the same browser.

## Skipped, and why
All bonus items (CSV, live notifications, barcode scanner, subscription plans, Celery). The time went
into tenant isolation and stock correctness, which carry the most marks.

## With more time
httpOnly cookie auth, real email, database trigger for the ledger, frontend tests, CI,
production Docker setup.
