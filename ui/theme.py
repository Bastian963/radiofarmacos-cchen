"""Único punto de inyección CSS de la aplicación."""

import streamlit as st

from ui.tokens import BLUE, NAVY, RED


_CSS = f"""
<style>
header[data-testid="stHeader"] {{
  background:{NAVY}!important; height:4rem!important; position:relative;
}}
header[data-testid="stHeader"]::after {{
  content:""; position:absolute; left:0; right:0; bottom:0; height:3px;
  background:linear-gradient(90deg,{BLUE} 0 33%,#FFF 33% 66%,{RED} 66% 100%);
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] :is(a,button) {{
  color:#FFF!important; font-size:1.08rem!important; font-weight:800!important;
  letter-spacing:.01em;
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] {{
  color:#FFF!important; font-size:1.2rem!important; font-weight:800!important;
  letter-spacing:.01em; text-shadow:0 1px 2px rgba(0,0,0,.22);
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] > span {{
  color:#FFF!important; font-size:inherit!important; font-weight:inherit!important;
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] svg {{
  color:#FFF!important; fill:#FFF!important;
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] :is(a,button) :is(p,span) {{
  color:inherit!important; font-size:inherit!important; font-weight:inherit!important;
}}
header[data-testid="stHeader"] [data-testid="stTopNavSection"] a[aria-current="page"] {{
  border-bottom:2px solid #FFF;
}}
header[data-testid="stHeader"] [data-testid="stToolbar"] svg {{ fill:rgba(255,255,255,.9); }}
[data-testid="stTopNavPopover"] {{ background:{NAVY}!important; }}
[data-testid="stTopNavPopover"] :is(a,button),
[data-testid="stTopNavPopover"] :is(a,button) :is(p,span) {{
  color:#FFF!important; font-size:1.05rem!important; font-weight:800!important;
}}
h1 {{ color:{NAVY}!important; }}
[data-testid="stMetric"] {{
  display:flex; flex-direction:column; gap:.3rem; border-top:4px solid var(--kpi-accent,{BLUE});
  transition:box-shadow .18s ease,transform .18s ease;
}}
[data-testid="stMetricValue"] {{
  order:1; font-size:2.15rem!important; font-weight:800!important;
  color:{NAVY}!important; letter-spacing:-1px;
}}
[data-testid="stMetricLabel"] {{
  order:2; font-size:.68rem!important; font-weight:700!important;
  text-transform:uppercase; letter-spacing:.8px; color:#667085!important;
}}
[data-testid="stMetricDelta"] {{ order:3; }}
[data-testid="stMetric"]:hover {{ box-shadow:0 8px 22px rgba(10,61,103,.12); transform:translateY(-2px); }}
[data-testid="stBaseButton-primary"]:hover {{ filter:brightness(.93); }}
.rf-section {{ border-left:3px solid {BLUE}; padding-left:.65rem; margin:1.2rem 0 .65rem; }}
.rf-section strong {{ color:{NAVY}; font-size:1.02rem; }}
.rf-recibo {{ background:#FFF; border:1px solid #DDE5EE; border-top:5px solid {BLUE};
  border-radius:10px; padding:1rem 1.1rem; box-shadow:0 8px 24px rgba(10,61,103,.08); }}
.rf-recibo-row {{ display:flex; justify-content:space-between; gap:1rem; padding:.3rem 0;
  border-bottom:1px solid #EEF3F8; }}
.rf-recibo-row:last-child {{ border-bottom:0; }}
.rf-ref-mono {{ font-family:ui-monospace,monospace; font-size:1.45rem; font-weight:800;
  letter-spacing:.08em; color:{NAVY}; }}
.st-key-rf_movil {{ margin-inline:auto; }}
.st-key-rf_movil [data-testid="stTextInput"] input,
.st-key-rf_movil [data-testid="stNumberInput"] input,
.st-key-rf_movil [data-baseweb="select"] > div {{ min-height:54px; font-size:1.05rem; }}
.st-key-rf_movil [data-testid="stBaseButton-primary"] {{ min-height:58px; font-size:1.1rem; }}
* {{ scrollbar-color:#AAB7C7 transparent; scrollbar-width:thin; }}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)
