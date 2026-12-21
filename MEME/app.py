"""MEME – المحاكي الذكي لتصنيع وتحليل ألياف الحرير الصناعي من السليلوز.

التشغيل:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

BRAND = ROOT / "assets" / "brand"
st.set_page_config(page_title="MEME – مستقبل محاكاة علوم الألياف والبوليمرات", page_icon=str(BRAND / "meme_icon.svg"),
                   layout="wide", initial_sidebar_state="expanded")

from ui import common  # noqa: E402
from ui import (page_ai, page_analysis, page_compare, page_cupro, page_database, page_dynamic,  # noqa: E402
                page_encyclopedia, page_fibers, page_fluids, page_formation, page_home, page_lab, page_lab3d, page_live,
                page_present, page_quiz, page_reports, page_science, page_viscose, page_views, page_vlab)

common.inject_css()
common.init_state()
st.logo(str(BRAND / "meme_logo.svg"), icon_image=str(BRAND / "meme_icon.svg"), size="large")

PAGES = {
    "home": st.Page(page_home.render, title="الصفحة الرئيسية", icon="🏠", url_path="home", default=True),
    "encyclopedia": st.Page(page_encyclopedia.render, title="الموسوعة الكيميائية للسليلوز", icon="📚", url_path="encyclopedia"),
    "viscose": st.Page(page_viscose.render, title="محاكاة الفسكوز", icon="🧪", url_path="viscose"),
    "cupro": st.Page(page_cupro.render, title="محاكاة الكوبرو", icon="🔵", url_path="cupro"),
    "lab3d": st.Page(page_lab3d.render, title="المختبر ثلاثي الأبعاد", icon="🧪", url_path="lab3d"),
    "live": st.Page(page_live.render, title="التجربة الحية", icon="🚀", url_path="live"),
    "lab": st.Page(page_lab.render, title="لوحة التجارب التفاعلية", icon="🎛️", url_path="lab"),
    "dynamic": st.Page(page_dynamic.render, title="المحاكاة الديناميكية المباشرة", icon="⏱️", url_path="dynamic"),
    "fluids": st.Page(page_fluids.render, title="ميكانيكا الموائع", icon="🌊", url_path="fluids"),
    "formation": st.Page(page_formation.render, title="تكوين الألياف", icon="🧵", url_path="formation"),
    "views": st.Page(page_views.render, title="مستويات العرض و3D", icon="🔬", url_path="views"),
    "ai": st.Page(page_ai.render, title="محرك الذكاء MEME", icon="🤖", url_path="ai"),
    "fibers": st.Page(page_fibers.render, title="مقارنة المواد والألياف", icon="⚖️", url_path="fibers"),
    "compare": st.Page(page_compare.render, title="مقارنة التجارب", icon="📊", url_path="compare"),
    "analysis": st.Page(page_analysis.render, title="تحليل النتائج", icon="📈", url_path="analysis"),
    "database": st.Page(page_database.render, title="قاعدة التجارب", icon="💾", url_path="database"),
    "reports": st.Page(page_reports.render, title="التقارير والتصدير", icon="📄", url_path="reports"),
    "vlab": st.Page(page_vlab.render, title="المختبر الافتراضي", icon="🧫", url_path="vlab"),
    "quiz": st.Page(page_quiz.render, title="التعليم والتقييم", icon="🎓", url_path="quiz"),
    "present": st.Page(page_present.render, title="وضع العرض التقديمي", icon="🎤", url_path="present"),
    "science": st.Page(page_science.render, title="الدقة العلمية والنماذج", icon="✅", url_path="science"),
}
st.session_state["_pages"] = PAGES

nav = st.navigation({
    "البداية": [PAGES["home"], PAGES["encyclopedia"]],
    "عمليات التصنيع": [PAGES["viscose"], PAGES["cupro"]],
    "المحاكاة": [PAGES["lab3d"], PAGES["live"], PAGES["lab"], PAGES["dynamic"], PAGES["fluids"], PAGES["formation"], PAGES["views"]],
    "التحليل والذكاء": [PAGES["ai"], PAGES["analysis"], PAGES["compare"], PAGES["fibers"]],
    "البيانات والتقارير": [PAGES["database"], PAGES["reports"]],
    "التعليم والعرض": [PAGES["vlab"], PAGES["quiz"], PAGES["present"], PAGES["science"]],
})

with st.sidebar:
    st.caption("مستقبل محاكاة علوم الألياف والبوليمرات")
    p = st.session_state.params
    from core.validation import CHOICES  # noqa: E402
    st.caption(f"الطريقة الحالية: **{CHOICES['process'][p['process']]}**")
    common.input_mode_toggle(st.sidebar)
    st.toggle("✨ تأثيرات الحركة", key="motion", help="الخلفية الحية والانتقالات والأرقام المتحركة. تُعطَّل تلقائياً إذا فعّلت «تقليل الحركة» في نظام التشغيل.")
    st.caption("جميع النتائج حسابية من نماذج مبسطة موثقة في صفحة «الدقة العلمية».")

from visualization.fx import fx_html  # noqa: E402
with st.container(key="memefx"):   # مخفي عبر CSS؛ ينقل التأثيرات إلى الصفحة الأم
    common.html(fx_html(intro=True, motion=st.session_state.get("motion", True)), 1)

nav.run()
