"""مستويات العرض: الجزيئي، الكيميائي، الصناعي، المجهري، ثلاثي الأبعاد."""
from __future__ import annotations

import streamlit as st

from core.chemical_models import CUPRO_EQUATIONS, VISCOSE_EQUATIONS
from ui import common
from visualization.animations import molecular_reaction_html, process_flow_html, spinning_line_html
from visualization.fiber_view import SHAPES, cross_section, fiber_3d, fringed_micelle, spinneret_3d
from visualization.molecular_view import cellulose_3d, haworth_svg


def render():
    common.hero("🔬 مستويات العرض", "من الجزيء إلى المصنع – مع تمييز واضح بين الرسم التوضيحي والنموذج المحسوب")
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    fb, p = res["fiber"], res["params"]
    t = st.tabs(["⚛️ الجزيئي", "⚗️ الكيميائي", "🏭 الصناعي", "🔍 المجهري", "🧊 ثلاثي الأبعاد"])
    with t[0]:
        common.show_badges("fact", "illustrative")
        st.markdown(haworth_svg(), unsafe_allow_html=True)
        st.plotly_chart(cellulose_3d(6, 2, 2, 0.0), width="stretch", key="v_mol")
        st.caption("التركيب (روابط β-1,4، مجموعات OH) حقيقة كيميائية؛ الإحداثيات ثلاثية الأبعاد تخطيطية.")
    with t[1]:
        common.show_badges("fact", "illustrative")
        if p["process"] == "viscose":
            for k in ("alkalization", "xanthation", "byproduct", "regeneration"):
                st.latex(VISCOSE_EQUATIONS[k])
            common.html(process_flow_html(["سليلوز", "سليلوز قلوي", "زانثات السليلوز", "محلول الفسكوز", "سليلوز II متجدد"], "#b45309", 110), 120)
        else:
            st.latex(CUPRO_EQUATIONS["reagent"])
            common.html(process_flow_html(["سليلوز", "معقد Cu–سليلوز (تمثيل)", "محلول أزرق", "تخثر في الماء", "إزالة النحاس بالحمض", "سليلوز II"], "#1d4ed8", 110), 120)
        common.html(molecular_reaction_html(p["process"]), 290)
    with t[2]:
        common.show_badges("simulated", "illustrative")
        common.html(spinning_line_html(res), 560)
        st.plotly_chart(spinneret_3d(int(p["n_holes"]), p["hole_diameter"]), width="stretch", key="v_spn")
    with t[3]:
        kind = st.selectbox("نوع الليف", list(SHAPES), format_func=lambda k: {"viscose": "الفسكوز", "cupro": "الكوبرو", "cotton": "القطن",
                                                                               "silk": "الحرير الطبيعي", "acetate": "أسيتات السليلوز"}[k],
                            index=0 if p["process"] == "viscose" else 1, key="v_kind")
        computed = kind == p["process"]
        common.show_badges("simulated" if computed else "illustrative", "illustrative")
        d = fb["diameter_um"] if computed else {"cotton": 16.0, "silk": 11.0, "acetate": 14.0, "viscose": 12.0, "cupro": 10.0}[kind]
        c1, c2 = st.columns(2)
        c1.plotly_chart(cross_section(kind, d, fb["skin_fraction"] if computed else 0.25, computed=computed), width="stretch", key="v_cs")
        c2.plotly_chart(fringed_micelle(fb["crystallinity"] if computed else 0.6 if kind == "cotton" else 0.4), width="stretch", key="v_fm")
    with t[4]:
        common.show_badges("simulated")
        st.markdown("تدوير بالسحب، تقريب بعجلة الفأرة. ميل الليفات الدقيقة مسحوب من توزيع يطابق معامل التوجه المحسوب "
                    r"$\langle\cos^2\theta\rangle=(2f+1)/3$.")
        f_override = st.slider("معامل التوجه للعرض (افتراضياً قيمة المحاكاة)", 0.0, 0.95, float(round(fb["orientation"], 2)), 0.01, key="v_f")
        st.plotly_chart(fiber_3d(f_override, fb["diameter_um"], fb["crystallinity"]), width="stretch", key="v_3d")
