"""الدقة العلمية والتحقق: توثيق كل نموذج وتصنيف أنواع المعلومات."""
from __future__ import annotations

import streamlit as st

from core.constants import INFO_KINDS
from core.model_docs import LIMITATIONS, MODELS
from processes.material_properties import SOURCES
from ui import common


def render():
    common.hero("✅ الدقة العلمية والنماذج", "لكل نموذج: الاسم، المعادلة، المصدر، الوحدات، نطاق التطبيق، الافتراضات، وحدود الدقة")
    st.markdown("#### تصنيف المعلومات في البرنامج")
    st.markdown(" ".join(common.badge(k) for k in INFO_KINDS), unsafe_allow_html=True)
    st.markdown("- **بيانات تجريبية حقيقية:** لا يتضمن البرنامج أي قياسات مخبرية حقيقية؛ يمكن للمستخدم رفع بياناته الخاصة في صفحة الذكاء الاصطناعي.\n"
                "- **القيم المنشورة:** نطاقات خواص الألياف والمواد الخام (data/literature_data.csv و data/material_data.csv) مع مراجعها.\n"
                "- **نتائج المحاكي:** كل الأرقام المحسوبة من النماذج أدناه.")
    st.markdown("#### النماذج")
    for m in MODELS:
        with st.expander(f"{m['name']}"):
            st.markdown(common.badge(m["kind"]), unsafe_allow_html=True)
            st.latex(m["latex"])
            st.markdown(f"**الرموز:** {m['symbols']}\n\n**الوحدات:** {m['units']}\n\n**نطاق التطبيق:** {m['range']}\n\n"
                        f"**الافتراضات:** {m['assumptions']}\n\n**حدود الدقة:** {m['limits']}\n\n"
                        f"**المصدر:** {SOURCES.get(m['source'], m['source'])}")
    st.markdown("#### حدود المحاكاة")
    for l in LIMITATIONS:
        st.markdown("- " + l)
    st.markdown("#### المصادر")
    for k, v in SOURCES.items():
        st.markdown(f"**[{k}]** {v}")
    st.caption("يُنصح بمراجعة المصادر الأصلية قبل الاقتباس في التقرير الجامعي.")
