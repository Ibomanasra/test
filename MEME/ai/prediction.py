"""التنبؤ بخواص الألياف مع تقدير عدم اليقين والتحقق من نطاق بيانات التدريب."""
from __future__ import annotations

import numpy as np

from .model_training import FEATURE_LABELS, FEATURES, TARGETS


def predict(bundle: dict, feats: dict) -> dict:
    missing = [f for f in FEATURES if f not in feats]
    if missing:
        raise ValueError("مدخلات ناقصة للتنبؤ: " + "، ".join(missing))
    x = np.array([[float(feats[f]) for f in FEATURES]])
    rf = bundle["rf"]
    per_tree = np.stack([est.predict(x)[0] for est in rf.estimators_])   # (trees, targets)
    mean = per_tree.mean(axis=0)
    lo = np.percentile(per_tree, 5, axis=0)
    hi = np.percentile(per_tree, 95, axis=0)
    out_of_range = []
    for f in FEATURES:
        a, b = bundle["ranges"][f]
        if not (a <= feats[f] <= b):
            out_of_range.append(f"{FEATURE_LABELS[f]} = {feats[f]:.4g} خارج نطاق التدريب [{a:.4g} – {b:.4g}]")
    res = {"targets": {t: {"mean": float(mean[i]), "p5": float(lo[i]), "p95": float(hi[i])} for i, t in enumerate(TARGETS)},
           "linear": {t: float(v) for t, v in zip(TARGETS, bundle["linear"].predict(x)[0])},
           "out_of_range": out_of_range, "reliable": not out_of_range}
    if bundle.get("clf") is not None:
        proba = bundle["clf"].predict_proba(x)[0]
        res["stability"] = {c: float(p) for c, p in zip(bundle["clf"].classes_, proba)}
        res["stability_label"] = str(bundle["clf"].classes_[int(np.argmax(proba))])
    return res
