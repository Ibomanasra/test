"""ميكانيكا الموائع في فوهة الغزل."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core.constants import BAR, P_ATM
from core.simulation_engine import sweep
from ui import common
from visualization import charts
from visualization.animations import capillary_flow_html


def render():
    common.hero("🌊 ميكانيكا الموائع في الغزل", "التدفق الحجمي، السرعة، الضغط، معدل القص، والنماذج الريولوجية مع حدود كل نموذج")
    left, right = st.columns([2, 3], gap="large")
    with left:
        common.choice_widget("rheology_model", "fl")
        common.choice_widget("pressure_mode", "fl")
        for k in ("flow_rate", "supply_pressure", "hole_diameter", "ld_ratio", "n_holes", "filter_resistance",
                  "cellulose_conc", "dope_temp", "immersion_depth", "flow_index", "relaxation_time", "ea_visc"):
            if k == "flow_rate" and st.session_state.params["pressure_mode"] != "flow":
                continue
            if k == "supply_pressure" and st.session_state.params["pressure_mode"] != "pressure":
                continue
            common.param_widget(k, "fl")
    res, errs = common.simulate()
    if errs:
        with right:
            common.show_errors(errs)
        return
    fl, so, p = res["flow"], res["solution"], res["params"]
    with right:
        common.show_badges("fact", "simulated")
        m = st.columns(3)
        m[0].metric("التدفق الحجمي لكل ثقب", f"{fl['Q_hole']*6e7:.4f} mL/min", f"{fl['Q_hole']:.3e} m³/s", delta_color="off")
        m[1].metric("التدفق الكلي", f"{fl['Q_total']*6e7:.2f} mL/min")
        m[2].metric("السرعة المتوسطة", f"{fl['v_mean']:.3f} m/s")
        m = st.columns(3)
        m[0].metric("معدل القص الظاهري 4Q/πR³", f"{fl['gamma_app']:.3g} 1/s")
        m[1].metric("معدل القص الحقيقي عند الجدار", f"{fl['gamma_w']:.3g} 1/s")
        m[2].metric("إجهاد القص عند الجدار", f"{fl['tau_w']/1000:.3g} kPa")
        m = st.columns(3)
        m[0].metric("η0 (قص صفري)", f"{so['eta0']:.3g} Pa·s")
        m[1].metric("اللزوجة الظاهرية عند الجدار", f"{fl['eta_wall']:.3g} Pa·s")
        m[2].metric("رينولدز (Metzner–Reed)", f"{fl['reynolds']:.3g}", "صفحي ✅" if fl["laminar"] else "مضطرب ⚠️", delta_color="off")
        st.markdown("##### الضغط: المطلق مقابل المقاس")
        dfp = pd.DataFrame([
            ("مخرج المضخة", fl["p_supply_gauge"] / BAR, fl["p_supply_abs"] / BAR),
            ("قبل الفوهة (بعد المرشح)", fl["p_before_gauge"] / BAR, fl["p_before_abs"] / BAR),
            ("بعد الفوهة (في الحمام)", fl["p_after_gauge"] / BAR, fl["p_after_abs"] / BAR),
        ], columns=["الموضع", "الضغط المقاس bar(g)", "الضغط المطلق bar(a)"])
        st.dataframe(dfp.round(4), hide_index=True, width="stretch")
        st.caption(f"الضغط المطلق = الضغط المقاس + الضغط الجوي ({P_ATM/BAR:.5f} bar). "
                   f"هبوط المرشح = {fl['dp_filter']/BAR:.3f} bar، فرق الضغط عبر الفوهة = {fl['dp_capillary']/BAR:.3f} bar.")

    st.markdown("### المعادلة المستخدمة")
    model = p["rheology_model"]
    if model == "newtonian":
        st.latex(r"\Delta P=\frac{8\,\eta\,L\,Q}{\pi R^4}")
        st.markdown("**الرموز:** ΔP فرق الضغط (Pa)، η اللزوجة الديناميكية (Pa·s)، L طول القناة (m)، Q التدفق الحجمي (m³/s)، R نصف قطر الثقب (m).")
        st.warning("شروط هاغن-بوازوي: سائل نيوتوني، تدفق صفحي متطور، غير قابل للانضغاط، بدون انزلاق. "
                   "محاليل الغزل البوليمرية **غير نيوتونية** (تترقق بالقص)، لذا يبالغ هذا القانون في تقدير الضغط.")
    elif model == "power_law":
        st.latex(r"\eta=K\dot\gamma^{\,n-1},\quad \tau_w=K\left[\frac{3n+1}{n}\,\frac{Q}{\pi R^3}\right]^n,\quad \Delta P=\frac{2L\tau_w}{R}")
        st.markdown(f"**الرموز:** K معامل الاتساق = {so['K']:.3g} Pa·sⁿ، n أس الجريان = {so['n']:.2f}، τw إجهاد القص عند الجدار. "
                    "الحد: لا يصف الهضبة النيوتونية عند القص المنخفض.")
    else:
        st.latex(r"\eta(\dot\gamma)=\eta_\infty+\frac{\eta_0-\eta_\infty}{1+(\lambda\dot\gamma)^{1-n}},\qquad Q=\frac{\pi R^3}{\tau_w^3}\int_0^{\tau_w}\tau^2\dot\gamma(\tau)\,d\tau")
        st.markdown(f"**الرموز:** η0 = {so['eta0']:.3g} Pa·s، λ = {so['lambda']:.3g} s، n = {so['n']:.2f}. "
                    "يُحل تكامل وايسنبرغ–رابينوفيتش عددياً لإيجاد τw ثم ΔP = 2Lτw/R. الحد: لا يشمل المرونة وخسائر المدخل.")
    st.latex(r"Re_{MR}=\frac{\rho\,v\,D}{\tau_w/(8v/D)}\qquad \Delta P_{filter}=\eta_0\,Q_{total}\,R_f")

    pr = res["profiles"]
    c1, c2 = st.columns(2)
    fc = pd.DataFrame({"معدل القص (1/s)": pr["flow_curve"]["gamma"], "اللزوجة (Pa·s)": pr["flow_curve"]["eta"]})
    fig = charts.lines(fc, "معدل القص (1/s)", ["اللزوجة (Pa·s)"], "منحنى الجريان (Flow Curve)", logx=True, logy=True)
    fig.add_vline(x=fl["gamma_w"], line_dash="dash", line_color="#be123c", annotation_text="الفوهة")
    c1.plotly_chart(fig, width="stretch")
    vp = pd.DataFrame({"r/R": pr["velocity"]["r"] / pr["velocity"]["r"][-1], "u/ū": pr["velocity"]["u"] / fl["v_mean"]})
    vp_full = pd.concat([vp.assign(**{"r/R": -vp["r/R"]}).iloc[::-1], vp])
    c2.plotly_chart(charts.lines(vp_full, "r/R", ["u/ū"], "توزيع السرعة داخل القناة (مطبّع)"), width="stretch")
    common.html(capillary_flow_html(pr["velocity"]["r"], pr["velocity"]["u"],
                                    {"vmean": fl["v_mean"], "model": model}), 290)

    st.markdown("### 🔎 تحليل الحساسية")
    key = st.selectbox("المتغير", ["flow_rate", "hole_diameter", "dope_temp", "cellulose_conc", "supply_pressure"],
                       format_func=lambda k: {"flow_rate": "سرعة التدفق", "hole_diameter": "قطر الفوهة", "dope_temp": "درجة الحرارة",
                                              "cellulose_conc": "التركيز", "supply_pressure": "ضغط التغذية"}[k], key="fl_sweep")
    base = st.session_state.params
    if key == "supply_pressure" and base["pressure_mode"] != "pressure":
        st.info("ضغط التغذية متغير مستقل فقط في نمط «التحكم بالضغط». غيّر نمط التحكم أعلاه.")
        return
    if key == "flow_rate" and base["pressure_mode"] != "flow":
        st.info("سرعة التدفق متغير مستقل فقط في نمط «التحكم بالتدفق».")
        return
    from core.validation import SPEC_BY_KEY
    s = SPEC_BY_KEY[key]
    lo, hi = s.typ_range(base["process"])
    xs = np.geomspace(max(lo, 1e-3), hi, 25) if key in ("flow_rate", "supply_pressure") else np.linspace(lo, hi, 25)
    df = pd.DataFrame([r for r in sweep(base, key, xs) if r["_ok"]]).rename(columns={"_x": s.label})
    if len(df):
        c1, c2 = st.columns(2)
        c1.plotly_chart(charts.lines(df, s.label, ["فرق الضغط عبر الفوهة (bar)", "ضغط المضخة (bar g)"], "الضغط"), width="stretch")
        c2.plotly_chart(charts.lines(df, s.label, ["معدل التدفق لكل ثقب (mL/min)", "اللزوجة عند الجدار (Pa·s)"], "التدفق واللزوجة"), width="stretch")
