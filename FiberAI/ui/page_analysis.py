"""صفحة التحليل العلمي للنتائج."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core.interpretation import interpret
from core.model_docs import LIMITATIONS
from core.simulation_engine import summarize, sweep
from core.validation import PARAM_SPECS
from processes.material_properties import fiber_ranges
from ui import common
from visualization import charts


def render():
    common.hero("📈 تحليل النتائج", "النتائج النهائية، التغير الزمني، المقارنة بالقيم المرجعية، العوامل الأكثر تأثيراً، وحدود المحاكاة")
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    p = res["params"]
    summ = summarize(res)
    view = st.radio("طريقة العرض", ["جدول", "رسم بياني"], horizontal=True, key="an_view")
    st.markdown("### 1. النتائج النهائية")
    common.show_badges("simulated")
    if view == "جدول":
        st.dataframe(pd.DataFrame({"النتيجة": list(summ), "القيمة": list(summ.values())}).style.format({"القيمة": "{:.4g}"}),
                     hide_index=True, width="stretch")
    else:
        sel = ["المتانة (cN/dtex)", "الاستطالة عند القطع (%)", "الكثافة الطولية (dtex)", "قطر الليف الجاف (µm)", "استعادة الرطوبة (%)",
               "فرق الضغط عبر الفوهة (bar)", "اللزوجة η0 (Pa·s)"]
        st.plotly_chart(charts.bar_h(sel, [summ[k] for k in sel], "أهم النتائج", height=360), width="stretch")

    st.markdown("### 2. التغيرات خلال الزمن (على طول خط الغزل)")
    pr = res["profiles"]["formation"]
    df = pd.DataFrame({"الزمن (s)": pr["t"], "القطر (µm)": pr["diameter"] * 1e6, "درجة التخثر": pr["coagulation"],
                       "إعادة التكوين": pr["regeneration"], "السرعة (m/min)": pr["v"] * 60})
    if view == "جدول":
        st.dataframe(df.round(4), hide_index=True, width="stretch", height=260)
    else:
        st.plotly_chart(charts.multi_axis_time(df, "الزمن (s)", ["القطر (µm)", "درجة التخثر", "إعادة التكوين"], "التطور الزمني للخيط", 520), width="stretch")

    st.markdown("### 3. المقارنة مع القيم المرجعية المنشورة")
    common.show_badges("published", "simulated")
    rr = fiber_ranges().get(res["process"], {})
    rows = []
    for key, name, val in (("tenacity", "المتانة (cN/dtex)", res["fiber"]["tenacity"]), ("elongation", "الاستطالة (%)", res["fiber"]["elongation"]),
                           ("regain", "استعادة الرطوبة (%)", res["fiber"]["regain"])):
        lo, hi = rr.get(key, (np.nan, np.nan))
        rows.append({"الخاصية": name, "المحاكاة": val, "الحد الأدنى المنشور": lo, "الحد الأعلى المنشور": hi,
                     "الحكم": "ضمن النطاق ✅" if lo <= val <= hi else "خارج النطاق ⚠️"})
    st.dataframe(pd.DataFrame(rows).style.format(precision=3), hide_index=True, width="stretch")

    st.markdown("### 4. التفسير العلمي")
    for line in interpret(res, fiber_ranges()):
        st.markdown("- " + line)

    st.markdown("### 5. العوامل الأكثر تأثيراً (حساسية محلية ±10%)")
    target = st.selectbox("الخاصية", ["المتانة (cN/dtex)", "الكثافة الطولية (dtex)", "فرق الضغط عبر الفوهة (bar)", "مؤشر الاستقرار",
                                      "اللزوجة η0 (Pa·s)"], key="an_t")
    base = summ[target]
    rows = []
    for s in PARAM_SPECS:
        if p["process"] not in s.processes or s.key in ("n_holes",):
            continue
        if (s.key == "supply_pressure" and p["pressure_mode"] != "pressure") or (s.key == "flow_rate" and p["pressure_mode"] != "flow"):
            continue
        v = p[s.key]
        if v == 0:
            continue
        out = sweep(p, s.key, [v * 0.9, v * 1.1])
        if all(o["_ok"] for o in out):
            d = (out[1][target] - out[0][target]) / 2 / max(abs(base), 1e-12) * 100
            rows.append({"المتغير": s.label, "التأثير %": d})
    sens = pd.DataFrame(rows).assign(abs=lambda d: d["التأثير %"].abs()).sort_values("abs", ascending=False).head(10)
    st.plotly_chart(charts.bar_h(sens["المتغير"], sens["التأثير %"], f"تغير «{target}» (%) لكل تغير 10% في المتغير", height=420), width="stretch")
    st.markdown("### 6. حدود المحاكاة")
    for l in LIMITATIONS + res["warnings"]:
        st.markdown("- " + l)
