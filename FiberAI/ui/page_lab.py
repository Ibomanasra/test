"""لوحة التجارب التفاعلية المركزية."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.constants import BAR
from core.simulation_engine import summarize
from core.validation import G_BATH, G_CHEM_C, G_CHEM_V, G_DOPE, G_DRAW, G_RHEO, G_SPIN, default_params
from database.experiments import delete_template, list_templates, save_experiment, save_template
from ui import common
from visualization import charts
from visualization.animations import spinning_line_html


def _results(res):
    fl, fb, so = res["flow"], res["fiber"], res["solution"]
    st.markdown("#### 📟 النتائج المحسوبة")
    common.show_badges("simulated")
    m = st.columns(4)
    m[0].metric("اللزوجة η0", f"{so['eta0']:.3g} Pa·s")
    m[1].metric("اللزوجة عند الجدار", f"{fl['eta_wall']:.3g} Pa·s")
    m[2].metric("درجة البلمرة", f"{res['chemistry']['dp_spin']:.0f}")
    m[3].metric("معدل القص", f"{fl['gamma_w']:.3g} 1/s")
    m = st.columns(4)
    m[0].metric("ضغط المضخة", f"{fl['p_supply_gauge']/BAR:.3f} bar(g)")
    m[1].metric("قبل الفوهة (مطلق)", f"{fl['p_before_abs']/BAR:.3f} bar(a)")
    m[2].metric("بعد الفوهة (مطلق)", f"{fl['p_after_abs']/BAR:.3f} bar(a)")
    m[3].metric("فرق الضغط ΔP", f"{fl['dp_capillary']/BAR:.3f} bar")
    m = st.columns(4)
    m[0].metric("التدفق لكل ثقب", f"{fl['Q_hole']*6e7:.4f} mL/min")
    m[1].metric("الكثافة الطولية", f"{fb['dtex']:.2f} dtex")
    m[2].metric("قطر الليف", f"{fb['diameter_um']:.2f} µm")
    m[3].metric("نسبة سحب الخيط", f"{fb['spin_stretch']:.2f}")
    m = st.columns(4)
    m[0].metric("المتانة", f"{fb['tenacity']:.2f} cN/dtex")
    m[1].metric("الاستطالة", f"{fb['elongation']:.1f} %")
    m[2].metric("معامل التوجه", f"{fb['orientation']:.2f}")
    m[3].metric("استعادة الرطوبة", f"{fb['regain']:.1f} %")


def render():
    common.hero("🎛️ لوحة التجارب التفاعلية", "اضبط عدة متغيرات معاً – تُعاد المحاكاة الكاملة تلقائياً عند كل تغيير")
    p = st.session_state.params
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.markdown("#### ⚙️ الإعدادات")
        c1, c2 = st.columns(2)
        common.choice_widget("process", "cp", c1)
        common.choice_widget("raw_material", "cp", c2)
        c1, c2 = st.columns(2)
        common.choice_widget("pressure_mode", "cp", c1)
        common.choice_widget("rheology_model", "cp", c2)
        p = st.session_state.params
        groups = [G_CHEM_V if p["process"] == "viscose" else G_CHEM_C, G_DOPE, G_SPIN, G_BATH, G_DRAW, G_RHEO]
        for g in groups:
            with st.expander(g, expanded=g in (G_DOPE, G_SPIN)):
                common.group_widgets(g, "cp")
        b1, b2 = st.columns(2)
        if b1.button("↺ إعادة ضبط القيم", width="stretch"):
            common.set_params(default_params(p["process"]))
            st.rerun()
        with b2.popover("📋 القوالب", width="stretch"):
            name = st.text_input("اسم القالب", key="tpl_name")
            if st.button("💾 حفظ الإعدادات كقالب"):
                try:
                    save_template(name, st.session_state.params)
                    st.success("تم حفظ القالب.")
                except ValueError as e:
                    st.error(str(e))
            tpls = list_templates()
            if tpls:
                sel = st.selectbox("القوالب المحفوظة", tpls, format_func=lambda t: t["name"], key="tpl_sel")
                c1, c2 = st.columns(2)
                if c1.button("📂 تحميل"):
                    common.set_params(sel["params"])
                    st.rerun()
                if c2.button("🗑 حذف"):
                    delete_template(sel["id"])
                    st.rerun()
            else:
                st.caption("لا توجد قوالب محفوظة.")

    with right:
        res, errs = common.simulate()
        if errs:
            common.show_errors(errs)
            st.stop()
        st.session_state.last_result = res
        stab = res["stability"]
        g1, g2 = st.columns([1, 1])
        g1.plotly_chart(charts.gauge(stab["score"], "مؤشر استقرار الغزل", stab["label"]), width="stretch")
        with g2:
            st.markdown("**عوامل الاستقرار (إرشادية):**")
            st.dataframe(pd.DataFrame([{"العامل": f["name"], "الدرجة": round(f["score"], 3), "التفاصيل": f["detail"]}
                                       for f in stab["factors"]]), hide_index=True, width="stretch", height=250)
        _results(res)
        common.show_warnings(res)
        common.html(spinning_line_html(res), 560)
        st.markdown("#### 💾 حفظ التجربة")
        c1, c2 = st.columns([3, 1])
        name = c1.text_input("اسم التجربة", value=st.session_state.get("last_name", "تجربة جديدة"), key="exp_name")
        notes = st.text_area("ملاحظات", key="exp_notes", height=68)
        if c2.button("💾 حفظ التجربة", type="primary", width="stretch"):
            try:
                eid = save_experiment(name, res, summarize(res), notes=notes)
                st.session_state.last_name = name
                st.success(f"تم حفظ التجربة رقم {eid}. يمكنك مقارنتها وتصديرها من صفحات «مقارنة التجارب» و«التقارير».")
            except ValueError as e:
                st.error(str(e))
