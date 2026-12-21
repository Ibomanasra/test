"""الصفحة الرئيسية ولوحة التحكم."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ai.model_training import MODEL_PATH, load_bundle
from core.validation import CHOICES
from database.experiments import count_experiments, list_experiments
from ui import common
from visualization.animations import process_flow_html

PIPELINE = ["المادة الخام", "المعالجة الكيميائية", "تحضير محلول السليلوز", "التحكم في الخصائص الفيزيائية",
            "الغزل", "الترسيب وإعادة التكوين", "غسل الألياف ومعالجتها", "الألياف النهائية"]


def render():
    common.hero("MEME – مستقبل محاكاة علوم الألياف والبوليمرات",
                "المحاكي الذكي لتصنيع وتحليل ألياف الحرير الصناعي من السليلوز · مشروع جامعي في كيمياء البوليمرات (Polymerchemie)",
                logo=True)

    # مركز التحكم: مؤشرات محسوبة للتجربة الحالية + بوابات المختبر
    res, errs = common.simulate()
    if res:
        proc = CHOICES["process"][res["process"]]
        st.markdown(f"#### 🛰️ مركز التحكم – التجربة الحالية: {proc}")
        k = st.columns(5)
        k[0].metric("اللزوجة η₀ (Pa·s)", f"{res['solution']['eta0']:.3g}")
        k[1].metric("فرق الضغط عبر الفوهة (bar)", f"{res['flow']['dp_capillary'] / 1e5:.3f}")
        k[2].metric("الكثافة الطولية (dtex)", f"{res['fiber']['dtex']:.2f}")
        k[3].metric("المتانة (cN/dtex)", f"{res['fiber']['tenacity']:.2f}")
        k[4].metric("مؤشر الاستقرار", f"{res['stability']['score']:.0f}", res["stability"]["label"], delta_color="off")
        st.caption("قيم محسوبة من نماذج MEME للمتغيرات الحالية – غيّرها من «لوحة التجارب التفاعلية».")
    g = st.columns(3)
    with g[0]:
        common.card("🧪 المختبر ثلاثي الأبعاد", "مختبر افتراضي تفاعلي: أوعية وأنابيب ومضخات وصمامات ورأس غزل وحمام تجديد ومجهر – "
                    "11 مرحلة للفسكوز و8 للكوبرو، على المستويات العياني والمجهري والجزيئي.")
        common.nav_to("lab3d", "ادخل المختبر", "🧪")
    with g[1]:
        common.card("🚀 التجربة الحية", "تشغيل سينمائي للمراحل الست مع عدادات بأسلوب لوحة القيادة تتبع القيم المحسوبة.")
        common.nav_to("live", "شاهد التجربة", "🚀")
    with g[2]:
        common.card("🎛️ لوحة التجارب", "تحكم كامل بكل المتغيرات، قوالب جاهزة، حفظ ومقارنة وتصدير التجارب.")
        common.nav_to("lab", "افتح اللوحة", "🎛️")

    c1, c2 = st.columns(2)
    with c1:
        common.card("ما هو الحرير الصناعي؟ (Rayon / Artificial Silk)",
                    "ألياف من <b>السليلوز المتجدد</b> (Regenerated Cellulose) تُصنع بإذابة السليلوز الطبيعي أو تحويله "
                    "إلى مشتق قابل للذوبان، ثم غزله عبر فوهة دقيقة وإعادة ترسيبه على شكل خيوط. سُمي «حريراً صناعياً» "
                    "لأنه صُمم ليحاكي لمعان الحرير الطبيعي ونعومته، لكنه كيميائياً سليلوز وليس بروتيناً.")
    with c2:
        common.card("ما هو السليلوز؟ (Cellulose)",
                    "أكثر البوليمرات الطبيعية وفرة: سلسلة خطية من وحدات <b>β-D-غلوكوز</b> مرتبطة بروابط "
                    "<b>غليكوسيدية β-1,4</b>، صيغتها العامة (C₆H₁₀O₅)ₙ. تكوّن مجموعاتها الهيدروكسيلية شبكة روابط "
                    "هيدروجينية تمنح الألياف قوتها وتجعل السليلوز غير ذائب في الماء والمذيبات الشائعة.")

    st.subheader("🎯 أهداف المحاكاة")
    st.markdown(
        "- فهم تحويل السليلوز إلى ألياف بطريقتي **الفسكوز** و**الكوبرو** كلٌّ على حدة.\n"
        "- ربط المتغيرات الكيميائية (درجة البلمرة، قيمة γ) بالفيزيائية (اللزوجة، الضغط، التدفق) وبخواص الليف.\n"
        "- تجربة تغيير **الحرارة والضغط والتركيز وسرعة التدفق والسحب** ومشاهدة إعادة الحساب مباشرة.\n"
        "- تحليل البيانات بالذكاء الاصطناعي مع عرض حدود التوقعات بصدق.")

    st.subheader("🏭 مسار التصنيع")
    common.html(process_flow_html(PIPELINE, height=140), 150)

    st.subheader("📊 لوحة الحالة")
    stats = count_experiments()
    bundle = load_bundle()
    m = st.columns(4)
    m[0].metric("التجارب المحفوظة", stats["total"])
    m[1].metric("تجارب الفسكوز", stats["viscose"])
    m[2].metric("تجارب الكوبرو", stats["cupro"])
    if bundle:
        r2 = bundle["metrics"]["regression"]["tenacity"]["rf"]["r2"]
        m[3].metric("نموذج الذكاء الاصطناعي", "مُدرَّب ✅", f"R² المتانة = {r2:.2f}")
    else:
        m[3].metric("نموذج الذكاء الاصطناعي", "غير مُدرَّب", "درّبه من صفحة الذكاء")

    c1, c2 = st.columns([3, 2])
    with c1:
        st.markdown("#### 🕘 آخر التجارب المحفوظة")
        exps = list_experiments()[:6]
        if exps:
            st.dataframe(pd.DataFrame([{
                "الرقم": e["id"], "الاسم": e["name"], "التاريخ": e["created_at"].replace("T", " "),
                "الطريقة": CHOICES["process"].get(e["process"], e["process"]),
                "المتانة (cN/dtex)": round(e["summary"].get("المتانة (cN/dtex)", float("nan")), 3),
                "الاستقرار": round(e["summary"].get("مؤشر الاستقرار", float("nan")), 0)} for e in exps]),
                hide_index=True, width="stretch")
        else:
            st.info("لا توجد تجارب محفوظة بعد. ابدأ من «لوحة التجارب التفاعلية» واحفظ أول تجربة.")
    with c2:
        st.markdown("#### 🧭 طرق التصنيع المتاحة")
        st.markdown("- **الفسكوز (Viscose):** زانثاتة السليلوز بـ CS₂ ثم الغزل في حمام حمضي ملحي.\n"
                    "- **الكوبرو (Cupro):** إذابة السليلوز في كاشف شفايتزر (النحاس والأمونيا) ثم الغزل مع الشد.")
        st.markdown("#### ⚡ اختصارات")
        for key, label, icon in (("lab3d", "المختبر ثلاثي الأبعاد", "🧪"), ("live", "التجربة الحية", "🚀"), ("lab", "لوحة التجارب التفاعلية", "🎛️"), ("dynamic", "المحاكاة الديناميكية المباشرة", "⏱️"),
                                 ("viscose", "مراحل الفسكوز", "🧪"), ("cupro", "مراحل الكوبرو", "🔵"),
                                 ("ai", "محرك الذكاء الاصطناعي", "🤖"), ("present", "وضع العرض التقديمي", "🎤")):
            common.nav_to(key, label, icon)
    st.caption(f"ملف النموذج: {MODEL_PATH.name if MODEL_PATH.exists() else 'غير موجود'} · "
               "كل القيم في البرنامج نتائج نماذج مبسطة موثقة؛ انظر صفحة «الدقة العلمية والنماذج».")
