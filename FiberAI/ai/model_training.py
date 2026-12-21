"""FiberAI Intelligence Engine – توليد البيانات وتدريب النماذج.

مصادر البيانات المدعومة:
1. بيانات اصطناعية مولّدة من محرك المحاكاة + ضوضاء قياس (افتراضي).
   ⚠ هذه البيانات اصطناعية لأغراض تعليمية، وليست قياسات مخبرية حقيقية.
2. تجارب محفوظة في قاعدة البيانات (نتائج محاكاة أيضاً).
3. ملف CSV يرفعه المستخدم بنفس الأعمدة (قد يحتوي قياسات حقيقية).
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.stats import qmc
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from core.constants import BAR, SYNTHETIC_DISCLAIMER
from core.simulation_engine import run_simulation
from core.validation import SPEC_BY_KEY, ValidationError, default_params

MODEL_DIR = Path(__file__).resolve().parent.parent / "data" / "models"
MODEL_PATH = MODEL_DIR / "fiberai_model.joblib"

FEATURES = ["process_cupro", "dp", "conc", "dope_temp", "pressure_bar", "viscosity",
            "flow_rate", "takeup_speed", "draw_ratio", "hole_diameter", "bath_temp"]
FEATURE_LABELS = {
    "process_cupro": "طريقة التصنيع (0=فسكوز، 1=كوبرو)",
    "dp": "درجة البلمرة (DP)",
    "conc": "التركيز (%)",
    "dope_temp": "درجة الحرارة (°C)",
    "pressure_bar": "الضغط قبل الفوهة (bar g)",
    "viscosity": "اللزوجة η0 (Pa·s)",
    "flow_rate": "سرعة التدفق (mL/min/ثقب)",
    "takeup_speed": "سرعة السحب (m/min)",
    "draw_ratio": "نسبة السحب اللدن",
    "hole_diameter": "قطر الثقب (µm)",
    "bath_temp": "حرارة الحمام (°C)",
}
TARGETS = ["tenacity", "elongation", "dtex", "diameter_um", "regain"]
TARGET_LABELS = {
    "tenacity": "المتانة (cN/dtex)",
    "elongation": "الاستطالة (%)",
    "dtex": "الكثافة الطولية (dtex)",
    "diameter_um": "قطر الليف (µm)",
    "regain": "استعادة الرطوبة (%)",
}
CLASS_TARGET = "stability_label"

# نطاقات أخذ العينات للبيانات الاصطناعية (أضيق من النطاقات النموذجية لتمثيل تشغيل واقعي)
_SAMPLE_RANGES = {
    "viscose": {"aging_time": (15, 45), "aging_temp": (24, 32), "cs2_charge": (28, 38), "xanthation_time": (1, 2.5),
                "ripening_time": (8, 40), "cellulose_conc": (7, 10.5), "dope_temp": (15, 35), "hole_diameter": (45, 90),
                "takeup_speed": (30, 120), "draw_ratio": (1.0, 1.7), "bath_temp": (40, 60), "bath_acid": (7, 13),
                "bath_zinc": (0, 2.5), "dtex_target": (0.9, 4.0)},
    "cupro": {"oxygen_exposure": (0.05, 0.5), "dissolution_time": (1, 6), "cu_ratio": (0.6, 1.2),
              "cellulose_conc": (6, 10), "dope_temp": (12, 30), "hole_diameter": (150, 700), "takeup_speed": (60, 150),
              "draw_ratio": (1.0, 1.3), "bath_temp": (28, 45), "bath_acid": (1, 6), "dtex_target": (0.6, 3.0)},
}


def features_from_result(res: dict) -> dict:
    p = res["params"]
    return {
        "process_cupro": 1.0 if res["process"] == "cupro" else 0.0,
        "dp": res["chemistry"]["dp_spin"],
        "conc": p["cellulose_conc"],
        "dope_temp": p["dope_temp"],
        "pressure_bar": res["flow"]["p_before_gauge"] / BAR,
        "viscosity": res["solution"]["eta0"],
        "flow_rate": res["flow"]["Q_hole"] * 6e7,
        "takeup_speed": p["takeup_speed"],
        "draw_ratio": p["draw_ratio"],
        "hole_diameter": p["hole_diameter"],
        "bath_temp": p["bath_temp"],
    }


def targets_from_result(res: dict) -> dict:
    fb = res["fiber"]
    return {"tenacity": fb["tenacity"], "elongation": fb["elongation"], "dtex": fb["dtex"],
            "diameter_um": fb["diameter_um"], "regain": fb["regain"],
            CLASS_TARGET: res["stability"]["label"]}


def generate_synthetic_dataset(n: int = 1200, seed: int = 42, noise: float = 0.03) -> pd.DataFrame:
    """يولّد بيانات اصطناعية بتشغيل المحرك على عينات Sobol ضمن النطاقات النموذجية."""
    rng = np.random.default_rng(seed)
    rows = []
    from core.constants import RHO_DOPE
    for proc, share in (("viscose", 0.6), ("cupro", 0.4)):
        keys = list(_SAMPLE_RANGES[proc])
        m = int(2 ** np.ceil(np.log2(max(8, n * share))))
        sample = qmc.Sobol(d=len(keys), scramble=True, seed=seed + (0 if proc == "viscose" else 1)).random(m)
        sample = sample[: int(n * share)]
        raws = ["wood_pulp", "bamboo_pulp"] if proc == "viscose" else ["cotton_linters", "wood_pulp"]
        for row in sample:
            p = default_params(proc)
            p["raw_material"] = raws[int(rng.integers(len(raws)))]
            for k, u in zip(keys, row):
                lo, hi = _SAMPLE_RANGES[proc][k]
                p[k] = lo + u * (hi - lo)
            # اشتقاق معدل التدفق من الكثافة الطولية المستهدفة (حفظ الكتلة) مع تشتت 15 % من العينات عشوائياً
            dtex = p.pop("dtex_target")
            v_f = p["takeup_speed"] / 60 * p["draw_ratio"]
            q = dtex * 1e-7 * v_f / (p["cellulose_conc"] / 100 * RHO_DOPE) * 6e7
            if rng.random() < 0.15:
                q *= float(np.exp(rng.normal(0, 0.8)))
            p["flow_rate"] = float(np.clip(q, SPEC_BY_KEY["flow_rate"].hard_min, SPEC_BY_KEY["flow_rate"].hard_max))
            try:
                res = run_simulation(p, with_profiles=False)
            except (ValidationError, ValueError):
                continue
            rec = {**features_from_result(res), **targets_from_result(res)}
            for t in TARGETS:
                rec[t] *= float(1.0 + rng.normal(0.0, noise))
            rec["data_origin"] = "synthetic"
            rows.append(rec)
    df = pd.DataFrame(rows)
    df.attrs["disclaimer"] = SYNTHETIC_DISCLAIMER
    return df


def dataset_from_results(results: list[dict]) -> pd.DataFrame:
    rows = []
    for res in results:
        rows.append({**features_from_result(res), **targets_from_result(res), "data_origin": "simulation"})
    return pd.DataFrame(rows)


def validate_training_frame(df: pd.DataFrame) -> list[str]:
    errors = []
    missing = [c for c in FEATURES + TARGETS if c not in df.columns]
    if missing:
        errors.append("أعمدة مفقودة في البيانات: " + "، ".join(missing))
    elif len(df.dropna(subset=FEATURES + TARGETS)) < 30:
        errors.append("عدد الصفوف الصالحة أقل من 30؛ لا يمكن تدريب وتقييم نموذج موثوق.")
    return errors


def train_models(df: pd.DataFrame, *, test_size: float = 0.25, seed: int = 0,
                 n_estimators: int = 200, data_kind: str = "synthetic") -> dict:
    """يدرب: غابة عشوائية متعددة المخرجات + انحدار خطي (خط أساس) + مصنف استقرار."""
    errs = validate_training_frame(df)
    if errs:
        raise ValueError("؛ ".join(errs))
    df = df.dropna(subset=FEATURES + TARGETS).reset_index(drop=True)
    X = df[FEATURES].to_numpy(float)
    Y = df[TARGETS].to_numpy(float)
    idx = np.arange(len(df))
    tr, te = train_test_split(idx, test_size=test_size, random_state=seed)
    rf = RandomForestRegressor(n_estimators=n_estimators, min_samples_leaf=2, random_state=seed, n_jobs=-1)
    rf.fit(X[tr], Y[tr])
    lin = make_pipeline(StandardScaler(), LinearRegression())
    lin.fit(X[tr], Y[tr])
    clf = None
    if CLASS_TARGET in df.columns and df[CLASS_TARGET].nunique() >= 2:
        clf = RandomForestClassifier(n_estimators=n_estimators, min_samples_leaf=2, random_state=seed,
                                     n_jobs=-1, class_weight="balanced")
        clf.fit(X[tr], df[CLASS_TARGET].to_numpy()[tr])
    # التنبؤ لعينات صغيرة أسرع دون تعدد العمليات
    rf.set_params(n_jobs=1)
    if clf is not None:
        clf.set_params(n_jobs=1)
    from .model_evaluation import evaluate_bundle  # تفادي الاستيراد الدائري
    bundle = {
        "rf": rf, "linear": lin, "clf": clf,
        "features": FEATURES, "targets": TARGETS,
        "train_idx": tr, "test_idx": te,
        "X": X, "Y": Y, "labels": df[CLASS_TARGET].to_numpy() if CLASS_TARGET in df.columns else None,
        "ranges": {f: (float(df[f].min()), float(df[f].max())) for f in FEATURES},
        "meta": {"trained_at": dt.datetime.now().isoformat(timespec="seconds"), "n_rows": len(df),
                 "test_size": test_size, "data_kind": data_kind, "n_estimators": n_estimators,
                 "disclaimer": SYNTHETIC_DISCLAIMER if data_kind != "real" else
                 "بيانات قدّمها المستخدم؛ دقتها مسؤولية مصدرها."},
    }
    bundle["metrics"] = evaluate_bundle(bundle)
    return bundle


def save_bundle(bundle: dict, path: Path = MODEL_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, path, compress=3)
    return path


def load_bundle(path: Path = MODEL_PATH) -> dict | None:
    if not Path(path).exists():
        return None
    try:
        return joblib.load(path)
    except Exception:  # ملف تالف أو إصدار مختلف من المكتبة
        return None


def ensure_model(n: int = 1200) -> dict:
    """يحمّل النموذج المحفوظ أو يدرب نموذجاً جديداً على البيانات الاصطناعية."""
    b = load_bundle()
    if b is not None:
        return b
    df = generate_synthetic_dataset(n=n)
    b = train_models(df)
    save_bundle(b)
    return b
