# SupplyNexus

**AI Multi-Vendor Marketplace & Logistics Management Platform**

Enterprise workflow automation for buyers, independent vendors, warehouses, logistics providers, and finance — with hierarchical RBAC, immutable audit logs, and actionable AI recommendations.

> Transformed from [rural-farm-network](https://github.com/Kishore-T-U/rural-farm-network) domain concepts (buyer demand → vendor fulfillment → transport) into an enterprise supply-chain command center.

---

## AI / Generative Model Disclosure (BYOK — required)

SupplyNexus AI features use **real LLM APIs** with **Bring Your Own Key (BYOK)**.

### Provider & model versions

| Provider | Default model | Also supported in UI |
|---|---|---|
| **OpenAI** | `gpt-4o-mini` | `gpt-4o`, `gpt-4.1-mini`, `gpt-4.1` |
| **Google Gemini** | `gemini-1.5-flash` | `gemini-1.5-pro`, `gemini-2.0-flash` |

### What is NOT used
- No hardcoded AI answers
- No mocked LLM responses
- No rule-based logic disguised as generative AI

### How evaluators configure AI without code changes
1. Login as admin (`admin@supplynexus.com` / `Demo@12345`)
2. Open **AI Settings** in the sidebar
3. Select provider + model
4. Paste your own API key
5. Save → **Test Connection**
6. Use **AI Copilot** / forecast / vendor score / fraud endpoints

Runtime settings are stored for the running deployment (not committed to git).  
Details: [`docs/AI_BYOK.md`](docs/AI_BYOK.md)

---

## Why SupplyNexus (judging narrative)

| Pillar | Implementation |
|---|---|
| Multi-vendor marketplace | Products per vendor, multi-line POs, vendor performance scoring |
| Real-time inventory | `quantity_on_hand` + `quantity_reserved` with transactional allocation |
| Order lifecycle | `draft → placed → allocated → shipped → delivered → closed` |
| Warehouse management | Multi-warehouse stock, AI allocation, rebalance suggestions |
| Logistics | Shipments, tracking timeline, cost/ETA optimization |
| AI | Real LLM (OpenAI/Gemini BYOK) for forecast, scoring, fraud, rebalance, NL copilot |
| Security | bcrypt, JWT, RBAC, rate limits, secure headers, IDOR checks, audit hash-chain |
| Enterprise UX | Dark ERP command center (Streamlit) + OpenAPI (`/docs`) |

---

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│  Streamlit Command Center (role-aware ERP shell)         │
│  Buyer · Vendor · Warehouse · Logistics · Finance · Admin│
└───────────────────────────┬──────────────────────────────┘
                            │ JWT Bearer
┌───────────────────────────▼──────────────────────────────┐
│  FastAPI  /api/v1/*   (+ /docs OpenAPI)                  │
│  Auth · Catalog · Orders · Shipments · AI · Finance      │
│  RBAC middleware · Rate limit · Security headers         │
└───────────────────────────┬──────────────────────────────┘
                            │
┌───────────────────────────▼──────────────────────────────┐
│  SQLite + SQLAlchemy (WAL, FK)                           │
│  Hash-chained audit_logs (append-only integrity)         │
└──────────────────────────────────────────────────────────┘
```

### Mapping from Rural Farm Network → SupplyNexus

| Old (farm) | New (enterprise) | Status |
|---|---|---|
| Consumer | Buyer | **Repurposed** |
| Farmer | Vendor | **Repurposed** |
| Transporter / transport_bookings | Logistics / shipments + events | **Repurposed** |
| demands + agreements | orders + order_items + status machine | **Upgraded** |
| sowing_data | warehouse inventory signals / forecasts | **Repurposed** |
| equipment rental | Removed from core MVP | **Removed** |
| reviews | vendor_ratings + AI vendor score | **Upgraded** |
| Gemini crop forecast | AI engine (heuristics + optional Gemini later) | **Upgraded** |
| farm_db.json + plaintext passwords | SQLite + bcrypt + JWT | **Replaced** |
| Streamlit monolith only | FastAPI core + Streamlit shell | **Split** |
| Tamil/EN farm copy | Enterprise EN ERP UX | **Changed** |
| admin@demo.com wipe | Super admin + immutable audit | **Replaced** |

---

## Quick start (local)

### 1. Install

```bash
cd supplynexus
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
```

### 2. Seed demo data

```bash
python scripts/seed.py
```

### 3. Run API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Health: http://127.0.0.1:8000/health  
- Swagger: http://127.0.0.1:8000/docs  

### 4. Run Command Center UI

```bash
# new terminal, same venv
export API_BASE_URL=http://127.0.0.1:8000
streamlit run app/ui/streamlit_app.py --server.port 8501
```

UI: http://127.0.0.1:8501

---

## Demo credentials

**Password for all:** `Demo@12345`

| Email | Role |
|---|---|
| `superadmin@supplynexus.com` | Super Admin |
| `admin@supplynexus.com` | Admin |
| `buyer@acme.com` | Buyer |
| `buyer2@globex.com` | Buyer |
| `vendor@northsteel.com` | Vendor (A-tier) |
| `vendor@packlite.com` | Vendor |
| `vendor@agrochem.com` | Vendor (riskier) |
| `warehouse@supplynexus.com` | Warehouse Manager |
| `logistics@fastmove.com` | Logistics |
| `finance@supplynexus.com` | Finance |

---

## 5-minute live demo script

1. **Login** as `admin@supplynexus.com` → Overview KPIs + AI brief  
2. **Buyer** (`buyer@acme.com`) → place multi-SKU order (rush)  
3. **Warehouse** → AI low-stock → **Allocate** order (blank WH = AI pick)  
4. **Logistics** → create shipment → status `in_transit` → `delivered`  
5. **Finance** → GMV / pending vs completed transactions  
6. **AI Copilot** → “vendor scores” / “rebalance inventory” / “fraud signals”  
7. **Audit** → show hash-chain **VALID** after the full flow  
8. **Attack demo** → login as buyer, try another user’s order ID → **403**

---

## API surface (v1)

| Method | Path | Permission |
|---|---|---|
| POST | `/api/v1/auth/register` | public (limited roles) |
| POST | `/api/v1/auth/login` | public (rate limited) |
| GET | `/api/v1/auth/me` | auth |
| GET/POST | `/api/v1/products` | product:read/write |
| GET | `/api/v1/warehouses` | inventory:read |
| GET/POST | `/api/v1/inventory` · `/inventory/adjust` | inventory:* |
| GET/POST | `/api/v1/orders` | order:* |
| POST | `/api/v1/orders/{id}/allocate` | order:manage |
| POST | `/api/v1/orders/{id}/status/{status}` | order:manage |
| GET/POST | `/api/v1/shipments` | shipment:* |
| POST | `/api/v1/shipments/{id}/status` | shipment:write |
| GET | `/api/v1/ai/*` | ai:query |
| POST | `/api/v1/ai/copilot` | ai:query |
| GET | `/api/v1/finance/*` | finance:read |
| GET | `/api/v1/audit/logs` · `/audit/verify` | audit:read |
| GET | `/api/v1/analytics/overview` | analytics:read |
| GET | `/api/v1/notifications` | notification:read |

Consistent envelope:

```json
{ "success": true, "message": "success", "data": {}, "meta": { "page": 1, "total": 10 } }
```

---

## Security controls (attack-round ready)

- **Passwords:** bcrypt (passlib), never plaintext  
- **AuthN:** JWT Bearer (`sub` = user id), short TTL  
- **AuthZ:** permission matrix + route dependencies; roles reloaded from DB  
- **IDOR:** buyers/vendors/logistics scoped to own resources  
- **Validation:** Pydantic bounds on qty/price/status enums  
- **SQLi:** SQLAlchemy bound parameters only  
- **Rate limit:** SlowAPI default + stricter login  
- **Headers:** nosniff, DENY frame, referrer, no-store, HSTS (prod)  
- **Audit:** SHA-256 hash chain (`prev_hash` → `entry_hash`), `/audit/verify`  
- **Errors:** generic auth failures; no stack traces to clients  
- **Mass assignment:** explicit schemas only  
- **Inventory races:** reserve on allocate; decrement on ship; cancel releases reserve  

### Known non-goals (honest scope)

- Full CSRF for cookie SPAs (JWT bearer UI)  
- WebSocket live inventory  
- Production KMS / secret rotation UI  
- Multi-tenant org isolation beyond RBAC  

---

## Folder structure

```
supplynexus/
├── app/
│   ├── main.py              # FastAPI entry
│   ├── config.py
│   ├── database.py
│   ├── models/entities.py   # SQLAlchemy schema
│   ├── schemas/             # Pydantic I/O
│   ├── core/                # security, rbac, audit, deps
│   ├── services/            # orders, shipments, ai_engine
│   ├── api/v1/              # routers
│   └── ui/                  # Streamlit command center
├── scripts/seed.py
├── tests/smoke_test.py
├── docs/
├── requirements.txt
├── .env.example
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Docker (optional)

```bash
docker compose up --build
```

- API: http://localhost:8000  
- UI: http://localhost:8501  

---

## Testing checklist

```bash
python tests/smoke_test.py
```

Manual attack checklist:

- [ ] Wrong password → 401, no user enumeration  
- [ ] Buyer cannot allocate orders  
- [ ] Buyer cannot read another buyer’s order  
- [ ] Negative quantity rejected  
- [ ] Illegal status transition rejected  
- [ ] Over-allocate inventory → 409  
- [ ] Audit verify remains valid after happy path  
- [ ] Login spam triggers rate limit  

---

## Environment variables

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | JWT signing key (**change in prod**) |
| `DATABASE_URL` | default `sqlite:///./supplynexus.db` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | token TTL |
| `CORS_ORIGINS` | UI origins |
| `RATE_LIMIT_LOGIN` | e.g. `10/minute` |
| `API_BASE_URL` | Streamlit → API |
| AI key | **Configured in UI AI Settings (BYOK)** — not required in `.env` |

---

## License / hackathon

Built for a 6-hour enterprise hackathon MVP. Prioritize demo reliability and security defense over feature sprawl.
