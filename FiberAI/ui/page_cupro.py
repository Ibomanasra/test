"""وحدة طريقة النحاس والأمونيا (Cupro) – مستقلة تماماً عن الفسكوز."""
from __future__ import annotations

import streamlit as st

from core.chemical_models import CUPRO_EQUATIONS
from core.constants import BAR
from processes import cupro as C
from ui import common
from visualization import charts
from visualization.animations import molecular_reaction_html, process_flow_html, spinning_line_html


def render():
    common.ensure_process("cupro")
    common.hero("🔵 محاكاة طريقة النحاس والأمونيا (Cupro / Cuprammonium)",
                "إذابة السليلوز في كاشف شفايتزر ثم الغزل مع الشد في ماء دافئ وإعادة التكوين في حمام حمضي مخفف")
    st.warning("هذه الوحدة مستقلة عن الفسكوز: لا زانثاتة ولا CS₂ ولا حمام مولر. الكيمياء والمذيب وطريقة التخثر مختلفة.")
    common.html(process_flow_html(C.FLOW, "#1d4ed8", 130), 140)
    p = st.session_state.params
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    ts = C.stage_timeseries(p)

    t1, t2, t3, t4 = st.tabs(["⚗️ الكيمياء والكاشف", "💧 الإذابة والمحلول", "🧵 الغزل مع الشد", "🛁 الترسيب وإعادة التكوين"])
    with t1:
        common.show_badges("fact")
        for i, (title, txt) in enumerate(C.STEPS[:4], 1):
            st.markdown(f"**{i}. {title}:** {txt}")
        st.markdown("**المعادلة المؤكدة لتكوين المعقد:**")
        st.latex(CUPRO_EQUATIONS["reagent"])
        st.latex(r"\text{Schweizer's reagent: } [\mathrm{Cu(NH_3)_4(H_2O)_2}]^{2+}\ (\mathrm{OH^-})_2")
        common.show_badges("illustrative")
        st.markdown("**تمثيل تعليمي مبسط لدور المعقد في الإذابة (ليس معادلة جزيئية كاملة):**")
        common.flow_steps(["وحدة غلوكوز: OH عند C2 و C3", "نزع بروتون المجموعتين في الوسط القاعدي",
                           "ارتباط Cu²⁺ بذرتي الأكسجين (معقد مخلبي)", "تفكك الروابط الهيدروجينية بين السلاسل", "ذوبان السلاسل"])
        st.info(C.NOTE)
    with t2:
        common.show_badges("simulated")
        a, b = st.columns([2, 3])
        with a:
            for k in ("cu_ratio", "dissolution_temp", "dissolution_time", "oxygen_exposure", "cellulose_conc", "dope_temp"):
                common.param_widget(k, "cu")
        with b:
            ch = res["chemistry"]
            m = st.columns(3)
            m[0].metric("نسبة الإذابة", f"{ch['solubility']*100:.1f} %")
            m[1].metric("DP عند الغزل", f"{ch['dp_spin']:.0f}", f"من {ch['dp0']:.0f}")
            m[2].metric("اللزوجة η0", f"{res['solution']['eta0']:.3g} Pa·s")
            st.markdown(f"**{C.STEPS[4][0]}:** {C.STEPS[4][1]}")
        c1, c2 = st.columns(2)
        df = ts["dissolution"]
        c1.plotly_chart(charts.lines(df, df.columns[0], list(df.columns[1:]), "الإذابة مقابل نسبة النحاس والحرارة (نوعي)"), width="stretch")
        df = ts["degradation"]
        c2.plotly_chart(charts.lines(df, df.columns[0], list(df.columns[1:]), "انخفاض DP بالأكسجين (معادلة إكنستام)"), width="stretch")
        st.plotly_chart(charts.lines(ts["viscosity"], "تركيز السليلوز (%)", ["اللزوجة η0 (Pa·s)"], "لزوجة محلول الكوبرو مقابل التركيز", logy=True), width="stretch")
    with t3:
        common.show_badges("fact", "simulated")
        st.markdown(f"**{C.STEPS[5][0]}:** {C.STEPS[5][1]}\n\n**{C.STEPS[6][0]}:** {C.STEPS[6][1]}")
        a, b = st.columns([2, 3])
        with a:
            for k in ("flow_rate", "hole_diameter", "takeup_speed", "draw_ratio", "bath_temp", "bath_length"):
                common.param_widget(k, "cu")
        with b:
            fl, fb = res["flow"], res["fiber"]
            m = st.columns(2)
            m[0].metric("نسبة سحب الخيط في القمع", f"{fb['spin_stretch']:.1f} ×")
            m[1].metric("القطر النهائي", f"{fb['diameter_um']:.1f} µm")
            m = st.columns(2)
            m[0].metric("فرق الضغط عبر الفوهة", f"{fl['dp_capillary']/BAR:.3f} bar")
            m[1].metric("الكثافة الطولية", f"{fb['dtex']:.2f} dtex")
            st.caption("التخثر البطيء في الماء يسمح بنسبة شد كبيرة جداً مقارنة بالفسكوز (حدها الإرشادي في النموذج ≈ 250).")
        common.html(spinning_line_html(res), 560)
    with t4:
        common.show_badges("fact", "illustrative")
        for title, txt in C.STEPS[7:]:
            st.markdown(f"**{title}:** {txt}")
        common.param_widget("bath_acid", "cu")
        fb = res["fiber"]
        m = st.columns(4)
        m[0].metric("التخثر عند مخرج القمع", f"{fb['coag_exit']*100:.0f} %")
        m[1].metric("إزالة النحاس/إعادة التكوين", f"{fb['reg_exit']*100:.0f} %")
        m[2].metric("المتانة", f"{fb['tenacity']:.2f} cN/dtex")
        m[3].metric("استعادة الرطوبة", f"{fb['regain']:.1f} %")
        common.html(molecular_reaction_html("cupro"), 290)
    common.show_warnings(res)
