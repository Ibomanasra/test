"""إدارة قاعدة التجارب: فتح، تعديل نسخة، إعادة تسمية، حذف، تصدير."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.validation import CHOICES
from database.experiments import delete_experiment, get_experiment, list_experiments, rename_experiment
from reports.data_export import experiment_sheets, to_csv_bytes, to_excel_bytes
from ui import common


def render():
    common.hero("💾 قاعدة التجارب (SQLite)", "حفظ، فتح، تعديل نسخة، حذف، ومقارنة وتصدير التجارب")
    exps = list_experiments()
    if not exps:
        st.info("لا توجد تجارب محفوظة. احفظ تجربة من «لوحة التجارب التفاعلية» أو «المحاكاة الديناميكية».")
        return
    df = pd.DataFrame([{"الرقم": e["id"], "الاسم": e["name"], "التاريخ": e["created_at"].replace("T", " "),
                        "الطريقة": CHOICES["process"][e["process"]], "النوع": "ديناميكية" if e["kind"] == "dynamic" else "مستقرة",
                        "المتانة": e["summary"].get("المتانة (cN/dtex)"), "dtex": e["summary"].get("الكثافة الطولية (dtex)"),
                        "الاستقرار": e["summary"].get("مؤشر الاستقرار"), "ملاحظات": e.get("notes", "")} for e in exps])
    st.dataframe(df.style.format({"المتانة": "{:.3f}", "dtex": "{:.3f}", "الاستقرار": "{:.0f}"}), hide_index=True, width="stretch")
    st.download_button("⬇️ تصدير جدول كل التجارب (CSV)", to_csv_bytes(df), "fiberai_experiments.csv", "text/csv")
    ids = [e["id"] for e in exps]
    eid = st.selectbox("اختر تجربة", ids, format_func=lambda i: f"#{i} – {next(e['name'] for e in exps if e['id'] == i)}", key="db_sel")
    e = get_experiment(eid)
    c = st.columns(4)
    if c[0].button("📂 فتح في لوحة التجارب", width="stretch"):
        common.set_params(e["params"])
        st.session_state.last_name = e["name"]
        st.success("تم تحميل المتغيرات. انتقل إلى «لوحة التجارب التفاعلية».")
    if c[1].button("✏️ تعديل نسخة", width="stretch"):
        common.set_params(e["params"])
        st.session_state.last_name = e["name"] + " (نسخة معدّلة)"
        st.success("تم تحميل نسخة من المتغيرات باسم جديد؛ عدّلها في «لوحة التجارب» ثم احفظها كتجربة جديدة (الأصل لا يتغير).")
    with c[2].popover("🏷 إعادة تسمية", width="stretch"):
        nn = st.text_input("الاسم الجديد", e["name"], key="db_rn")
        nt = st.text_area("الملاحظات", e.get("notes", ""), key="db_nt")
        if st.button("حفظ", key="db_rn_ok"):
            try:
                rename_experiment(eid, nn, nt)
                st.rerun()
            except ValueError as ex:
                st.error(str(ex))
    with c[3].popover("🗑 حذف", width="stretch"):
        st.warning(f"هل تريد حذف التجربة #{eid} نهائياً؟")
        if st.button("تأكيد الحذف", type="primary", key="db_del"):
            delete_experiment(eid)
            st.rerun()
    st.markdown(f"#### تفاصيل التجربة #{eid}")
    a, b = st.columns(2)
    a.dataframe(pd.DataFrame({"النتيجة": list(e["summary"]), "القيمة": list(e["summary"].values())}), hide_index=True, width="stretch", height=420)
    from reports.data_export import params_frame
    b.dataframe(params_frame(e["params"]), hide_index=True, width="stretch", height=420)
    if e["kind"] == "dynamic" and e.get("analysis", {}).get("history"):
        st.markdown("##### السجل الزمني المحفوظ")
        st.dataframe(pd.DataFrame(e["analysis"]["history"]), width="stretch", height=240)
    res_like = e["results"]
    sheets = experiment_sheets(e["name"], res_like, e["summary"])
    x1, x2 = st.columns(2)
    x1.download_button("⬇️ تصدير التجربة (Excel)", to_excel_bytes(sheets), f"experiment_{eid}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    x2.download_button("⬇️ تصدير النتائج (CSV)", to_csv_bytes(sheets["النتائج"]), f"experiment_{eid}.csv", "text/csv", width="stretch")
