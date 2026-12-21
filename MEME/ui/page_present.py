"""وضع العرض التقديمي (~15 دقيقة، 11 شريحة)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from ai.model_training import TARGET_LABELS, load_bundle
from ai.explainability import impurity_importance
from core.simulation_engine import summarize, sweep
from core.validation import default_params
from processes.material_properties import load_fibers
from ui import common
from visualization import charts
from visualization.animations import molecular_reaction_html, process_flow_html, spinning_line_html
from visualization.fiber_view import cross_section, fiber_3d
from visualization.molecular_view import cellulose_3d, haworth_svg

SLIDES = ["مقدمة عن الحرير الصناعي", "السليلوز والتركيب الكيميائي", "طريقة الفسكوز", "طريقة الكوبرو", "المحاكاة التفاعلية",
          "تغيير الضغط ودرجة الحرارة", "تأثير التركيز واللزوجة", "مشاهدة تكوين الألياف", "تحليل الذكاء الاصطناعي",
          "مقارنة النتائج", "الخلاصة"]
MINUTES = [1, 1.5, 2, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1, 1]


def _sweep_df(p, key, xs, label):
    return pd.DataFrame([r for r in sweep(p, key, xs) if r["_ok"]]).rename(columns={"_x": label})


def render():
    ss = st.session_state
    ss.setdefault("slide", 0)
    i = ss.slide
    st.markdown(f"<h2 style='text-align:center'>🎤 {i + 1}/{len(SLIDES)} – {SLIDES[i]}</h2>", unsafe_allow_html=True)
    st.progress((i + 1) / len(SLIDES), text=f"الوقت المقترح لهذه الشريحة ≈ {MINUTES[i]} دقيقة · المجموع ≈ {sum(MINUTES):.0f} دقيقة")
    ss.slide_sel = i
    c = st.columns([1, 1, 3, 1, 1])
    if c[0].button("⏮ البداية", width="stretch"):
        ss.slide = 0
        st.rerun()
    if c[1].button("→ السابق", width="stretch", disabled=i == 0):
        ss.slide = i - 1
        st.rerun()
    c[2].selectbox("الانتقال إلى", range(len(SLIDES)), format_func=lambda k: f"{k + 1}. {SLIDES[k]}",
                   key="slide_sel", label_visibility="collapsed", on_change=lambda: ss.update(slide=ss.slide_sel))
    if c[3].button("التالي ←", width="stretch", disabled=i == len(SLIDES) - 1, type="primary"):
        ss.slide = i + 1
        st.rerun()
    if c[4].button("النهاية ⏭", width="stretch"):
        ss.slide = len(SLIDES) - 1
        st.rerun()
    st.markdown("---")
    pv, pc = default_params("viscose"), default_params("cupro")
    rv, _ = common.simulate(pv)
    rc, _ = common.simulate(pc)
    big = lambda t: st.markdown(f'<div class="fa-slide">{t}</div>', unsafe_allow_html=True)  # noqa: E731

    if i == 0:
        big("• الحرير الصناعي (Rayon) = <b>سليلوز متجدد</b> يحاكي لمعان الحرير.<br>• المصدر: لب الخشب أو زغب القطن.<br>"
            "• طريقتان تاريخيتان: <b>الكوبرو</b> (1890s) و<b>الفسكوز</b> (Cross, Bevan & Beadle 1892).<br>"
            "• هدف المشروع: محاكي علمي يربط الكيمياء بالفيزياء بخواص الليف.")
        common.html(process_flow_html(["المادة الخام", "المعالجة الكيميائية", "المحلول", "الغزل", "الترسيب", "الألياف"], height=120), 130)
    elif i == 1:
        st.markdown(haworth_svg(), unsafe_allow_html=True)
        big("(C₆H₁₀O₅)ₙ · روابط β-1,4 · ثلاث مجموعات OH لكل وحدة · روابط هيدروجينية ← غير ذائب في الماء")
        st.plotly_chart(cellulose_3d(6, 2, 2, 0.4), width="stretch")
    elif i == 2:
        common.html(process_flow_html(["القلونة NaOH", "التعتيق ↓DP", "الزانثاتة CS₂", "الإذابة", "النضج", "الغزل الرطب", "حمام حمضي", "سحب وغسل"], "#b45309", 130), 140)
        st.latex(r"\mathrm{Cell{-}O^-Na^+ + CS_2 \rightarrow Cell{-}O{-}CS_2^-Na^+}\qquad \mathrm{2\,Cell{-}OCS_2Na + H_2SO_4 \rightarrow 2\,Cell{-}OH + 2\,CS_2 + Na_2SO_4}")
        common.html(molecular_reaction_html("viscose"), 290)
    elif i == 3:
        common.html(process_flow_html(["السليلوز", "محلول النحاس والأمونيا", "الإذابة", "فوهة الغزل", "الشد في الماء", "حمام حمضي", "ألياف الكوبرو"], "#1d4ed8", 130), 140)
        st.latex(r"\mathrm{Cu(OH)_2 + 4\,NH_3 \rightarrow [Cu(NH_3)_4](OH)_2}")
        big("لا CS₂ ولا زانثات · تخثر بطيء ← شد كبير جداً ← شعيرات دقيقة جداً")
    elif i == 4 and rv:
        common.html(spinning_line_html(rv), 560)
        big(f"الفسكوز الافتراضي: {rv['fiber']['dtex']:.2f} dtex · {rv['fiber']['tenacity']:.2f} cN/dtex · استقرار {rv['stability']['score']:.0f}/100")
    elif i == 5:
        a, b = st.columns(2)
        p = dict(pv, pressure_mode="pressure")
        df = _sweep_df(p, "supply_pressure", np.linspace(0.5, 6, 20), "ضغط التغذية (bar g)")
        a.plotly_chart(charts.lines(df, "ضغط التغذية (bar g)", ["معدل التدفق لكل ثقب (mL/min)", "الكثافة الطولية (dtex)"], "الضغط ← التدفق ← سماكة الليف"), width="stretch")
        df = _sweep_df(pv, "dope_temp", np.linspace(12, 40, 20), "حرارة المحلول (°C)")
        b.plotly_chart(charts.lines(df, "حرارة المحلول (°C)", ["اللزوجة η0 (Pa·s)", "فرق الضغط عبر الفوهة (bar)"], "الحرارة ← اللزوجة (أرهينيوس)"), width="stretch")
    elif i == 6:
        a, b = st.columns(2)
        df = _sweep_df(pv, "cellulose_conc", np.linspace(6, 11, 20), "التركيز (%)")
        a.plotly_chart(charts.lines(df, "التركيز (%)", ["اللزوجة η0 (Pa·s)"], "التركيز ← اللزوجة (η0 ∝ c⁴)", logy=True), width="stretch")
        b.plotly_chart(charts.lines(df, "التركيز (%)", ["فرق الضغط عبر الفوهة (bar)", "مؤشر الاستقرار"], "اللزوجة ← الضغط والاستقرار"), width="stretch")
    elif i == 7 and rv:
        pr = rv["profiles"]["formation"]
        df = pd.DataFrame({"المسافة (m)": pr["x"], "القطر (µm)": pr["diameter"] * 1e6, "درجة التخثر": pr["coagulation"]})
        a, b = st.columns(2)
        a.plotly_chart(charts.lines(df, "المسافة (m)", ["القطر (µm)"], "ترقق الخيط وانكماشه", logy=True), width="stretch")
        b.plotly_chart(cross_section("viscose", rv["fiber"]["diameter_um"], rv["fiber"]["skin_fraction"], computed=True), width="stretch")
        st.plotly_chart(fiber_3d(rv["fiber"]["orientation"], rv["fiber"]["diameter_um"], rv["fiber"]["crystallinity"]), width="stretch")
    elif i == 8:
        bnd = load_bundle()
        if bnd:
            m = bnd["metrics"]["regression"]
            big(" · ".join(f"{TARGET_LABELS[t]}: R² = {m[t]['rf']['r2']:.2f}" for t in ("tenacity", "elongation", "diameter_um")))
            imp = impurity_importance(bnd)
            st.plotly_chart(charts.bar_h(imp["المتغير"], imp["الأهمية"], "أهمية المتغيرات (Random Forest)", height=400), width="stretch")
            st.warning("بيانات اصطناعية لأغراض تعليمية – النموذج يتعلم سلوك المحاكي وليس قياسات مخبرية.")
        else:
            st.info("درّب النموذج من صفحة الذكاء الاصطناعي أولاً.")
    elif i == 9 and rv and rc:
        sv, sc = summarize(rv), summarize(rc)
        keys = ["اللزوجة η0 (Pa·s)", "نسبة سحب الخيط السائل", "الكثافة الطولية (dtex)", "المتانة (cN/dtex)", "الاستطالة عند القطع (%)", "استعادة الرطوبة (%)"]
        st.dataframe(pd.DataFrame({"النتيجة": keys, "الفسكوز": [sv[k] for k in keys], "الكوبرو": [sc[k] for k in keys]}).round(3), hide_index=True, width="stretch")
        st.plotly_chart(charts.range_chart(load_fibers(), "tenacity", "المتانة: النطاقات المنشورة"), width="stretch")
    elif i == 10:
        big("✅ المحاكي يربط: DP و γ ← اللزوجة ← الضغط والتدفق ← سماكة الخيط وتوجهه ← المتانة والاستقرار.<br>"
            "✅ الحرارة تخفض اللزوجة، والتركيز يرفعها بقوة، والضغط يغير التدفق فقط.<br>"
            "✅ السحب يرفع التوجه والمتانة ويخفض الاستطالة.<br>"
            "⚠️ الحدود: نماذج مبسطة وثوابت معايرة تعليمياً وبيانات ذكاء اصطناعي اصطناعية.<br>"
            "🔭 التطوير: معايرة بقياسات ريولوجية ومخبرية حقيقية، وإضافة طريقة الليوسل (NMMO).")
