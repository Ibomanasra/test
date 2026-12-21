"""نموذج تكوين الألياف."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ui import common
from visualization import charts
from visualization.animations import spinning_line_html
from visualization.fiber_view import cross_section, fiber_3d


def render():
    common.hero("🧵 تكوين الألياف", "من الخيط السائل عند الفوهة إلى الليف الجاف: الترقق، انتقال المذيب، إعادة التكوين، السحب")
    left, right = st.columns([2, 3], gap="large")
    with left:
        for k in ("flow_rate", "hole_diameter", "takeup_speed", "draw_ratio", "bath_temp", "bath_acid", "bath_salt",
                  "bath_zinc", "bath_length", "cellulose_conc", "dope_temp"):
            common.param_widget(k, "ff")
    res, errs = common.simulate()
    if errs:
        with right:
            common.show_errors(errs)
        return
    fb, p = res["fiber"], res["params"]
    with right:
        common.show_badges("simulated", "illustrative")
        common.html(spinning_line_html(res), 560)
        m = st.columns(4)
        m[0].metric("قطر الليف الجاف", f"{fb['diameter_um']:.2f} µm")
        m[1].metric("سرعة السحب", f"{p['takeup_speed']:.0f} m/min")
        m[2].metric("معدل التدفق", f"{res['flow']['Q_hole']*6e7:.4f} mL/min")
        m[3].metric("حرارة المحلول", f"{p['dope_temp']:.1f} °C")
        m = st.columns(4)
        m[0].metric("اللزوجة η0", f"{res['solution']['eta0']:.3g} Pa·s")
        m[1].metric("زمن الحمام", f"{fb['t_bath']:.2f} s")
        m[2].metric("معامل الانتشار الفعال", f"{fb['D_eff']:.2e} m²/s")
        m[3].metric("المتانة المقدرة", f"{fb['tenacity']:.2f} cN/dtex")

    st.markdown("### المعادلات")
    st.latex(r"v_0=\frac{Q}{\pi R^2},\quad SS=\frac{v_{takeup}}{v_0},\quad m'=\frac{Q\,c}{v_f}\ \Rightarrow\ d=\sqrt{\frac{4m'}{\pi\rho_f}}")
    st.latex(r"d(x)=d_0\,SS^{-x/(2L_d)}\quad(\text{Matovich–Pearson}),\qquad \delta=\sqrt{D_{eff}\,t}\quad(\text{Paul 1968}),\qquad X_r=1-e^{-k t}")
    pr = res["profiles"]["formation"]
    df = pd.DataFrame({"المسافة (m)": pr["x"], "الزمن (s)": pr["t"], "القطر (µm)": pr["diameter"] * 1e6,
                       "السرعة (m/min)": pr["v"] * 60, "درجة التخثر": pr["coagulation"], "إعادة التكوين": pr["regeneration"],
                       "المرحلة": pr["stage"]})
    c1, c2 = st.columns(2)
    c1.plotly_chart(charts.lines(df, "المسافة (m)", ["القطر (µm)"], "تغير قطر الخيط على طول الخط", logy=True), width="stretch")
    c2.plotly_chart(charts.lines(df, "المسافة (m)", ["درجة التخثر", "إعادة التكوين"], "انتقال المذيب وإعادة التكوين"), width="stretch")
    st.plotly_chart(charts.lines(df, "المسافة (m)", ["السرعة (m/min)"], "سرعة الخيط (الترقق ثم السحب اللدن)"), width="stretch")
    if fb["coag_exit"] < 0.85:
        st.warning(f"التخثر عند مخرج الحمام {fb['coag_exit']*100:.0f}% فقط – زمن الإقامة غير كافٍ.")
    st.info("القيم بعد الحمام (الغسل والتجفيف) مواضع تمثيلية على المحور؛ الانكماش عند التجفيف محسوب من نسبة احتباس الماء المقدرة. "
            "النتائج تقديرات نموذجية ولا تدّعي دقة مخبرية.")
    st.markdown("### 🔬 بنية الليف الناتج")
    c1, c2 = st.columns(2)
    c1.plotly_chart(cross_section(res["process"], fb["diameter_um"], fb["skin_fraction"], computed=True), width="stretch")
    c2.plotly_chart(fiber_3d(fb["orientation"], fb["diameter_um"], fb["crystallinity"]), width="stretch")
    with st.expander("📋 جدول المقطع الكامل"):
        st.dataframe(df.round(5), hide_index=True, width="stretch")
