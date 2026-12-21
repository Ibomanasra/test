"""وحدة محاكاة طريقة الفسكوز – المراحل الثماني."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core.chemical_models import VISCOSE_EQUATIONS, stoichiometry_cs2
from core.constants import BAR
from core.simulation_engine import sweep
from processes import viscose as V
from ui import common
from visualization import charts
from visualization.animations import molecular_reaction_html, process_flow_html, spinning_line_html


def _equations(keys):
    for k in keys:
        st.latex(VISCOSE_EQUATIONS[k])


def render():
    common.ensure_process("viscose")
    common.hero("🧪 محاكاة طريقة الفسكوز (Viscose Process)",
                "ثماني مراحل مترابطة: كل تغيير في متغيرات مرحلة يُعاد حسابه عبر السلسلة كاملة حتى خواص الليف")
    p = st.session_state.params
    common.html(process_flow_html([s["title"].split(":")[1].split("(")[0].strip() for s in V.STAGES], "#b45309", 130), 140)
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    ts = V.stage_timeseries(p)
    st.plotly_chart(charts.gantt(V.timeline(p), "المخطط الزمني التقريبي للعملية (محسوب من أزمنة المراحل المدخلة)"), width="stretch")
    ch = res["chemistry"]

    tabs = st.tabs([f"{s['icon']} {i + 1}. {s['title'].split(':')[1].split('(')[0].strip()}" for i, s in enumerate(V.STAGES)])
    for tab, stage in zip(tabs, V.STAGES):
        with tab:
            st.subheader(stage["title"])
            left, right = st.columns([3, 2])
            with left:
                common.show_badges("fact" if stage["equations"] else "published", "simulated")
                st.markdown(stage["science"])
                if stage["equations"]:
                    st.markdown("**المعادلات:**")
                    _equations(stage["equations"])
                st.info("📌 " + stage["effects"])
            with right:
                st.markdown("**المتغيرات (تُحدّث المحاكاة فوراً):**")
                for k in stage["variables"]:
                    common.param_widget(k, "vs")
            sid = stage["id"]
            if sid == "alkali":
                a, b = st.columns(2)
                a.metric("نسبة التحويل إلى سليلوز قلوي", f"{ch['alk_conversion']*100:.1f} %")
                b.metric("درجة الانتفاخ النسبية", f"{ch['swelling']:.2f}")
                c1, c2 = st.columns(2)
                c1.plotly_chart(charts.lines(ts["alkali_conc"], "تركيز NaOH (%)", ["نسبة التحويل إلى سليلوز قلوي"],
                                             "التحويل مقابل تركيز القلوي (شبه تجريبي)"), width="stretch")
                c2.plotly_chart(charts.lines(ts["alkali_time"], "الزمن (ساعة)", ["نسبة التحويل"], "التحويل مع الزمن"), width="stretch")
            elif sid == "aging":
                a, b = st.columns(2)
                a.metric("DP الابتدائية (المادة الخام)", f"{ch['dp0']:.0f}")
                b.metric("DP بعد التعتيق", f"{ch['dp_spin']:.0f}", f"{(ch['dp_spin']/ch['dp0']-1)*100:.0f} %")
                st.latex(r"\frac{1}{DP_t}=\frac{1}{DP_0}+k(T)\,t,\qquad k(T)=k_{ref}\,e^{-\frac{E_a}{R}\left(\frac{1}{T}-\frac{1}{T_{ref}}\right)}")
                df = ts["aging"]
                st.plotly_chart(charts.lines(df, "الزمن (ساعة)", list(df.columns[1:]), "انخفاض درجة البلمرة أثناء التعتيق (معادلة إكنستام)"), width="stretch")
            elif sid == "xanth":
                stq = stoichiometry_cs2(p["cs2_charge"])
                a, b, c = st.columns(3)
                a.metric("قيمة γ بعد الزانثاتة", f"{ch['gamma_xanthation']:.1f}")
                b.metric("نسبة مولات CS₂ / AGU", f"{stq['ratio']:.2f}")
                c.metric("كفاءة تحويل CS₂ (تقدير)", f"{ch['cs2_efficiency']*100:.0f} %")
                st.plotly_chart(charts.lines(ts["xanth"], "الزمن (ساعة)", ["قيمة γ", "الحد الأقصى γ_max"], "تطور قيمة γ (رتبة أولى)",
                                             dash={"الحد الأقصى γ_max": "dash"}), width="stretch")
            elif sid == "dissolve":
                a, b = st.columns(2)
                a.metric("نسبة الذوبان (من γ)", f"{ch['solubility']*100:.1f} %")
                b.metric("لزوجة المحلول η0 عند حرارته", f"{res['solution']['eta0']:.3g} Pa·s")
                c1, c2 = st.columns(2)
                c1.plotly_chart(charts.lines(ts["dissolve"], "تركيز السليلوز (%)", ["اللزوجة η0 (Pa·s)"], "اللزوجة مقابل التركيز", logy=True), width="stretch")
                c2.plotly_chart(charts.lines(ts["solubility"], "قيمة γ", ["نسبة الذوبان"], "الذوبان مقابل γ (شبه تجريبي)"), width="stretch")
            elif sid == "ripen":
                a, b = st.columns(2)
                a.metric("γ عند الغزل", f"{ch['gamma_spin']:.1f}")
                b.metric("معامل اللزوجة النسبي (نوعي)", f"{ch['visc_factor']:.2f}")
                if ch["gamma_spin"] < 18:
                    st.error("⚠️ خطر التهلّم: قيمة γ منخفضة جداً (نضج زائد).")
                st.plotly_chart(charts.multi_axis_time(ts["ripen"], "الزمن (ساعة)", ["قيمة γ", "معامل اللزوجة النسبي (نوعي)", "درجة النضج"],
                                                       "النضج: تغير γ واللزوجة (منحنى اللزوجة نوعي توضيحي)", 480), width="stretch")
            elif sid == "spin":
                fl = res["flow"]
                a, b, c, d = st.columns(4)
                a.metric("الضغط قبل الفوهة", f"{fl['p_before_abs']/BAR:.3f} bar(a)")
                b.metric("الضغط بعد الفوهة", f"{fl['p_after_abs']/BAR:.3f} bar(a)")
                c.metric("فرق الضغط", f"{fl['dp_capillary']/BAR:.3f} bar")
                d.metric("سرعة الخروج", f"{res['fiber']['v0']*60:.1f} m/min")
                st.latex(r"\Delta P=\frac{2L\tau_w}{R}\quad(\text{Newtonian: }\Delta P=\tfrac{8\eta LQ}{\pi R^4})")
                common.html(spinning_line_html(res), 560)
            elif sid == "coag":
                fb = res["fiber"]
                a, b, c = st.columns(3)
                a.metric("زمن الإقامة في الحمام", f"{fb['t_bath']:.2f} s")
                b.metric("التخثر عند المخرج", f"{fb['coag_exit']*100:.0f} %")
                c.metric("إعادة التكوين عند مخرج الحمام الأول", f"{fb['reg_exit']*100:.0f} %",
                         help="تُستكمل إعادة التكوين في الحمام الثاني والغسل.")
                common.html(molecular_reaction_html("viscose"), 290)
            elif sid == "finish":
                fb = res["fiber"]
                a, b, c, d = st.columns(4)
                a.metric("معامل التوجه f", f"{fb['orientation']:.2f}")
                b.metric("المتانة", f"{fb['tenacity']:.2f} cN/dtex")
                c.metric("الاستطالة", f"{fb['elongation']:.0f} %")
                d.metric("الكثافة الطولية", f"{fb['dtex']:.2f} dtex")
                rows = sweep(p, "draw_ratio", np.linspace(1.0, 2.0, 11))
                df = pd.DataFrame([r for r in rows if r["_ok"]])
                if len(df):
                    st.plotly_chart(charts.lines(df.rename(columns={"_x": "نسبة السحب اللدن"}), "نسبة السحب اللدن",
                                                 ["المتانة (cN/dtex)", "معامل التوجه (Hermans)"], "أثر السحب على التوجه والمتانة"), width="stretch")
    common.show_warnings(res)
    st.success(f"✅ نتيجة السلسلة كاملة: {res['fiber']['dtex']:.2f} dtex، متانة {res['fiber']['tenacity']:.2f} cN/dtex، "
               f"استقرار {res['stability']['score']:.0f}/100 ({res['stability']['label']}). "
               "للحفظ والتحليل انتقل إلى «لوحة التجارب التفاعلية».")
