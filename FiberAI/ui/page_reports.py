"""التقارير والتصدير: PDF عربي، Excel، CSV."""
from __future__ import annotations

import streamlit as st

from core.simulation_engine import run_simulation, summarize
from core.validation import ValidationError
from database.experiments import list_experiments
from reports.data_export import experiment_sheets, to_csv_bytes, to_excel_bytes
from reports.pdf_export import build_report
from ui import common


def render():
    common.hero("📄 التقارير والتصدير", "تقرير PDF عربي من اليمين لليسار، وملفات Excel و CSV")
    src = st.radio("مصدر التقرير", ["الإعدادات الحالية", "تجربة محفوظة"], horizontal=True, key="rp_src")
    created = None
    if src == "الإعدادات الحالية":
        res, errs = common.simulate()
        if errs:
            common.show_errors(errs)
            return
        name = st.text_input("اسم التجربة في التقرير", st.session_state.get("last_name", "تجربة جديدة"), key="rp_name")
    else:
        exps = list_experiments()
        if not exps:
            st.info("لا توجد تجارب محفوظة.")
            return
        e = st.selectbox("التجربة", exps, format_func=lambda x: f"#{x['id']} – {x['name']}", key="rp_exp")
        try:
            res = run_simulation(e["params"])      # إعادة توليد المنحنيات من المعاملات المحفوظة
        except (ValidationError, ValueError) as ex:
            st.error(str(ex))
            return
        name, created = e["name"], e["created_at"].replace("T", " ")
    inc_ai = st.checkbox("إرفاق تحليل الذكاء الاصطناعي (من آخر استخدام لصفحة الذكاء)", value=True, key="rp_ai")
    ai_pred = st.session_state.get("ai_last_pred") if inc_ai else None
    ai_text = st.session_state.get("ai_last_text") if inc_ai else None
    if inc_ai and not (ai_pred or ai_text):
        st.caption("لم يُستخدم محرك الذكاء في هذه الجلسة بعد؛ سيُذكر ذلك في التقرير.")
    st.markdown("**محتوى التقرير:** اسم المشروع، اسم التجربة، التاريخ، نوع التصنيع، المتغيرات، المعادلات، النتائج، الرسوم، "
                "تحليل الذكاء الاصطناعي، التفسير العلمي، حدود النموذج، المصادر.")
    if st.button("🛠 إنشاء التقرير", type="primary"):
        with st.spinner("جارٍ إنشاء ملف PDF..."):
            st.session_state.rp_pdf = build_report(name, res, ai_text=ai_text, ai_pred=ai_pred, created=created)
            st.session_state.rp_pdf_name = name
    summ = summarize(res)
    sheets = experiment_sheets(name, res, summ)
    c = st.columns(3)
    if st.session_state.get("rp_pdf"):
        c[0].download_button("⬇️ تنزيل PDF", st.session_state.rp_pdf, "FiberAI_report.pdf", "application/pdf", width="stretch")
        st.success(f"تم إنشاء التقرير ({len(st.session_state.rp_pdf)/1024:.0f} KB) للتجربة «{st.session_state.rp_pdf_name}».")
    else:
        c[0].button("⬇️ تنزيل PDF", disabled=True, width="stretch", help="أنشئ التقرير أولاً")
    c[1].download_button("⬇️ Excel (كل الجداول)", to_excel_bytes(sheets), "FiberAI_experiment.xlsx",
                         "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    c[2].download_button("⬇️ CSV (النتائج)", to_csv_bytes(sheets["النتائج"]), "FiberAI_results.csv", "text/csv", width="stretch")
    with st.expander("معاينة الجداول"):
        for n, d in sheets.items():
            st.markdown(f"**{n}**")
            st.dataframe(d, hide_index=True, width="stretch", height=200)
