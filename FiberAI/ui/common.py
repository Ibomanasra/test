"""أدوات مشتركة للواجهة: التنسيق العربي RTL، حالة الجلسة، عناصر التحكم في المتغيرات."""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from core.constants import INFO_KINDS
from core.simulation_engine import run_simulation
from core.validation import CHOICES, PARAM_SPECS, SPEC_BY_KEY, ValidationError, default_params

ROOT = Path(__file__).resolve().parent.parent
WIDGET_PREFIXES = ("cp", "dyn", "vs", "cu", "fl", "ff", "sb")


@lru_cache(maxsize=1)
def _font_b64(name: str) -> str:
    p = ROOT / "assets" / "fonts" / name
    return base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def inject_css() -> None:
    reg, bold = _font_b64("Tajawal-Regular.ttf"), _font_b64("Tajawal-Bold.ttf")
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700&display=swap');
@font-face {{font-family:'TajawalLocal'; src:url(data:font/ttf;base64,{reg}) format('truetype'); font-weight:400;}}
@font-face {{font-family:'TajawalLocal'; src:url(data:font/ttf;base64,{bold}) format('truetype'); font-weight:700;}}
html, body, [data-testid="stAppViewContainer"], [data-testid="stSidebar"], .stMarkdown, .stText, button, input, select, textarea,
[data-testid="stMetric"], [data-testid="stExpander"], .stTabs, .stAlert, [data-testid="stCaptionContainer"] {{
  font-family: 'Cairo','TajawalLocal','Tajawal','Segoe UI',sans-serif !important;
}}
[data-testid="stAppViewContainer"] .main, [data-testid="stMain"], [data-testid="stSidebar"], .stMarkdown, [data-testid="stMetric"],
[data-testid="stExpander"], .stAlert, [data-testid="stWidgetLabel"], .stTabs, [data-testid="stCaptionContainer"],
[data-testid="stRadio"], [data-testid="stCheckbox"], [data-testid="stToggle"] {{ direction: rtl; text-align: right; }}
[data-testid="stSlider"] > div:not([data-testid="stWidgetLabel"]) {{ direction: ltr; }}
[data-testid="stSlider"] [data-testid="stWidgetLabel"] {{ direction: rtl; }}
.katex, .stCodeBlock, code, .js-plotly-plot, iframe {{ direction: ltr; text-align: left; }}
.katex-display {{ text-align: center; }}
[data-testid="stMetricValue"] {{ direction: ltr; text-align: right; font-size: 1.2rem; }}
[data-testid="stMetricLabel"] {{ font-size: .85rem; }}
h1, h2, h3, h4 {{ font-family: 'Cairo','TajawalLocal',sans-serif !important; color:#0f3d3a; }}
.fa-hero {{ background: linear-gradient(120deg,#0f766e 0%,#115e59 45%,#1e3a8a 100%); color:#fff; border-radius:18px;
           padding:22px 28px; margin-bottom:14px; box-shadow:0 6px 24px rgba(15,118,110,.25); }}
.fa-hero h1 {{ color:#fff; margin:0; font-size:2.0rem; }}
.fa-hero p {{ color:#d1fae5; margin:.35rem 0 0 0; font-size:1.05rem; }}
.fa-card {{ background:#fff; border:1px solid #e2e8f0; border-radius:14px; padding:14px 16px; margin-bottom:10px;
           box-shadow:0 1px 3px rgba(15,23,42,.05); }}
.fa-card h4 {{ margin:0 0 6px 0; color:#0f766e; }}
.fa-badge {{ display:inline-block; color:#fff; border-radius:999px; padding:2px 10px; font-size:.78rem; margin:0 0 6px 4px; }}
.fa-status {{ display:inline-flex; align-items:center; gap:8px; padding:6px 14px; border-radius:999px; font-weight:700; }}
.fa-dot {{ width:12px; height:12px; border-radius:50%; display:inline-block; }}
.fa-run {{ background:#dcfce7; color:#166534; }} .fa-run .fa-dot {{ background:#16a34a; animation: blink 1s infinite; }}
.fa-pause {{ background:#fef3c7; color:#92400e; }} .fa-pause .fa-dot {{ background:#d97706; }}
.fa-stop {{ background:#e2e8f0; color:#334155; }} .fa-stop .fa-dot {{ background:#64748b; }}
@keyframes blink {{ 50% {{ opacity:.25; }} }}
.fa-flow {{ display:flex; flex-direction:column; align-items:center; gap:4px; }}
.fa-flow div.s {{ background:#f0fdfa; border:2px solid #0f766e; border-radius:10px; padding:6px 18px; min-width:260px; text-align:center; }}
.fa-flow div.a {{ color:#0f766e; font-size:1.2rem; line-height:1; }}
.fa-slide {{ font-size:1.25rem; line-height:2.0; }}
</style>
""", unsafe_allow_html=True)


def hero(title: str, subtitle: str = "") -> None:
    st.markdown(f'<div class="fa-hero"><h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


def badge(kind: str) -> str:
    label, color = INFO_KINDS[kind]
    return f'<span class="fa-badge" style="background:{color}">{label}</span>'


def show_badges(*kinds: str) -> None:
    st.markdown("".join(badge(k) for k in kinds), unsafe_allow_html=True)


def card(title: str, body: str) -> None:
    st.markdown(f'<div class="fa-card"><h4>{title}</h4><div>{body}</div></div>', unsafe_allow_html=True)


def html(content: str, height: int) -> None:
    """يعرض محتوى HTML/JS مولّداً داخلياً (رسوم متحركة) داخل إطار."""
    if hasattr(st, "iframe"):
        st.iframe(content, height=height)
    else:  # إصدارات Streamlit الأقدم
        components.html(content, height=height, scrolling=False)


def flow_steps(steps: list[str]) -> None:
    parts = []
    for i, s in enumerate(steps):
        parts.append(f'<div class="s">{s}</div>')
        if i < len(steps) - 1:
            parts.append('<div class="a">↓</div>')
    st.markdown(f'<div class="fa-flow">{"".join(parts)}</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- الحالة

def init_state() -> None:
    ss = st.session_state
    if "params" not in ss:
        ss.params = default_params("viscose")
    ss.setdefault("input_mode", "منزلق")
    ss.setdefault("last_result", None)
    ss.setdefault("last_name", "تجربة جديدة")


def clear_widgets() -> None:
    for k in list(st.session_state.keys()):
        if isinstance(k, str) and "__" in k and k.split("__")[0] in WIDGET_PREFIXES:
            del st.session_state[k]


def set_params(p: dict) -> None:
    base = default_params(p.get("process", "viscose"))
    base.update({k: v for k, v in p.items() if k in base})
    st.session_state.params = base
    clear_widgets()


def _sync(wkey: str, key: str) -> None:
    st.session_state.params[key] = st.session_state[wkey]


def _switch(proc: str) -> None:
    ss = st.session_state
    saved = ss.setdefault("params_by_process", {})
    saved[ss.params["process"]] = dict(ss.params)
    set_params(saved.get(proc, default_params(proc)))


def _change_process(wkey: str) -> None:
    _switch(st.session_state[wkey])


def ensure_process(proc: str) -> None:
    """يضمن أن الطريقة الحالية هي proc (مع حفظ إعدادات الطريقة الأخرى واسترجاعها لاحقاً)."""
    if st.session_state.params["process"] != proc:
        _switch(proc)
        st.toast("تم التبديل إلى طريقة " + CHOICES["process"][proc] + " (حُفظت إعدادات الطريقة الأخرى).")


def choice_widget(key: str, prefix: str, container=None, label: str | None = None) -> None:
    c = container or st
    params = st.session_state.params
    wkey = f"{prefix}__{key}"
    opts = list(CHOICES[key].keys())
    if wkey not in st.session_state:
        st.session_state[wkey] = params[key]
    labels = {"process": "طريقة التصنيع", "raw_material": "المادة الخام", "rheology_model": "النموذج الريولوجي",
              "pressure_mode": "نمط التحكم في الغزل"}
    cb = (_change_process, (wkey,)) if key == "process" else (_sync, (wkey, key))
    c.selectbox(label or labels[key], opts, format_func=lambda v: CHOICES[key][v], key=wkey,
                on_change=cb[0], args=cb[1])


def param_widget(key: str, prefix: str, container=None) -> None:
    c = container or st
    params = st.session_state.params
    s = SPEC_BY_KEY[key]
    proc = params["process"]
    if proc not in s.processes:
        return
    wkey = f"{prefix}__{key}"
    is_int = key == "n_holes"
    if wkey not in st.session_state:
        v = params[key]
        st.session_state[wkey] = int(v) if is_int else float(v)
    lo, hi = s.typ_range(proc)
    help_txt = (s.help + " " if s.help else "") + f"النطاق النموذجي: {lo:g} – {hi:g} {s.unit}"
    label = f"{s.label} [{s.unit}]"
    kw = dict(key=wkey, help=help_txt, on_change=_sync, args=(wkey, key))
    mn, mx, st_ = (int(s.hard_min), int(s.hard_max), 1) if is_int else (float(s.hard_min), float(s.hard_max), float(s.step))
    fmt = "%d" if is_int else ("%.4f" if s.step < 0.001 else "%.3f" if s.step < 0.01 else "%.2f" if s.step < 0.1 else "%.1f")
    if st.session_state.get("input_mode") == "حقل رقمي":
        c.number_input(label, min_value=mn, max_value=mx, step=st_, format=fmt, **kw)
    else:
        c.slider(label, min_value=mn, max_value=mx, step=st_, format=fmt, **kw)


def group_widgets(group: str, prefix: str, container=None) -> None:
    mode = st.session_state.params.get("pressure_mode")
    for s in PARAM_SPECS:
        if s.group != group:
            continue
        # في نمط التحكم بالتدفق يكون الضغط نتيجة محسوبة، والعكس في نمط التحكم بالضغط
        if (s.key == "supply_pressure" and mode == "flow") or (s.key == "flow_rate" and mode == "pressure"):
            continue
        param_widget(s.key, prefix, container)


@st.cache_data(show_spinner=False, max_entries=256)
def _cached_sim(items: tuple) -> dict:
    return run_simulation(dict(items))


def simulate(params: dict | None = None) -> tuple[dict | None, list[str]]:
    """يشغل المحاكاة ويعيد (النتيجة، رسائل الخطأ)."""
    p = params if params is not None else st.session_state.params
    try:
        res = _cached_sim(tuple(sorted(p.items())))
        return res, []
    except ValidationError as e:
        return None, e.errors
    except ValueError as e:
        return None, [str(e)]


def show_errors(errors: list[str]) -> None:
    for e in errors:
        st.error("⛔ " + e)


def show_warnings(res: dict) -> None:
    if res and res.get("warnings"):
        with st.expander(f"⚠️ تحذيرات صلاحية النموذج ({len(res['warnings'])})", expanded=False):
            for w in res["warnings"]:
                st.warning(w)
    if res and res["params"]["rheology_model"] == "newtonian":
        st.info("ℹ️ النموذج النيوتوني يفترض لزوجة ثابتة ويتجاهل ترقق القص، لذا يبالغ في تقدير الضغط لمحاليل الغزل.")


def input_mode_toggle(container=None) -> None:
    c = container or st.sidebar
    c.radio("نمط الإدخال", ["منزلق", "حقل رقمي"], key="input_mode", horizontal=True,
            on_change=clear_widgets)


def nav_to(page_key: str, label: str, icon: str = "") -> None:
    pages = st.session_state.get("_pages", {})
    if page_key in pages:
        st.page_link(pages[page_key], label=label, icon=icon or None)
