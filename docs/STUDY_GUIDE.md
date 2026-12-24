# Study guide (read this before the interview)

## One-day study plan
| Time | Do | You can now explain |
|---|---|---|
| 1 hour | Run the app, try every page, log in as each role | What the project does |
| 1 hour | `models.py` and section 4 | The data |
| 2 hours | `stock_logic.py`, then section 8 | How stock changes |
| 1.5 hours | `views.py`, `urls.py`, `permissions.py`, section 7 | API and security |
| 1 hour | `serializers.py`, section 6 | Input checking and login |
| 1.5 hours | `api.js`, `App.jsx`, `pages/Products.jsx` | How React calls Django |
| 1 hour | Section 10, out loud | Interview answers |

The other pages work the same way as Products, so skim them.

## 1. The project in one paragraph
Many companies use one website to track their stock. Each company signs up and sees only its own
users, warehouses, products and movements. Stock is never typed in directly. You record a
**movement** (bought, sold, transferred...) and the system calculates the stock.

## 2. The design
```
Browser (React, port 5173)
   |  fetch("/api/v1/...")  + header "Authorization: Bearer <access token>"
   v
Vite proxy  -->  Django REST Framework (port 8000)
                   urls.py -> view -> permission -> serializer -> service -> model
                                                                               |
                                                                               v
                                                                          PostgreSQL
```
Words to know:
| Word | Meaning |
|---|---|
| Tenant | One company using the app |
| Model | A Python class that becomes a database table |
| Serializer | Turns JSON into Python (checking it) and back |
| View / ViewSet | Code that runs when a URL is called |
| Permission | Decides if this user may do this |
| Migration | A file that changes the database tables |
| Transaction | Several database steps that all succeed or all fail |
| JWT | A signed text that proves who you are |

## 3. Reading order (one file at a time)
Backend, in `backend/stock/`:
| # | File | Understand |
|---|---|---|
| 1 | `models.py` | The tables |
| 2 | `stock_logic.py` | **The most important file**: five numbered steps |
| 3 | `views.py` | What each URL does. Find `TenantViewSet` |
| 4 | `urls.py` | The list of URLs |
| 5 | `serializers.py` | Input checking |
| 6 | `permissions.py`, `helpers.py` | Roles, error format |
| 7 | `tests.py` | Proof that the rules work |

Frontend, in `frontend/src/`: `api.js`, `useFetch.js`, `App.jsx`, then `pages/`.

## 4. Data model
```
Company ─┬─ User (role)          ─ Invite, AuditLog
         ├─ Category ── Product (sku unique per company, average_cost)
         ├─ Warehouse
         ├─ Supplier
         ├─ StockLevel     (product + warehouse -> quantity)      current state
         └─ StockMovement  (type, product, from, to, qty, cost)   history, never edited
```

## 5. Follow one request: "sell 3 Arduinos"
1. `Movements.jsx` collects the form and calls `api("/movements/", "POST", values)`.
2. `api.js` adds the access token and sends it.
3. `urls.py` sends it to `MovementViewSet`.
4. JWT authentication finds the user. Staff are checked for allowed types.
5. `MovementSerializer` checks the data. Product and warehouse must be in the user's company.
6. `record_movement()` starts a transaction, locks the product, checks there is enough stock,
   updates `StockLevel`, adds a `StockMovement` and writes an audit log.
7. Django answers `201`. React shows "Movement recorded" and reloads the history.

## 6. Login and tokens
1. Login returns an **access** token (15 minutes) and a **refresh** token (7 days).
2. Every request sends the access token.
3. When it expires, the server answers `401`. `api.js` calls `/auth/refresh/`, saves the new
   access token and repeats the request. The user notices nothing.
4. Logout deletes both tokens from the browser. (More secure: blacklist them on the server.)

## 7. Tenant isolation (25% of the marks)
| Attack | What stops it |
|---|---|
| Company A opens `/products/<B's id>/` | `get_queryset` filters by company, so 404 |
| A sends B's warehouse id in a movement | `TenantRelatedField`, so 400 |
| A sends `"company": B` when creating | `company` is not a serializer field; the server sets it |
| Staff calls an admin URL by hand | Permission class, so 403 |

## 8. Weighted average cost
Buy 10 at ₹100, then 10 at ₹200: (1000 + 2000) / 20 = **₹150**.
Sell 5: the average stays ₹150, and stock value is 15 x 150 = **₹2250**.

## 9. All endpoints (all start with `/api/v1`)
| Method and URL | Who | Purpose |
|---|---|---|
| POST `/auth/signup/` | anyone | New company + admin |
| POST `/auth/login/`, `/auth/refresh/` | anyone with credentials/token | Tokens |
| POST `/auth/accept-invite/` | invited person | Join a company |
| GET `/auth/me/` | logged in | My name and role |
| GET, PATCH `/company/` | admin | Settings |
| GET, PATCH `/users/`, `/users/{id}/` | admin | List, change role, deactivate |
| GET, POST `/invites/` | admin | Invite people |
| GET `/audit-logs/` | admin | Who did what |
| `/products/`, `/categories/`, `/warehouses/`, `/suppliers/` | read: all, write: manager+ | CRUD |
| GET `/warehouses/{id}/stock/` | logged in | Stock in one warehouse |
| GET, POST `/movements/` | logged in (staff limited) | Ledger |
| GET `/reports/dashboard/`, `stock-summary/`, `low-stock/`, `valuation/`, `movements/` | manager+ | Reports |

Lists accept `?page=2&search=ard&ordering=name`. Errors look like
`{"error": {"code": "...", "message": "...", "details": {}}}`.

Try it yourself:
```bash
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@demo.com","password":"DemoPass@123"}'
curl http://localhost:8000/api/v1/products/ -H "Authorization: Bearer <access token>"
```

## 10. Likely interview questions
**Why not a database per company?** Harder to create and migrate. A company column is enough here;
the risk is a forgotten filter, so the filter sits in one base class and is tested.

**Why keep StockLevel if you have the ledger?** Adding up the whole ledger gets slower as it grows.

**Two people sell the last item together?** The product row is locked. The second waits, then sees
the new quantity and is rejected. See `ConcurrencyTests`.

**What does `transaction.atomic` do?** If a transfer removes from W1 and adding to W2 fails, the
removal is undone.

**How do you fix a wrong movement?** Add an ADJUSTMENT. History is never edited.

**Is hiding a button security?** No. The backend checks every request.

**Did you use AI?** Answer honestly: the task allows it. Say what you changed and tested yourself.

## 11. Practice changes (do these so the code becomes yours)
1. Add a `phone` field to Warehouse (model, migration, serializer, form).
2. Add a filter for supplier in movement history.
3. Show "Low" in red on the Products page when stock <= reorder level.
4. Write a test: a manager can create a warehouse.

## 12. Demo video script (5 minutes)
| Time | Show |
|---|---|
| 0:00 | Sign up a new company; its lists are empty |
| 0:45 | Add a warehouse and a product |
| 1:30 | Purchase, sale, transfer; try to oversell |
| 2:45 | Dashboard and reports |
| 3:30 | Invite a staff user; show the limited menu |
| 4:15 | Log in as the demo company: different data. Show the tests passing |
