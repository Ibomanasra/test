"""تقييم نماذج الذكاء الاصطناعي: R² و MAE و RMSE ومقارنة المتوقع بالمرجعي."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import (accuracy_score, confusion_matrix, mean_absolute_error, mean_squared_error,
                             r2_score)


def evaluate_bundle(b: dict) -> dict:
    X, Y, te = b["X"], b["Y"], b["test_idx"]
    out = {"regression": {}, "classification": None}
    pred_rf = b["rf"].predict(X[te])
    pred_lin = b["linear"].predict(X[te])
    for j, t in enumerate(b["targets"]):
        y = Y[te, j]
        out["regression"][t] = {
            "rf": {"r2": float(r2_score(y, pred_rf[:, j])), "mae": float(mean_absolute_error(y, pred_rf[:, j])),
                   "rmse": float(np.sqrt(mean_squared_error(y, pred_rf[:, j])))},
            "linear": {"r2": float(r2_score(y, pred_lin[:, j])), "mae": float(mean_absolute_error(y, pred_lin[:, j])),
                       "rmse": float(np.sqrt(mean_squared_error(y, pred_lin[:, j])))},
        }
    if b.get("clf") is not None and b.get("labels") is not None:
        yl = b["labels"][te]
        pl = b["clf"].predict(X[te])
        classes = list(b["clf"].classes_)
        out["classification"] = {"accuracy": float(accuracy_score(yl, pl)), "classes": classes,
                                 "confusion": confusion_matrix(yl, pl, labels=classes).tolist()}
    return out


def parity_frame(b: dict, target: str) -> pd.DataFrame:
    j = b["targets"].index(target)
    te = b["test_idx"]
    return pd.DataFrame({
        "القيمة المرجعية": b["Y"][te, j],
        "توقع الغابة العشوائية": b["rf"].predict(b["X"][te])[:, j],
        "توقع الانحدار الخطي": b["linear"].predict(b["X"][te])[:, j],
    })


def metrics_table(b: dict, target_labels: dict) -> pd.DataFrame:
    rows = []
    for t, m in b["metrics"]["regression"].items():
        for model, name in (("rf", "الغابة العشوائية (Random Forest)"), ("linear", "الانحدار الخطي (Linear)")):
            rows.append({"الخاصية": target_labels.get(t, t), "النموذج": name, "R²": m[model]["r2"],
                         "MAE": m[model]["mae"], "RMSE": m[model]["rmse"]})
    return pd.DataFrame(rows)
