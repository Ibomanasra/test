"""FiberAI Intelligence Engine."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from ai import explainability as X
from ai.model_evaluation import metrics_table, parity_frame
from ai.model_training import (FEATURE_LABELS, FEATURES, MODEL_PATH, TARGET_LABELS, TARGETS, dataset_from_results,
                               features_from_result, generate_synthetic_dataset, load_bundle, save_bundle, train_models)
from ai.prediction import predict
from core.constants import SYNTHETIC_DISCLAIMER
from core.simulation_engine import run_simulation
from database.experiments import list_experiments
from ui import common
from visualization import charts


@st.cache_resource(show_spinner=False)
def _cached_bundle(mtime: float):
    return load_bundle()


def _mtime() -> float:
    return MODEL_PATH.stat().st_mtime if MODEL_PATH.exists() else 0.0


@st.cache_data(show_spinner=False)
def _perm(mtime: float, target: str):
    return X.permutation_importance_target(get_bundle(), target)


@st.cache_data(show_spinner=False)
def _explain(mtime: float, target: str):
    return X.explain_text(get_bundle(), target)


@st.cache_data(show_spinner=False)
def _patterns(mtime: float, k: int):
    return X.find_patterns(get_bundle(), k)


def get_bundle():
    if not MODEL_PATH.exists():
        return None
    return _cached_bundle(MODEL_PATH.stat().st_mtime)


def render():
    common.hero("🤖 FiberAI Intelligence Engine", "تدريب، تقييم، تنبؤ، تفسير، واكتشاف الأنماط – مع عرض حدود التوقعات")
    st.warning("⚠️ " + SYNTHETIC_DISCLAIMER + " النموذج يتعلم سلوك المحاكي نفسه؛ توقعاته ليست نتائج علمية مؤكدة.")
    t = st.tabs(["🏋️ التدريب والتقييم", "🔮 التنبؤ", "🧠 التفسير وأهمية المتغيرات", "🧩 العلاقات والأنماط"])
    bundle = get_bundle()

    with t[0]:
        c1, c2, c3 = st.columns(3)
        src = c1.radio("مصدر البيانات", ["بيانات اصطناعية من المحاكي", "التجارب المحفوظة", "ملف CSV (بيانات حقيقية)"], key="ai_src")
        n = c2.slider("عدد العينات الاصطناعية", 200, 3000, 1200, 100, key="ai_n")
        test = c3.slider("نسبة بيانات الاختبار", 0.1, 0.5, 0.25, 0.05, key="ai_test")
        n_est = c3.slider("عدد الأشجار", 50, 400, 200, 50, key="ai_trees")
        upl = None
        if src.startswith("ملف"):
            upl = st.file_uploader("ملف CSV بالأعمدة: " + ", ".join(FEATURES + TARGETS), type="csv", key="ai_csv")
        if st.button("🚀 تدريب النموذج", type="primary"):
            try:
                with st.spinner("جارٍ تجهيز البيانات والتدريب..."):
                    if src.startswith("بيانات"):
                        df, kind = generate_synthetic_dataset(n=n), "synthetic"
                    elif src.startswith("التجارب"):
                        exps = [e for e in list_experiments() if e.get("results")]
                        results = []
                        for e in exps:
                            try:
                                results.append(run_simulation(e["params"], with_profiles=False))
                            except Exception:  # تجربة بمعاملات لم تعد صالحة
                                pass
                        df, kind = dataset_from_results(results), "simulation"
                    else:
                        if upl is None:
                            raise ValueError("ارفع ملف CSV أولاً.")
                        df, kind = pd.read_csv(upl), "real"
                    b = train_models(df, test_size=test, n_estimators=n_est, data_kind=kind)
                    save_bundle(b)
                    _cached_bundle.clear()
                st.success(f"تم التدريب على {b['meta']['n_rows']} صفاً وحفظ النموذج في {MODEL_PATH.name}.")
                bundle = get_bundle()
            except ValueError as e:
                st.error("⛔ " + str(e))
        if bundle is None:
            st.info("لا يوجد نموذج محفوظ. اضغط «تدريب النموذج».")
        else:
            meta = bundle["meta"]
            st.markdown(f"**النموذج الحالي:** دُرّب في {meta['trained_at']} على {meta['n_rows']} صفاً "
                        f"(نوع البيانات: {dict(synthetic='اصطناعية', simulation='تجارب محاكاة محفوظة', real='مقدمة من المستخدم')[meta['data_kind']]})، "
                        f"تقسيم {int((1-meta['test_size'])*100)}/{int(meta['test_size']*100)} تدريب/اختبار.")
            common.show_badges("synthetic" if meta["data_kind"] != "real" else "experimental", "ai")
            mt = metrics_table(bundle, TARGET_LABELS)
            st.dataframe(mt.style.format({"R²": "{:.3f}", "MAE": "{:.4g}", "RMSE": "{:.4g}"}), hide_index=True, width="stretch")
            if bundle["metrics"].get("classification"):
                cl = bundle["metrics"]["classification"]
                st.metric("دقة مصنّف الاستقرار (Random Forest Classifier)", f"{cl['accuracy']*100:.1f} %")
                cm = pd.DataFrame(cl["confusion"], index=[f"حقيقي: {c}" for c in cl["classes"]], columns=[f"متوقع: {c}" for c in cl["classes"]])
                st.dataframe(cm, width="stretch")
            tgt = st.selectbox("مقارنة المتوقع بالمرجعي للخاصية", TARGETS, format_func=lambda k: TARGET_LABELS[k], key="ai_par")
            st.plotly_chart(charts.parity(parity_frame(bundle, tgt), f"المتوقع مقابل المرجعي – {TARGET_LABELS[tgt]} (بيانات الاختبار)"), width="stretch")

    if bundle is None:
        for tab in t[1:]:
            with tab:
                st.info("درّب النموذج أولاً من تبويب «التدريب والتقييم».")
        return

    with t[1]:
        res, errs = common.simulate()
        if errs:
            common.show_errors(errs)
        else:
            feats = features_from_result(res)
            st.markdown("المدخلات مأخوذة من الإعدادات الحالية في لوحة التجارب، ويمكن تعديلها هنا للتنبؤ فقط:")
            cols = st.columns(4)
            edited = {}
            for i, f in enumerate(FEATURES):
                if f == "process_cupro":
                    edited[f] = float(cols[i % 4].selectbox(FEATURE_LABELS[f], [0.0, 1.0], index=int(feats[f]),
                                                             format_func=lambda v: "كوبرو" if v else "فسكوز", key=f"ai_in_{f}"))
                else:
                    edited[f] = cols[i % 4].number_input(FEATURE_LABELS[f], value=float(feats[f]), format="%.4g", key=f"ai_in_{f}")
            if st.button("↺ استعادة القيم من المحاكاة الحالية"):
                for f in FEATURES:
                    st.session_state.pop(f"ai_in_{f}", None)
                st.rerun()
            pr = predict(bundle, edited)
            if pr["out_of_range"]:
                st.error("⚠️ التوقع غير موثوق: بعض المدخلات خارج نطاق بيانات التدريب:\n\n- " + "\n- ".join(pr["out_of_range"]))
            common.show_badges("ai", "simulated")
            rows = []
            same = all(abs(edited[f] - feats[f]) < 1e-9 for f in FEATURES)
            for tname, v in pr["targets"].items():
                rows.append({"الخاصية": TARGET_LABELS[tname], "توقع الغابة العشوائية": v["mean"], "نطاق 5–95% بين الأشجار": f"{v['p5']:.3g} – {v['p95']:.3g}",
                             "الانحدار الخطي": pr["linear"][tname],
                             "قيمة المحاكي الفيزيائي": res["fiber"][tname] if same else None})
            st.dataframe(pd.DataFrame(rows).round(4), hide_index=True, width="stretch")
            if "stability" in pr:
                st.markdown(f"**تصنيف الاستقرار المتوقع:** {pr['stability_label']} · المحاكي: {res['stability']['label']}" if same
                            else f"**تصنيف الاستقرار المتوقع:** {pr['stability_label']}")
                st.plotly_chart(charts.bar_h(list(pr["stability"].keys()), list(pr["stability"].values()), "احتمالات فئات الاستقرار", height=220), width="stretch")
            st.session_state.ai_last_pred = pr
            st.caption("نطاق 5–95% يعكس تشتت أشجار الغابة وليس فاصل ثقة إحصائياً صارماً.")
            st.markdown("##### الحساسية المحلية (تغيير ±10% لكل متغير)")
            st.dataframe(X.local_sensitivity(bundle, edited).round(2), hide_index=True, width="stretch")
            st.caption("القيم: نسبة التغير المئوية في الخاصية لكل تغير 10% في المتغير.")

    with t[2]:
        imp = X.impurity_importance(bundle)
        st.plotly_chart(charts.bar_h(imp["المتغير"], imp["الأهمية"], "أهمية المتغيرات (Impurity – لكل المخرجات)", height=420), width="stretch")
        tgt = st.selectbox("الخاصية", TARGETS, format_func=lambda k: TARGET_LABELS[k], key="ai_imp_t")
        perm = _perm(_mtime(), tgt)
        st.plotly_chart(charts.bar_h(perm["المتغير"], perm["الانخفاض في R²"], f"أهمية التبديل (Permutation) – {TARGET_LABELS[tgt]}", color="#7c3aed", height=420), width="stretch")
        feat = st.selectbox("الاعتماد الجزئي على المتغير", [f for f in FEATURES if f != "process_cupro"], format_func=lambda k: FEATURE_LABELS[k], key="ai_pdp")
        pdp = X.partial_dependence(bundle, feat, tgt)
        st.plotly_chart(charts.lines(pdp, pdp.columns[0], [pdp.columns[1]], "الاعتماد الجزئي (Partial Dependence)"), width="stretch")
        st.markdown("##### 🗣️ التفسير")
        txt = _explain(_mtime(), tgt)
        st.session_state.ai_last_text = txt
        st.markdown(txt.replace("\n", "  \n"))

    with t[3]:
        method = st.radio("نوع الارتباط", ["spearman", "pearson"], horizontal=True, format_func=lambda m: {"spearman": "سبيرمان (رتبي)", "pearson": "بيرسون (خطي)"}[m], key="ai_corr")
        st.plotly_chart(charts.heatmap(X.correlations(bundle, method), "مصفوفة الارتباط بين المتغيرات والخواص"), width="stretch")
        k = st.slider("عدد الأنماط (K-Means)", 2, 6, 3, key="ai_k")
        st.markdown("**أنماط التشغيل المكتشفة (متوسط كل نمط):**")
        st.dataframe(_patterns(_mtime(), k).round(3).T, width="stretch")
        st.caption("الارتباط لا يعني السببية. الأنماط مجموعات إحصائية من بيانات اصطناعية.")
