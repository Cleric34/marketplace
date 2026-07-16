# Rural Farm Network → SupplyNexus Reuse Map

Source: https://github.com/Kishore-T-U/rural-farm-network  
Reality check: **Streamlit + JSON**, not Flask.

## What stayed (concept / logic)

| Concept | Where it lives now |
|---|---|
| Multi-actor marketplace | Roles: buyer, vendor, logistics (+ warehouse, finance, admin) |
| Demand posting | `POST /api/v1/orders` (buyer PO) |
| Farmer accepts / negotiates | Vendor portal + order visibility by `vendor_id` on line items |
| Agreements | `orders` + status machine + `transactions` |
| Transporter vehicle listing | Logistics shipment create (vehicle_name/no) |
| Transport bookings | `shipments` + `shipment_events` timeline |
| Reviews | `vendor_ratings` + AI vendor scoring |
| Gemini AI block | `app/services/ai_engine.py` + `/api/v1/ai/*` (heuristics; Gemini-ready) |
| Role-based dashboards | Streamlit nav gated by JWT roles |
| Sidebar + wide layout | Enterprise dark ERP shell |

## What changed

| Before | After |
|---|---|
| Single `app.py` | Modular FastAPI + services + UI |
| `farm_db.json` | SQLite SQLAlchemy models |
| Plaintext passwords | bcrypt hashes |
| `st.session_state` auth | JWT Bearer |
| Email == admin check | Hierarchical RBAC permissions |
| Crop/Tamil domain copy | Enterprise supply-chain language |
| Unsafe HTML theme | Controlled ERP CSS + no user HTML injection |

## What was removed

- Equipment rental marketplace (low enterprise judging value)
- Village / panchayat / sowing registry as primary UX
- Hardcoded `admin@demo.com` database wipe
- Legacy “passwordless old account” login bypass
- Bilingual EN/TA dictionary (can re-add i18n later)

## What was added

- Warehouses + inventory reservation
- Finance transactions + summary
- Hash-chained audit logs + verify endpoint
- AI suite: forecast, low-stock, vendor score, fraud, rebalance, NL copilot
- OpenAPI/Swagger
- Rate limiting + security headers
- Docker compose
- Smoke tests
- Seed demo tenants

## Code-level salvage notes

From original `app.py` patterns we intentionally reimplemented (not copy-pasted):

1. **Login/register forms** → `api/v1/auth.py` + Streamlit login card  
2. **Consumer demand form fields** (crop/qty/price) → order line items (product/qty) with server-side price  
3. **Agreement append** → transactional order create + audit  
4. **Transporter book flow** → shipment create + event  
5. **Gemini prompt structure** → AI insight envelope `{insight, confidence, recommended_actions, metrics}`  
