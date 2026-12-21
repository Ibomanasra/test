"""مقارنة التجارب."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core.interpretation import compare_text
from core.simulation_engine import summarize
from core.validation import CHOICES, SPEC_BY_KEY
from database.experiments import list_experiments, save_experiment
from ui import common
from visualization import charts

KEY_RESULTS = ["اللزوجة η0 (Pa·s)", "فرق الضغط عبر الفوهة (bar)", "معدل التدفق لكل ثقب (mL/min)", "الكثافة الطولية (dtex)",
               "قطر الليف الجاف (µm)", "معامل التوجه (Hermans)", "المتانة (cN/dtex)", "الاستطالة عند القطع (%)", "مؤشر الاستقرار"]


def render():
    common.hero("📊 مقارنة التجارب", "قارن تجربتين أو أكثر: المدخلات، النتائج، الفروق، الرسوم، والتفسير")
    exps = list_experiments()
    with st.expander("➕ إنشاء تجربتين سريعتين للمقارنة من الإعدادات الحالية"):
        st.caption("تُحفظ تجربة بالإعدادات الحالية وأخرى بتعديل متغير واحد.")
        from core.validation import PARAM_SPECS
        p = st.session_state.params
        keys = [s.key for s in PARAM_SPECS if p["process"] in s.processes]
        k = st.selectbox("المتغير المعدّل", keys, format_func=lambda x: SPEC_BY_KEY[x].label, key="cmp_k")
        s = SPEC_BY_KEY[k]
        v2 = st.number_input(f"القيمة الجديدة [{s.unit}]", float(s.hard_min), float(s.hard_max), float(p[k]), key="cmp_v")
        if st.button("إنشاء وحفظ التجربتين"):
            r1, e1 = common.simulate(p)
            q = dict(p)
            q[k] = v2
            r2, e2 = common.simulate(q)
            if e1 or e2:
                common.show_errors(e1 + e2)
            else:
                save_experiment(f"أساس ({s.label} = {p[k]:g})", r1, summarize(r1))
                save_experiment(f"معدّل ({s.label} = {v2:g})", r2, summarize(r2))
                st.success("تم الحفظ.")
                st.rerun()
    if len(exps) < 2:
        st.info("تحتاج تجربتين محفوظتين على الأقل. احفظ تجارب من «لوحة التجارب التفاعلية» أو استخدم الإنشاء السريع أعلاه.")
        return
    opts = {e["id"]: f"#{e['id']} – {e['name']} ({CHOICES['process'][e['process']].split(' ')[0]})" for e in exps}
    sel = st.multiselect("اختر التجارب", list(opts), default=list(opts)[:2], format_func=lambda i: opts[i], key="cmp_sel")
    if not st.button("⚖️ مقارنة التجارب", type="primary") and not st.session_state.get("cmp_done"):
        return
    st.session_state.cmp_done = True
    chosen = [e for e in exps if e["id"] in sel]
    if len(chosen) < 2:
        st.warning("اختر تجربتين على الأقل.")
        return
    names = [f"#{e['id']} {e['name']}" for e in chosen]
    # المدخلات
    st.markdown("### 1. المتغيرات المدخلة")
    keys = sorted({k for e in chosen for k in e["params"]} & set(SPEC_BY_KEY), key=lambda k: list(SPEC_BY_KEY).index(k))
    rows = []
    for k in keys:
        vals = [e["params"].get(k) for e in chosen]
        if len({round(float(v), 9) for v in vals if v is not None}) > 1:
            rows.append({"المتغير": SPEC_BY_KEY[k].label, "الوحدة": SPEC_BY_KEY[k].unit, **dict(zip(names, vals))})
    rows.insert(0, {"المتغير": "الطريقة", "الوحدة": "", **{n: CHOICES["process"][e["process"]] for n, e in zip(names, chosen)}})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    st.caption("تُعرض فقط المتغيرات المختلفة بين التجارب.")
    # النتائج
    st.markdown("### 2. النتائج المحسوبة والفروق")
    common.show_badges("simulated")
    base = chosen[0]["summary"]
    rows = []
    for k in KEY_RESULTS:
        row = {"النتيجة": k}
        for n, e in zip(names, chosen):
            row[n] = e["summary"].get(k)
        for n, e in zip(names[1:], chosen[1:]):
            a, b = base.get(k), e["summary"].get(k)
            row[f"الفرق % ({n} مقابل الأولى)"] = (b - a) / abs(a) * 100 if a not in (None, 0) and b is not None else None
        rows.append(row)
    dfr = pd.DataFrame(rows)
    st.dataframe(dfr.style.format(precision=4), hide_index=True, width="stretch")
    st.markdown("### 3. الرسوم البيانية")
    fig = charts.go.Figure()
    for n, e in zip(names, chosen):
        vals = [e["summary"].get(k, 0) / max(abs(base.get(k, 1) or 1), 1e-12) for k in KEY_RESULTS]
        fig.add_trace(charts.go.Bar(name=n, x=KEY_RESULTS, y=vals))
    fig.update_yaxes(title="القيمة نسبةً إلى التجربة الأولى")
    st.plotly_chart(charts.style(fig, "مقارنة النتائج (مطبّعة على التجربة الأولى)", 440), width="stretch")
    st.markdown("### 4. التفسير العلمي")
    for line in compare_text(names, [e["summary"] for e in chosen]):
        st.markdown("- " + line)
