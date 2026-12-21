"""مقارنة المواد والألياف بالنطاقات المنشورة."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from processes.material_properties import SOURCES, load_fibers
from ui import common
from visualization import charts

QUAL = pd.DataFrame([
    ("الفسكوز", "سليلوز متجدد (سليلوز II)", "زانثاتة + غزل رطب في حمام حمضي", "لب الخشب المذاب", "ناعم، لامع أو مطفأ، انسدال جيد",
     "ملابس، بطانات، منسوجات منزلية، ألياف غير منسوجة", "مصدر متجدد وقابل للتحلل الحيوي؛ استخدام CS₂ وانبعاثات الكبريت تتطلب استرجاعاً ومعالجة"),
    ("الكوبرو", "سليلوز متجدد (سليلوز II)", "إذابة في النحاس والأمونيا + غزل مع الشد", "زغب القطن", "ناعم جداً، حريري، شعيرات دقيقة",
     "بطانات فاخرة، ملابس خفيفة", "قابل للتحلل؛ يتطلب استرجاع النحاس والأمونيا لمنع التلوث"),
    ("القطن", "سليلوز طبيعي (سليلوز I)", "حصاد وحلج وغزل ميكانيكي", "نبات القطن", "طبيعي، مريح، أقل لمعاناً",
     "ملابس، مناشف، منسوجات طبية", "استهلاك كبير للماء والمبيدات في الزراعة التقليدية؛ قابل للتحلل"),
    ("الحرير الطبيعي", "بروتين (فيبروين + سيريسين)", "تربية دودة القز وحلّ الشرانق", "دودة القز Bombyx mori", "ناعم جداً ولامع، ملمس دافئ",
     "ملابس فاخرة، خيوط جراحية", "طبيعي قابل للتحلل؛ إنتاج كثيف العمالة"),
    ("أسيتات السليلوز", "مشتق: إستر أسيتات السليلوز (ليس سليلوزاً متجدداً)", "أسترة + غزل جاف من الأسيتون", "لب الخشب أو زغب القطن",
     "لامع، ملمس حريري، أقل امتصاصاً", "بطانات، فلاتر السجائر، أقمشة السهرة", "تحلله الحيوي أبطأ من السليلوز؛ يتطلب استرجاع المذيب"),
], columns=["الليف", "التركيب الكيميائي", "طريقة التصنيع", "المادة الخام", "الملمس", "التطبيقات", "الجوانب البيئية"])


def render():
    common.hero("⚖️ مقارنة المواد والألياف", "الفسكوز · الكوبرو · القطن · الحرير الطبيعي · أسيتات السليلوز – بنطاقات منشورة لا بأرقام مفردة")
    st.markdown("#### المقارنة النوعية")
    common.show_badges("fact")
    st.dataframe(QUAL, hide_index=True, width="stretch")
    df = load_fibers()
    st.markdown("#### المقارنة الكمية (نطاقات منشورة)")
    common.show_badges("published")
    st.caption("القيم نطاقات تقريبية من المصادر المذكورة؛ تختلف بحسب النوع والمصنّع وظروف القياس (20 °C، 65 % رطوبة نسبية).")
    piv = df.assign(النطاق=df.apply(lambda r: f"{r['min']:g} – {r['max']:g} {r['unit']}", axis=1)).pivot(
        index="property_ar", columns="fiber_ar", values="النطاق")
    st.dataframe(piv, width="stretch")
    res, errs = common.simulate()
    sim_map = {}
    if not errs:
        sim_map = {"tenacity": res["fiber"]["tenacity"], "elongation": res["fiber"]["elongation"], "regain": res["fiber"]["regain"]}
        st.caption(f"الخط الأحمر المتقطع: قيمة المحاكاة الحالية ({'الفسكوز' if res['process']=='viscose' else 'الكوبرو'}).")
    for prop, title in (("tenacity", "المتانة الجافة"), ("elongation", "الاستطالة الجافة"), ("density", "الكثافة"),
                        ("regain", "استعادة الرطوبة"), ("wet_ratio", "نسبة المتانة الرطبة إلى الجافة")):
        st.plotly_chart(charts.range_chart(df, prop, title, sim_map.get(prop)), width="stretch")
    # مخطط راداري بمنتصف النطاقات مطبّعاً
    props = ["tenacity", "elongation", "density", "regain", "wet_ratio"]
    labels = ["المتانة", "الاستطالة", "الكثافة", "استعادة الرطوبة", "المتانة الرطبة"]
    mid = df.assign(mid=(df["min"] + df["max"]) / 2).pivot(index="fiber_ar", columns="property_key", values="mid")[props]
    norm = mid / mid.max()
    st.plotly_chart(charts.radar(labels, {f: list(norm.loc[f].values) for f in norm.index},
                                 "مقارنة رادارية (منتصف النطاق مطبّعاً على الأعلى)"), width="stretch")
    with st.expander("📖 المصادر"):
        for k in sorted({s for v in df["source"] for s in v.split(";")}):
            st.markdown(f"**[{k}]** {SOURCES[k]}")
