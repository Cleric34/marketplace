"""SupplyNexus Command Center — enterprise multi-role ERP shell."""

from __future__ import annotations

import os
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from app.ui.api_client import APIError, SupplyNexusClient
from app.ui.theme import inject

st.set_page_config(
    page_title="SupplyNexus Command Center",
    page_icon="⬡",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject()

if "token" not in st.session_state:
    st.session_state.token = None
if "auth" not in st.session_state:
    st.session_state.auth = None
if "nav" not in st.session_state:
    st.session_state.nav = "Overview"


def client() -> SupplyNexusClient:
    return SupplyNexusClient(token=st.session_state.token)


def badge(text: str, kind: str = "") -> str:
    cls = f"sn-badge {kind}".strip()
    return f'<span class="{cls}">{text}</span>'


def login_screen():
    st.markdown('<div class="sn-title">SupplyNexus</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="sn-sub">AI Multi-Vendor Marketplace & Logistics Command Center</div>',
        unsafe_allow_html=True,
    )
    col1, col2 = st.columns([1, 1])
    with col1:
        st.markdown('<div class="sn-card">', unsafe_allow_html=True)
        st.subheader("Secure Sign-In")
        email = st.text_input("Work email", value="admin@supplynexus.com")
        password = st.text_input("Password", type="password", value="Demo@12345")
        # Show API connectivity before login attempts
        api = SupplyNexusClient()
        try:
            health = api.health()
            st.success(f"API connected · {health.get('app')} v{health.get('version')}")
        except APIError as e:
            st.error(
                "API is NOT running or not reachable at "
                f"`{api.base_url}`. Start it first:\n\n"
                "`uvicorn app.main:app --reload --port 8000`"
            )
            st.caption(str(e))

        if st.button("Sign in", use_container_width=True):
            try:
                data = api.login(email.strip(), password)
                st.session_state.token = data["access_token"]
                st.session_state.auth = data
                st.rerun()
            except APIError as e:
                msg = str(e)
                if "unreachable" in msg.lower() or e.status_code == 0:
                    st.error(
                        "Cannot reach API. Open a terminal in the project folder and run:\n\n"
                        "`uvicorn app.main:app --reload --port 8000`"
                    )
                elif e.status_code == 401:
                    st.error(
                        "Invalid email or password.\n\n"
                        "Use exactly: `admin@supplynexus.com` / `Demo@12345`\n\n"
                        "If still failing, reseed:\n"
                        "`python scripts/seed.py --force`"
                    )
                else:
                    st.error(msg)
                st.caption(f"API: {api.base_url} · status={e.status_code}")
        st.markdown("</div>", unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="sn-card">', unsafe_allow_html=True)
        st.subheader("Demo credentials")
        st.code(
            """admin@supplynexus.com / Demo@12345
buyer@acme.com / Demo@12345
vendor@northsteel.com / Demo@12345
warehouse@supplynexus.com / Demo@12345
logistics@fastmove.com / Demo@12345
finance@supplynexus.com / Demo@12345
superadmin@supplynexus.com / Demo@12345""",
            language="text",
        )
        st.caption("JWT · RBAC · hashed passwords · rate-limited login")
        st.markdown("</div>", unsafe_allow_html=True)


def role_nav(roles: list[str]) -> list[str]:
    items = ["Overview", "Notifications", "AI Copilot"]
    if any(r in roles for r in ["buyer", "admin", "super_admin"]):
        items += ["Buyer Portal", "Catalog"]
    if any(r in roles for r in ["vendor", "admin", "super_admin"]):
        items += ["Vendor Portal"]
    if any(r in roles for r in ["warehouse_manager", "admin", "super_admin"]):
        items += ["Warehouse"]
    if any(r in roles for r in ["logistics", "admin", "super_admin"]):
        items += ["Logistics"]
    if any(r in roles for r in ["finance", "admin", "super_admin"]):
        items += ["Finance"]
    if any(r in roles for r in ["admin", "super_admin"]):
        items += ["Admin", "Audit", "AI Settings"]
    if "Analytics" not in items:
        items.append("Analytics")
    # unique preserve order
    seen = set()
    out = []
    for i in items:
        if i not in seen:
            out.append(i)
            seen.add(i)
    return out


def page_overview(c: SupplyNexusClient, auth: dict):
    st.markdown('<div class="sn-title">Operations Overview</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="sn-sub">Signed in as <b>{auth["full_name"]}</b> · '
        f'{badge(", ".join(auth.get("roles", [])))} </div>',
        unsafe_allow_html=True,
    )
    try:
        data = c.analytics().get("data", {})
    except APIError as e:
        st.warning(str(e))
        data = {}

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Orders", data.get("orders", 0))
    k2.metric("GMV (₹)", f"{data.get('gmv', 0):,.0f}")
    k3.metric("Products", data.get("products", 0))
    k4.metric("Shipments", data.get("shipments", 0))

    status = data.get("orders_by_status") or {}
    if status:
        df = pd.DataFrame({"status": list(status.keys()), "count": list(status.values())})
        fig = px.bar(
            df,
            x="status",
            y="count",
            title="Order lifecycle distribution",
            color="status",
            template="plotly_dark",
        )
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, use_container_width=True)

    try:
        ai_status = c.ai_settings().get("data") or {}
        if not ai_status.get("api_key_set"):
            st.warning(
                "AI is not configured yet. Admins/evaluators: open **AI Settings**, "
                "paste your own API key (BYOK), choose provider/model, then Test Connection."
            )
        else:
            st.caption(
                f"LLM ready · {ai_status.get('provider')} / {ai_status.get('model')} · key {ai_status.get('api_key_masked')}"
            )
            insights = c.ai("insights").get("data", {})
            st.markdown("### AI Operations Brief")
            st.info(insights.get("insight", ""))
            st.caption(f"Model: {insights.get('model')} · LLM={insights.get('llm')}")
            for a in insights.get("recommended_actions", [])[:6]:
                st.write(f"• {a}")
    except APIError as e:
        st.warning(f"AI unavailable: {e}")


def page_catalog(c: SupplyNexusClient):
    st.subheader("Product Catalog")
    q = st.text_input("Search SKU / name")
    try:
        resp = c.products(q=q or None, page_size=50)
        rows = resp.get("data") or []
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_buyer(c: SupplyNexusClient):
    st.subheader("Buyer Portal — Place & Track Orders")
    try:
        products = (c.products(page_size=100).get("data") or [])
    except APIError as e:
        st.error(str(e))
        return
    if not products:
        st.warning("No products available")
        return

    labels = {f"{p['sku']} — {p['name']} (₹{p['unit_price']})": p for p in products}
    with st.form("order_form"):
        pick = st.multiselect("Line items", list(labels.keys()))
        qty = st.number_input("Quantity per selected SKU", min_value=1, value=5)
        city = st.text_input("Ship-to city", value="Chennai")
        region = st.selectbox("Region", ["South", "North", "West", "East"])
        priority = st.selectbox("Priority", ["normal", "rush", "critical"])
        notes = st.text_input("Notes", value="")
        submitted = st.form_submit_button("Place order")
    if submitted and pick:
        items = [{"product_id": labels[p]["id"], "quantity": int(qty)} for p in pick]
        try:
            res = c.create_order(
                {
                    "items": items,
                    "shipping_city": city,
                    "shipping_region": region,
                    "priority": priority,
                    "notes": notes,
                }
            )
            st.success(f"Order placed: {res['data']['order_number']} · ₹{res['data']['total_amount']}")
        except APIError as e:
            st.error(str(e))

    st.markdown("#### My / visible orders")
    try:
        orders = c.orders(page_size=50).get("data") or []
        st.dataframe(pd.DataFrame(orders), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_vendor(c: SupplyNexusClient, auth: dict):
    st.subheader("Vendor Portal — Catalog & Demand")
    with st.expander("Add product"):
        with st.form("prod"):
            sku = st.text_input("SKU", value="NEW-SKU-001")
            name = st.text_input("Name")
            category = st.text_input("Category", value="general")
            price = st.number_input("Unit price", min_value=1.0, value=100.0)
            if st.form_submit_button("Create"):
                try:
                    c.create_product(
                        {
                            "sku": sku,
                            "name": name or sku,
                            "category": category,
                            "unit_price": price,
                        }
                    )
                    st.success("Product created")
                except APIError as e:
                    st.error(str(e))
    try:
        rows = c.products(page_size=100).get("data") or []
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        scores = c.ai("vendor-scores").get("data", {})
        st.markdown("### Vendor performance (AI)")
        st.write(scores.get("insight"))
        vendors = (scores.get("metrics") or {}).get("vendors") or []
        if vendors:
            st.dataframe(pd.DataFrame(vendors), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_warehouse(c: SupplyNexusClient):
    st.subheader("Warehouse Control Tower")
    try:
        wh = c.warehouses().get("data") or []
        inv = c.inventory(page_size=200).get("data") or []
        st.dataframe(pd.DataFrame(wh), use_container_width=True, hide_index=True)
        st.markdown("#### Inventory positions")
        st.dataframe(pd.DataFrame(inv), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))
        return

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("##### Adjust inventory")
        with st.form("adj"):
            warehouse_id = st.number_input("Warehouse ID", min_value=1, value=1)
            product_id = st.number_input("Product ID", min_value=1, value=1)
            delta = st.number_input("Quantity delta", value=10)
            reason = st.text_input("Reason", value="cycle count")
            if st.form_submit_button("Post adjustment"):
                try:
                    c.adjust_inventory(
                        {
                            "warehouse_id": int(warehouse_id),
                            "product_id": int(product_id),
                            "quantity_delta": int(delta),
                            "reason": reason,
                        }
                    )
                    st.success("Adjusted")
                except APIError as e:
                    st.error(str(e))
    with col2:
        st.markdown("##### Allocate order (AI warehouse if blank)")
        with st.form("alloc"):
            order_id = st.number_input("Order ID", min_value=1, value=1)
            warehouse_id = st.text_input("Warehouse ID (optional)", value="")
            if st.form_submit_button("Allocate"):
                try:
                    wid = int(warehouse_id) if warehouse_id.strip() else None
                    res = c.allocate_order(int(order_id), wid)
                    st.success(
                        f"Allocated {res['data']['order_number']} → WH#{res['data']['warehouse_id']}"
                    )
                except APIError as e:
                    st.error(str(e))

    try:
        low = c.ai("low-stock").get("data", {})
        st.markdown("### Low-stock AI alerts")
        st.warning(low.get("insight", ""))
        at_risk = (low.get("metrics") or {}).get("at_risk") or []
        if at_risk:
            st.dataframe(pd.DataFrame(at_risk), use_container_width=True, hide_index=True)
        reb = c.ai("rebalance").get("data", {})
        st.markdown("### Rebalance recommendations")
        for a in reb.get("recommended_actions", []):
            st.write(f"• {a}")
    except APIError:
        pass


def page_logistics(c: SupplyNexusClient, auth: dict):
    st.subheader("Logistics Control")
    with st.form("ship"):
        order_id = st.number_input("Order ID", min_value=1, value=1)
        vehicle_name = st.text_input("Vehicle", value="Tata 407")
        vehicle_no = st.text_input("Vehicle no", value="TN-01-AB-1234")
        capacity = st.number_input("Capacity kg", min_value=100.0, value=2000.0)
        if st.form_submit_button("Create shipment"):
            try:
                # optional AI estimate first
                try:
                    opt = c.ai(f"shipment-optimize/{int(order_id)}").get("data", {})
                    st.info(opt.get("insight", ""))
                except APIError:
                    pass
                res = c.create_shipment(
                    {
                        "order_id": int(order_id),
                        "logistics_user_id": auth.get("user_id"),
                        "vehicle_name": vehicle_name,
                        "vehicle_no": vehicle_no,
                        "capacity_kg": float(capacity),
                    }
                )
                st.success(f"Created {res['data']['shipment_number']}")
            except APIError as e:
                st.error(str(e))

    try:
        ships = c.shipments(page_size=50).get("data") or []
        st.dataframe(pd.DataFrame(ships), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))
        return

    with st.form("ship_status"):
        sid = st.number_input("Shipment ID", min_value=1, value=1)
        status = st.selectbox("Status", ["assigned", "in_transit", "delivered", "delayed", "cancelled"])
        location = st.text_input("Location", value="Hub")
        note = st.text_input("Note", value="Status update")
        if st.form_submit_button("Update tracking"):
            try:
                c.shipment_status(int(sid), {"status": status, "location": location, "note": note})
                st.success("Tracking updated")
            except APIError as e:
                st.error(str(e))


def page_finance(c: SupplyNexusClient):
    st.subheader("Finance Dashboard")
    try:
        summary = c.finance_summary().get("data") or {}
        c1, c2, c3 = st.columns(3)
        c1.metric("GMV", f"₹{summary.get('gmv', 0):,.2f}")
        c2.metric("Completed", f"₹{summary.get('completed_volume', 0):,.2f}")
        c3.metric("Pending", f"₹{summary.get('pending_volume', 0):,.2f}")
        tx = c.transactions(page_size=50).get("data") or []
        st.dataframe(pd.DataFrame(tx), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_admin(c: SupplyNexusClient):
    st.subheader("Admin Console")
    try:
        data = c.analytics().get("data") or {}
        st.json(data)
        fraud = c.ai("fraud-signals").get("data", {})
        st.markdown("### Fraud / anomaly signals")
        st.write(fraud.get("insight"))
        for a in fraud.get("recommended_actions", [])[:8]:
            st.write(f"• {a}")
    except APIError as e:
        st.error(str(e))


def page_audit(c: SupplyNexusClient):
    st.subheader("Immutable Audit Trail")
    try:
        verify = c.audit_verify().get("data") or {}
        if verify.get("valid"):
            st.success(f"Hash chain VALID · {verify.get('count')} entries")
        else:
            st.error(f"Hash chain BROKEN at {verify.get('broken_at')}: {verify.get('reason')}")
        logs = c.audit_logs(page_size=100).get("data") or []
        st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_analytics(c: SupplyNexusClient):
    st.subheader("Analytics")
    try:
        data = c.analytics().get("data") or {}
        forecast = c.ai("demand-forecast").get("data", {})
        st.write(forecast.get("insight"))
        series = (forecast.get("metrics") or {}).get("series") or []
        if series:
            df = pd.DataFrame(series)
            fig = px.bar(
                df,
                x="sku",
                y=["on_hand", "forecast_qty"],
                barmode="group",
                title="On-hand vs forecast demand",
                template="plotly_dark",
            )
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)
        st.json(data)
    except APIError as e:
        st.error(str(e))


def page_notifications(c: SupplyNexusClient):
    st.subheader("Notifications")
    try:
        rows = c.notifications().get("data") or []
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    except APIError as e:
        st.error(str(e))


def page_copilot(c: SupplyNexusClient):
    st.subheader("AI Copilot — Real LLM Analytics")
    st.caption(
        "Powered by your configured OpenAI/Gemini key (BYOK). "
        "No rule-based fake AI. Configure under AI Settings if needed."
    )
    try:
        status = c.ai_settings().get("data") or {}
        if not status.get("api_key_set"):
            st.error("No API key configured. Go to **AI Settings** and paste a key first.")
            return
        st.success(
            f"Using {status.get('provider')} · {status.get('model')} · key {status.get('api_key_masked')}"
        )
    except APIError as e:
        st.error(str(e))
        return

    q = st.text_input(
        "Ask SupplyNexus",
        value="What are the top operational risks right now and what should we do first?",
    )
    col_a, col_b, col_c = st.columns(3)
    quick = None
    if col_a.button("Demand forecast"):
        quick = "demand-forecast"
    if col_b.button("Vendor scores"):
        quick = "vendor-scores"
    if col_c.button("Fraud signals"):
        quick = "fraud-signals"

    if quick:
        try:
            with st.spinner(f"Calling live LLM for {quick}..."):
                res = c.ai(quick).get("data") or {}
            st.markdown(f"**Insight** (`{res.get('model')}`, conf {res.get('confidence')}, llm={res.get('llm')})")
            st.info(res.get("insight", ""))
            st.markdown("**Recommended actions**")
            for a in res.get("recommended_actions", []):
                st.write(f"• {a}")
            with st.expander("Metrics payload"):
                st.json(res.get("metrics") or {})
        except APIError as e:
            st.error(str(e))

    if st.button("Run copilot analysis", type="primary"):
        try:
            with st.spinner("Calling live LLM..."):
                res = c.copilot(q).get("data") or {}
            st.markdown(f"**Insight** (`{res.get('model')}`, conf {res.get('confidence')}, llm={res.get('llm')})")
            st.info(res.get("insight", ""))
            st.markdown("**Recommended actions**")
            for a in res.get("recommended_actions", []):
                st.write(f"• {a}")
            with st.expander("Metrics payload"):
                st.json(res.get("metrics") or {})
        except APIError as e:
            st.error(str(e))


def page_ai_settings(c: SupplyNexusClient):
    st.subheader("AI Settings — Bring Your Own Key (BYOK)")
    st.markdown(
        """
Evaluators can configure AI **without editing source code or .env**:
1. Choose provider (**OpenAI** or **Gemini**)
2. Choose model version
3. Paste your own API key
4. Click **Save** then **Test Connection**
"""
    )
    try:
        current = c.ai_settings().get("data") or {}
    except APIError as e:
        st.error(str(e))
        return

    providers = current.get("supported_providers") or {
        "openai": {"label": "OpenAI", "models": ["gpt-4o-mini", "gpt-4o"], "default_model": "gpt-4o-mini"},
        "gemini": {
            "label": "Google Gemini",
            "models": ["gemini-1.5-flash", "gemini-1.5-pro"],
            "default_model": "gemini-1.5-flash",
        },
    }
    provider_keys = list(providers.keys())
    current_provider = current.get("provider") if current.get("provider") in provider_keys else provider_keys[0]
    p_idx = provider_keys.index(current_provider)

    with st.form("ai_settings_form"):
        provider = st.selectbox(
            "Provider",
            provider_keys,
            index=p_idx,
            format_func=lambda x: providers.get(x, {}).get("label", x),
        )
        models = providers.get(provider, {}).get("models") or ["gpt-4o-mini"]
        cur_model = current.get("model")
        m_idx = models.index(cur_model) if cur_model in models else 0
        model = st.selectbox("Model version", models, index=m_idx)
        st.caption(
            f"Current key: {'set · ' + str(current.get('api_key_masked')) if current.get('api_key_set') else 'NOT SET'}"
        )
        api_key = st.text_input(
            "API key (leave blank to keep existing)",
            type="password",
            placeholder="sk-... or AIza...",
        )
        c1, c2, c3 = st.columns(3)
        temperature = c1.slider("Temperature", 0.0, 1.5, float(current.get("temperature") or 0.2), 0.05)
        max_tokens = c2.number_input("Max tokens", min_value=128, max_value=4000, value=int(current.get("max_tokens") or 900))
        enabled = c3.checkbox("AI enabled", value=bool(current.get("enabled", True)))
        clear_key = st.checkbox("Clear stored API key", value=False)
        saved = st.form_submit_button("Save AI settings", type="primary")

    if saved:
        payload = {
            "provider": provider,
            "model": model,
            "temperature": temperature,
            "max_tokens": int(max_tokens),
            "enabled": enabled,
            "clear_api_key": clear_key,
        }
        if api_key.strip():
            payload["api_key"] = api_key.strip()
        try:
            res = c.update_ai_settings(payload)
            st.success("Saved. " + str(res.get("message") or ""))
            st.json(res.get("data") or {})
        except APIError as e:
            st.error(str(e))

    st.divider()
    if st.button("Test Connection (live LLM call)"):
        try:
            with st.spinner("Calling provider..."):
                res = c.test_ai_settings()
            st.success("Connection OK")
            st.json(res.get("data") or {})
        except APIError as e:
            st.error(str(e))

    st.info(
        "Default disclosed models: OpenAI `gpt-4o-mini` · Gemini `gemini-1.5-flash`. "
        "Keys are stored in runtime settings for this deployment (not committed to git)."
    )


def main():
    if not st.session_state.token:
        login_screen()
        return

    auth = st.session_state.auth or {}
    roles = auth.get("roles") or []
    c = client()

    with st.sidebar:
        st.markdown("### ⬡ SupplyNexus")
        st.caption("Enterprise Command Center")
        nav_items = role_nav(roles)
        nav = st.radio("Navigation", nav_items, index=0)
        st.divider()
        st.write(f"**{auth.get('full_name', '')}**")
        st.caption(auth.get("email", ""))
        st.caption(" · ".join(roles))
        if st.button("Sign out", use_container_width=True):
            st.session_state.token = None
            st.session_state.auth = None
            st.rerun()
        try:
            h = c.health()
            st.success(f"API {h.get('status')} · v{h.get('version')}")
        except APIError:
            st.error("API offline")

    pages = {
        "Overview": lambda: page_overview(c, auth),
        "Catalog": lambda: page_catalog(c),
        "Buyer Portal": lambda: page_buyer(c),
        "Vendor Portal": lambda: page_vendor(c, auth),
        "Warehouse": lambda: page_warehouse(c),
        "Logistics": lambda: page_logistics(c, auth),
        "Finance": lambda: page_finance(c),
        "Admin": lambda: page_admin(c),
        "Audit": lambda: page_audit(c),
        "Analytics": lambda: page_analytics(c),
        "Notifications": lambda: page_notifications(c),
        "AI Copilot": lambda: page_copilot(c),
        "AI Settings": lambda: page_ai_settings(c),
    }
    pages.get(nav, pages["Overview"])()


if __name__ == "__main__":
    main()