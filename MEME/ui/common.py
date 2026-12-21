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
WIDGET_PREFIXES = ("cp", "dyn", "vs", "cu", "fl", "ff", "sb", "lv", "l3")


@lru_cache(maxsize=1)
def _font_b64(name: str) -> str:
    p = ROOT / "assets" / "fonts" / name
    return base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def inject_css() -> None:
    """التصميم الداكن الفاخر: كحلي + زجاج شفاف + إضاءة تركوازية، مع احترام «تقليل الحركة»."""
    reg, bold = _font_b64("Tajawal-Regular.ttf"), _font_b64("Tajawal-Bold.ttf")
    st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap');
@font-face {{font-family:'TajawalLocal'; src:url(data:font/ttf;base64,{reg}) format('truetype'); font-weight:400;}}
@font-face {{font-family:'TajawalLocal'; src:url(data:font/ttf;base64,{bold}) format('truetype'); font-weight:700;}}
:root {{ --navy:#050b1f; --navy2:#0b1736; --tq:#2ee6d6; --blue:#3b82f6; --gold:#e8c26a; --ink:#e6f1ff; --muted:#8aa4c8;
        --glass:rgba(16,30,66,.45); --line:rgba(46,230,214,.16); }}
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

/* الخلفية: تدرجات ضوئية + ألياف ثابتة خفيفة (الحركة الحية تضاف بلوحة canvas منفصلة) */
[data-testid="stApp"], .stApp {{
  background: radial-gradient(1200px 700px at 85% -10%, rgba(59,130,246,.22), transparent 60%),
              radial-gradient(900px 600px at -10% 110%, rgba(46,230,214,.14), transparent 60%),
              linear-gradient(180deg,#050b1f 0%,#071233 100%) fixed !important;
}}
[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stMain"] {{ position:relative; z-index:1; }}
#meme-bg {{ position:fixed; inset:0; z-index:0; pointer-events:none; opacity:.85; }}

/* الشريط الجانبي الزجاجي */
[data-testid="stSidebar"] {{ background: linear-gradient(180deg, rgba(8,18,46,.92), rgba(5,11,31,.95)) !important;
  border-left:1px solid var(--line); backdrop-filter: blur(14px); }}
[data-testid="stSidebarNav"] a {{ border-radius:10px; transition: background .25s, box-shadow .25s, transform .25s; }}
[data-testid="stSidebarNav"] a:hover {{ background: rgba(46,230,214,.08); transform: translateX(-3px); }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: linear-gradient(90deg, rgba(46,230,214,.05), rgba(46,230,214,.18));
  box-shadow: inset -3px 0 0 var(--tq), 0 0 18px rgba(46,230,214,.12); }}
[data-testid="stSidebarNavSeparator"], [data-testid="stNavSectionHeader"] {{ color: var(--gold) !important; letter-spacing:.3px; }}

h1, h2, h3, h4 {{ font-family: 'Cairo','TajawalLocal',sans-serif !important; color:#f1f7ff; font-weight:700; }}
h2, h3 {{ text-shadow: 0 0 22px rgba(46,230,214,.18); }}
a {{ color: var(--tq); }}

/* البطاقات والمقاييس الزجاجية */
[data-testid="stMetric"] {{ background: var(--glass); border:1px solid var(--line); border-radius:16px; padding:12px 14px;
  backdrop-filter: blur(10px); box-shadow: 0 8px 30px rgba(0,0,0,.25), inset 0 1px 0 rgba(255,255,255,.05);
  transition: transform .3s, box-shadow .3s, border-color .3s; }}
[data-testid="stMetric"]:hover {{ transform: translateY(-2px); border-color: rgba(46,230,214,.45);
  box-shadow: 0 10px 34px rgba(0,0,0,.35), 0 0 22px rgba(46,230,214,.18); }}
[data-testid="stMetricValue"] {{ direction: ltr; text-align: right; font-size: 1.3rem; font-weight:700; color:#fff;
  text-shadow: 0 0 14px rgba(46,230,214,.35); font-variant-numeric: tabular-nums; }}
[data-testid="stMetricLabel"] {{ font-size: .82rem; color: var(--muted) !important; }}
[data-testid="stExpander"] {{ background: var(--glass); border:1px solid var(--line) !important; border-radius:14px; backdrop-filter: blur(8px); }}
[data-testid="stVerticalBlockBorderWrapper"] {{ border-color: var(--line) !important; border-radius:16px; }}
.stTabs [data-baseweb="tab-list"] {{ gap:4px; border-bottom:1px solid var(--line); }}
.stTabs [data-baseweb="tab"] {{ border-radius:10px 10px 0 0; transition: background .25s; }}
.stTabs [data-baseweb="tab"]:hover {{ background: rgba(46,230,214,.06); }}
.stTabs [aria-selected="true"] {{ color: var(--tq) !important; text-shadow: 0 0 12px rgba(46,230,214,.5); }}

/* الأزرار المضيئة */
.stButton > button, .stDownloadButton > button, [data-testid="stPopover"] button, [data-testid="stPageLink"] a {{
  border-radius:12px !important; border:1px solid rgba(46,230,214,.35) !important; background: rgba(46,230,214,.06) !important;
  color: var(--ink) !important; transition: all .25s ease !important; }}
.stButton > button:hover, .stDownloadButton > button:hover, [data-testid="stPageLink"] a:hover {{
  border-color: var(--tq) !important; background: rgba(46,230,214,.14) !important;
  box-shadow: 0 0 20px rgba(46,230,214,.35), inset 0 0 12px rgba(46,230,214,.12); transform: translateY(-1px); }}
.stButton > button[kind="primary"] {{ background: linear-gradient(135deg,#14b8a6,#2563eb) !important; border:0 !important; color:#fff !important;
  box-shadow: 0 6px 22px rgba(37,99,235,.35); }}
.stButton > button[kind="primary"]:hover {{ box-shadow: 0 0 28px rgba(46,230,214,.55); }}
[data-baseweb="select"] > div, [data-baseweb="input"] > div, .stNumberInput input, .stTextInput input {{
  background: rgba(11,23,54,.75) !important; border-color: rgba(46,230,214,.2) !important; border-radius:10px !important; }}
.stAlert {{ border-radius:14px; backdrop-filter: blur(8px); }}
[data-testid="stDataFrame"], [data-testid="stTable"] {{ border-radius:14px; overflow:hidden; border:1px solid var(--line); }}

/* الحركة: ظهور تدريجي للعناصر */
@keyframes memeFade {{ from {{ opacity:0; transform: translateY(10px); }} to {{ opacity:1; transform:none; }} }}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div {{ animation: memeFade .55s ease both; }}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(2) {{ animation-delay:.04s; }}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(3) {{ animation-delay:.08s; }}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(4) {{ animation-delay:.12s; }}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(n+5) {{ animation-delay:.16s; }}

/* عناصر MEME */
.fa-hero {{ position:relative; overflow:hidden; border-radius:22px; padding:26px 30px; margin-bottom:16px;
  background: linear-gradient(120deg, rgba(13,34,78,.85), rgba(8,20,52,.75) 55%, rgba(18,46,110,.7));
  border:1px solid rgba(46,230,214,.22); box-shadow: 0 20px 60px rgba(0,0,0,.45), 0 0 40px rgba(46,230,214,.08) inset; }}
.fa-hero::after {{ content:""; position:absolute; inset:-40% -10%; background: linear-gradient(100deg, transparent 40%, rgba(255,255,255,.07) 50%, transparent 60%);
  transform: translateX(-60%); animation: memeSheen 7s ease-in-out infinite; pointer-events:none; }}
@keyframes memeSheen {{ 0%,60% {{ transform: translateX(-60%); }} 100% {{ transform: translateX(60%); }} }}
.fa-hero::before {{ content:""; position:absolute; left:0; right:0; bottom:0; height:2px;
  background: linear-gradient(90deg, transparent, var(--tq), var(--blue), var(--gold), transparent); opacity:.8; }}
.fa-hero h1 {{ margin:0; font-size:2.05rem; line-height:1.25; font-weight:800;
  background: linear-gradient(90deg,#ffffff 0%, #b9fff8 45%, #93c5fd 100%); -webkit-background-clip:text; background-clip:text; color:transparent; }}
.fa-hero p {{ color: var(--muted); margin:.45rem 0 0 0; font-size:1.05rem; }}
.fa-hero .brand {{ float:left; margin-right:16px; opacity:.95; }}
.fa-card {{ background: var(--glass); border:1px solid var(--line); border-radius:16px; padding:15px 17px; margin-bottom:12px;
  backdrop-filter: blur(10px); box-shadow: 0 8px 28px rgba(0,0,0,.25); transition: transform .3s, box-shadow .3s, border-color .3s; }}
.fa-card:hover {{ transform: translateY(-2px); border-color: rgba(46,230,214,.4); box-shadow: 0 12px 36px rgba(0,0,0,.35), 0 0 20px rgba(46,230,214,.12); }}
.fa-card h4 {{ margin:0 0 6px 0; color: var(--tq); }}
.fa-badge {{ display:inline-block; color:#fff; border-radius:999px; padding:2px 10px; font-size:.78rem; margin:0 0 6px 4px;
  box-shadow: 0 0 12px rgba(0,0,0,.2); }}
.fa-status {{ display:inline-flex; align-items:center; gap:8px; padding:6px 14px; border-radius:999px; font-weight:700; border:1px solid; }}
.fa-dot {{ width:10px; height:10px; border-radius:50%; display:inline-block; }}
.fa-run {{ background: rgba(74,222,128,.1); color:#86efac; border-color: rgba(74,222,128,.4); }}
.fa-run .fa-dot {{ background:#4ade80; box-shadow:0 0 10px #4ade80; animation: blink 1s infinite; }}
.fa-pause {{ background: rgba(251,191,36,.1); color:#fcd34d; border-color: rgba(251,191,36,.4); }} .fa-pause .fa-dot {{ background:#fbbf24; }}
.fa-stop {{ background: rgba(148,163,184,.1); color:#cbd5e1; border-color: rgba(148,163,184,.35); }} .fa-stop .fa-dot {{ background:#94a3b8; }}
@keyframes blink {{ 50% {{ opacity:.25; }} }}
.fa-flow {{ display:flex; flex-direction:column; align-items:center; gap:4px; }}
.fa-flow div.s {{ background: var(--glass); border:1px solid rgba(46,230,214,.45); border-radius:12px; padding:7px 18px; min-width:260px;
  text-align:center; box-shadow: 0 0 14px rgba(46,230,214,.1); }}
.fa-flow div.a {{ color: var(--tq); font-size:1.2rem; line-height:1; }}
.fa-slide {{ font-size:1.25rem; line-height:2.0; }}
.fa-kpi {{ font-variant-numeric: tabular-nums; }}
@media (prefers-reduced-motion: reduce) {{
  *, *::before, *::after {{ animation: none !important; transition: none !important; }}
  #meme-bg {{ display:none; }}
}}
.st-key-memefx {{ position:absolute !important; width:1px; height:1px; overflow:hidden; opacity:0; pointer-events:none; }}
body.meme-still *, body.meme-still *::before, body.meme-still *::after {{ animation: none !important; }}
body.meme-still #meme-bg {{ display:none; }}
</style>
""", unsafe_allow_html=True)


def hero(title: str, subtitle: str = "", logo: bool = False) -> None:
    from ui import brand
    mark = f'<img class="brand" src="{brand.data_uri(brand.emblem_svg(64))}" width="64" height="64" alt="MEME">' if logo else ""
    st.markdown(f'<div class="fa-hero">{mark}<h1>{title}</h1><p>{subtitle}</p></div>', unsafe_allow_html=True)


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
    ss.setdefault("motion", True)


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
