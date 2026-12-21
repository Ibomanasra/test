"""المحاكاة الديناميكية المباشرة (Real-Time Dynamic Simulation)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.simulation_engine import DYN_TAUS, DynamicSimulator, run_simulation, summarize
from core.validation import ValidationError, default_params
from database.experiments import save_experiment
from ui import common
from visualization import charts

LIVE_KEYS = ["dope_temp", "supply_pressure", "flow_rate", "cellulose_conc", "takeup_speed", "draw_ratio", "bath_temp", "bath_acid"]


def _sim() -> DynamicSimulator:
    ss = st.session_state
    sim = ss.get("dyn_sim")
    if sim is None or sim.setpoints.get("process") != ss.params["process"]:
        sim = DynamicSimulator(dict(ss.params))
        ss.dyn_sim = sim
    return sim


def _status(sim: DynamicSimulator) -> str:
    if sim.running:
        return '<span class="fa-status fa-run"><span class="fa-dot"></span>المحاكاة تعمل</span>'
    if sim.t > 0:
        return '<span class="fa-status fa-pause"><span class="fa-dot"></span>متوقفة مؤقتاً</span>'
    return '<span class="fa-status fa-stop"><span class="fa-dot"></span>متوقفة – جاهزة للبدء</span>'


def render():
    common.hero("⏱️ المحاكاة الديناميكية المباشرة (Real-Time Dynamic Simulation)",
                "غيّر الضغط والحرارة والتركيز والسحب أثناء التشغيل وشاهد الاستجابة الزمنية للنظام")
    sim = _sim()
    try:
        sim.update_setpoints(st.session_state.params)
    except ValidationError as e:
        common.show_errors(e.errors)

    st.markdown(_status(sim), unsafe_allow_html=True)
    c = st.columns(6)
    if c[0].button("▶ بدء", width="stretch", disabled=sim.running or sim.t > 0, type="primary"):
        sim.running = True
        st.rerun()
    if c[1].button("⏸ إيقاف مؤقت", width="stretch", disabled=not sim.running):
        sim.running = False
        st.rerun()
    if c[2].button("⏯ استكمال", width="stretch", disabled=sim.running or sim.t == 0):
        sim.running = True
        st.rerun()
    if c[3].button("🔁 إعادة التشغيل", width="stretch"):
        sim.reset(dict(st.session_state.params))
        sim.running = True
        st.rerun()
    if c[4].button("↺ إعادة ضبط القيم", width="stretch"):
        common.set_params(default_params(st.session_state.params["process"]))
        sim.update_setpoints(st.session_state.params)
        st.rerun()
    save_clicked = c[5].button("💾 حفظ التجربة", width="stretch")

    left, right = st.columns([1, 3], gap="large")
    with left:
        st.markdown("#### 🎚️ القيم المضبوطة (Setpoints)")
        common.choice_widget("pressure_mode", "dyn")
        p = st.session_state.params
        for k in LIVE_KEYS:
            if (k == "supply_pressure" and p["pressure_mode"] != "pressure") or (k == "flow_rate" and p["pressure_mode"] != "flow"):
                continue
            common.param_widget(k, "dyn")
        st.select_slider("تسريع الزمن", options=[1, 2, 5, 10, 20, 50], value=5, key="dyn_speed",
                                 help="عدد الثواني المحاكاة لكل تحديث للشاشة")
        with st.expander("ℹ️ كيف تعمل المحاكاة؟"):
            st.markdown("كل متغير فعلي يتبع قيمته المضبوطة باستجابة من الرتبة الأولى:")
            st.latex(r"\frac{dx}{dt}=\frac{x_{set}-x}{\tau}")
            st.dataframe(pd.DataFrame({"المتغير": list(DYN_TAUS), "τ (s)": list(DYN_TAUS.values())}), hide_index=True)
            st.caption("ثوابت τ افتراضات تعليمية تمثل المبادل الحراري والمضخة والخلط. المخرجات تُحسب لحظياً من النماذج المستقرة "
                       "(تقريب شبه مستقر). الضغط لا يغيّر سرعة التفاعلات الكيميائية في النموذج.")

    if save_clicked:
        try:
            res = run_simulation(sim.state, with_profiles=False)
            hist = sim.history[-300:]
            eid = save_experiment(f"محاكاة ديناميكية t={sim.t:.0f}s", res, summarize(res), kind="dynamic",
                                  analysis={"history": hist}, notes="حالة لحظية من المحاكاة الديناميكية")
            st.success(f"تم حفظ الحالة الحالية كتجربة رقم {eid} (مع آخر {len(hist)} نقطة زمنية).")
        except (ValidationError, ValueError) as e:
            st.error(str(e))

    with right:
        interval = 0.8 if sim.running else None

        @st.fragment(run_every=interval)
        def live():
            if sim.running:
                sim.step(dt=float(st.session_state.get("dyn_speed", 5)))
            elif not sim.history:
                sim.step(dt=0.0)
            if sim.last_error:
                st.error("⛔ " + sim.last_error)
            if not sim.history:
                return
            h = pd.DataFrame(sim.history)
            last = sim.history[-1]
            st.caption(f"زمن المحاكاة: {sim.t:.0f} s · عدد النقاط: {len(h)}")
            m = st.columns(4)
            prev = sim.history[-2] if len(sim.history) > 1 else last
            for col, k in zip(m, ["فرق الضغط عبر الفوهة (bar)", "معدل التدفق لكل ثقب (mL/min)", "اللزوجة η0 (Pa·s)", "المتانة (cN/dtex)"]):
                col.metric(k, f"{last[k]:.4g}", f"{last[k]-prev[k]:+.3g}", delta_color="off")
            m = st.columns(4)
            for col, k in zip(m, ["درجة حرارة المحلول (°C)", "الكثافة الطولية (dtex)", "قطر الليف الجاف (µm)", "مؤشر الاستقرار"]):
                col.metric(k, f"{last[k]:.4g}", f"{last[k]-prev[k]:+.3g}", delta_color="off")
            st.markdown(f"**حالة الاستقرار:** {last['حالة الاستقرار']}")
            common.show_badges("simulated")
            st.plotly_chart(charts.multi_axis_time(
                h.rename(columns={"t": "الزمن (s)"}), "الزمن (s)",
                ["الضغط قبل الفوهة (bar g)", "معدل التدفق لكل ثقب (mL/min)", "اللزوجة η0 (Pa·s)",
                 "درجة حرارة المحلول (°C)", "الكثافة الطولية (dtex)", "المتانة (cN/dtex)", "مؤشر الاستقرار"],
                "الاستجابة الزمنية", 900), width="stretch", key="dyn_chart")

        live()
