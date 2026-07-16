# SupplyNexus Architecture Decisions

## ADR-001: FastAPI core + Streamlit shell

**Decision:** Business logic and security live in FastAPI; Streamlit is a thin ERP UI.

**Why:** Attack surface is centralized; OpenAPI impresses judges; Streamlit delivers multi-dashboard UX faster than React in 6 hours.

## ADR-002: SQLite for MVP

**Decision:** SQLite with WAL + foreign keys via SQLAlchemy.

**Why:** Zero ops, portable demo, transactional inventory. Swap `DATABASE_URL` to Postgres without schema rewrite.

## ADR-003: Hash-chained audit logs

**Decision:** Each audit row stores `prev_hash` + SHA-256 `entry_hash`.

**Why:** “Immutable audit” claim without blockchain complexity; `/audit/verify` is a live demo win.

## ADR-004: Permission matrix RBAC

**Decision:** Roles map to permission codes; routes declare required permissions; JWT carries roles for UX only — enforcement reloads from DB.

**Why:** Prevents privilege escalation via forged claims; hierarchical admin/super_admin covered.

## ADR-005: Lightweight AI

**Decision:** Deterministic heuristics + numpy stats; actionable `recommended_actions[]`.

**Why:** Reliable offline demo; still looks “AI-powered”; Gemini optional later.

## ADR-006: Inventory reservation model

**Decision:** Allocate reserves stock; ship converts reserve → on-hand decrement; cancel releases reserve.

**Why:** Prevents oversell under concurrent orders better than naive decrement-on-order.

## Threat model (summary)

| Threat | Control |
|---|---|
| Credential stuffing | bcrypt + login rate limit |
| JWT privilege escalation | permissions from DB |
| IDOR | ownership checks |
| SQLi | ORM |
| XSS | no raw user HTML in API; UI constrained widgets |
| Inventory race | transactions + reserved qty |
| Audit tamper | hash chain verify |
| Mass assignment | Pydantic models |
