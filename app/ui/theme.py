"""Enterprise ERP visual theme for Streamlit."""

ENTERPRISE_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
  font-family: 'IBM Plex Sans', system-ui, sans-serif;
}

.stApp {
  background: linear-gradient(180deg, #0b1220 0%, #111827 40%, #0f172a 100%);
  color: #e5e7eb;
}

section[data-testid="stSidebar"] {
  background: #0a0f1a;
  border-right: 1px solid #1f2937;
}

section[data-testid="stSidebar"] * {
  color: #e5e7eb !important;
}

h1, h2, h3 {
  letter-spacing: -0.02em;
  color: #f9fafb !important;
}

div[data-testid="stMetric"] {
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 12px;
  padding: 12px 14px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.25);
}

div[data-testid="stMetric"] label {
  color: #9ca3af !important;
}

.sn-card {
  background: #111827;
  border: 1px solid #1f2937;
  border-radius: 14px;
  padding: 16px 18px;
  margin-bottom: 12px;
}

.sn-badge {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: #1e3a5f;
  color: #93c5fd;
  border: 1px solid #1d4ed8;
}

.sn-badge.ok { background:#064e3b; color:#6ee7b7; border-color:#059669; }
.sn-badge.warn { background:#78350f; color:#fcd34d; border-color:#d97706; }
.sn-badge.danger { background:#7f1d1d; color:#fca5a5; border-color:#dc2626; }

.sn-title {
  font-size: 1.6rem;
  font-weight: 700;
  color: #f8fafc;
  margin-bottom: 0.25rem;
}

.sn-sub {
  color: #94a3b8;
  font-size: 0.95rem;
  margin-bottom: 1.2rem;
}

.sn-kpi-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
}

hr {
  border-color: #1f2937;
}

.stButton>button {
  border-radius: 10px;
  border: 1px solid #334155;
  background: #1d4ed8;
  color: white;
  font-weight: 600;
}

.stButton>button:hover {
  border-color: #60a5fa;
  background: #2563eb;
}

[data-testid="stDataFrame"] {
  border: 1px solid #1f2937;
  border-radius: 12px;
  overflow: hidden;
}
</style>
"""


def inject():
    import streamlit as st

    st.markdown(ENTERPRISE_CSS, unsafe_allow_html=True)