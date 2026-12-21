"""تفسير النماذج: أهمية المتغيرات، الاعتماد الجزئي، الحساسية المحلية، الارتباطات، الأنماط."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.inspection import permutation_importance
from sklearn.preprocessing import StandardScaler

from .model_training import FEATURE_LABELS, FEATURES, TARGET_LABELS, TARGETS


def impurity_importance(bundle: dict) -> pd.DataFrame:
    imp = bundle["rf"].feature_importances_
    return (pd.DataFrame({"المتغير": [FEATURE_LABELS[f] for f in FEATURES], "الأهمية": imp, "key": FEATURES})
            .sort_values("الأهمية", ascending=False).reset_index(drop=True))


def permutation_importance_target(bundle: dict, target: str, n_repeats: int = 5, seed: int = 0) -> pd.DataFrame:
    j = TARGETS.index(target)
    te = bundle["test_idx"]
    X, y = bundle["X"][te], bundle["Y"][te, j]

    class _Single:
        def __init__(self, rf):
            self.rf = rf

        def fit(self, *a):  # pragma: no cover - غير مستخدم
            return self

        def predict(self, Xq):
            return self.rf.predict(Xq)[:, j]

    from sklearn.metrics import r2_score
    r = permutation_importance(_Single(bundle["rf"]), X, y, n_repeats=n_repeats, random_state=seed,
                               scoring=lambda est, Xq, yq: r2_score(yq, est.predict(Xq)))
    return (pd.DataFrame({"المتغير": [FEATURE_LABELS[f] for f in FEATURES], "الانخفاض في R²": r.importances_mean,
                          "الانحراف": r.importances_std, "key": FEATURES})
            .sort_values("الانخفاض في R²", ascending=False).reset_index(drop=True))


def partial_dependence(bundle: dict, feature: str, target: str, n_grid: int = 25, n_sample: int = 300,
                       process: float | None = None) -> pd.DataFrame:
    """الاعتماد الجزئي: متوسط التوقع عند تثبيت المتغير على قيم شبكة."""
    i, j = FEATURES.index(feature), TARGETS.index(target)
    X = bundle["X"]
    if process is not None:
        X = X[X[:, 0] == process]
    rng = np.random.default_rng(0)
    if len(X) > n_sample:
        X = X[rng.choice(len(X), n_sample, replace=False)]
    lo, hi = np.percentile(X[:, i], [2, 98])
    grid = np.linspace(lo, hi, n_grid)
    big = np.repeat(X[None, :, :], n_grid, axis=0)
    big[:, :, i] = grid[:, None]
    pred = bundle["rf"].predict(big.reshape(-1, X.shape[1]))[:, j].reshape(n_grid, -1)
    vals = pred.mean(axis=1)
    return pd.DataFrame({FEATURE_LABELS[feature]: grid, TARGET_LABELS[target]: vals})


def local_sensitivity(bundle: dict, feats: dict, rel: float = 0.10) -> pd.DataFrame:
    """تغيير كل متغير ±10% وقياس التغير في التوقع (تفسير محلي للحالة الحالية)."""
    base = np.array([[feats[f] for f in FEATURES]], dtype=float)
    idx = [i for i, f in enumerate(FEATURES) if f != "process_cupro"]
    mats = [base]
    for i in idx:
        up, dn = base.copy(), base.copy()
        up[0, i] *= 1 + rel
        dn[0, i] *= 1 - rel
        mats += [up, dn]
    allp = bundle["rf"].predict(np.vstack(mats))
    p0 = allp[0]
    rows = []
    for n, i in enumerate(idx):
        f = FEATURES[i]
        pu, pd_ = allp[1 + 2 * n], allp[2 + 2 * n]
        row = {"المتغير": FEATURE_LABELS[f]}
        for j, t in enumerate(TARGETS):
            row[TARGET_LABELS[t]] = (pu[j] - pd_[j]) / 2 / max(abs(p0[j]), 1e-9) * 100
        rows.append(row)
    return pd.DataFrame(rows)


def correlations(bundle: dict, method: str = "spearman") -> pd.DataFrame:
    df = pd.DataFrame(np.hstack([bundle["X"], bundle["Y"]]), columns=FEATURES + TARGETS)
    df = df.drop(columns=["process_cupro"])
    c = df.corr(method=method)
    names = {**FEATURE_LABELS, **TARGET_LABELS}
    c.index = [names[x] for x in c.index]
    c.columns = [names[x] for x in c.columns]
    return c


def find_patterns(bundle: dict, k: int = 3, seed: int = 0) -> pd.DataFrame:
    """تجميع K-Means على المدخلات والمخرجات لاكتشاف أنماط التشغيل."""
    data = np.hstack([bundle["X"], bundle["Y"]])
    Z = StandardScaler().fit_transform(data)
    km = KMeans(n_clusters=k, n_init=10, random_state=seed).fit(Z)
    df = pd.DataFrame(data, columns=FEATURES + TARGETS)
    df["النمط"] = km.labels_ + 1
    summary = df.groupby("النمط").mean()
    summary.insert(0, "عدد العينات", df.groupby("النمط").size())
    names = {**FEATURE_LABELS, **TARGET_LABELS}
    summary.columns = [names.get(c, c) for c in summary.columns]
    return summary


def explain_text(bundle: dict, target: str, top: int = 3) -> str:
    """تفسير علمي مبسط مبني على الأهمية واتجاه الاعتماد الجزئي."""
    perm = permutation_importance_target(bundle, target, n_repeats=3)
    lines = [f"العوامل الأكثر تأثيراً في «{TARGET_LABELS[target]}» وفق النموذج المدرب:"]
    for _, r in perm.head(top).iterrows():
        f = r["key"]
        if f == "process_cupro":
            lines.append(f"• {r['المتغير']}: الفرق بين الطريقتين مهم (انخفاض R² عند الخلط = {r['الانخفاض في R²']:.3f}).")
            continue
        pdp = partial_dependence(bundle, f, target, n_grid=8, n_sample=150)
        y = pdp.iloc[:, 1].to_numpy()
        trend = "يزداد" if y[-1] > y[0] * 1.02 else ("يقل" if y[-1] < y[0] * 0.98 else "يتغير قليلاً")
        lines.append(f"• {r['المتغير']}: عند زيادته {trend} {TARGET_LABELS[target]} "
                     f"(الانخفاض في R² عند خلطه = {r['الانخفاض في R²']:.3f}).")
    lines.append("تنبيه: هذا تفسير لسلوك النموذج الإحصائي المتعلم من البيانات، وليس إثباتاً لعلاقة سببية.")
    return "\n".join(lines)
