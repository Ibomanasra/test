"""اختبارات محرك الذكاء الاصطناعي."""
import numpy as np
import pandas as pd
import pytest

from ai import explainability as X
from ai.model_training import (CLASS_TARGET, FEATURES, TARGETS, dataset_from_results, features_from_result,
                               generate_synthetic_dataset, load_bundle, save_bundle, train_models,
                               validate_training_frame)
from ai.prediction import predict
from core.constants import SYNTHETIC_DISCLAIMER
from core.simulation_engine import run_simulation
from core.validation import default_params


@pytest.fixture(scope="module")
def data():
    return generate_synthetic_dataset(n=400, seed=1)


@pytest.fixture(scope="module")
def bundle(data):
    return train_models(data, n_estimators=40, seed=0)


def test_synthetic_dataset_structure(data):
    assert len(data) >= 380
    assert set(FEATURES + TARGETS + [CLASS_TARGET]).issubset(data.columns)
    assert (data["data_origin"] == "synthetic").all()
    assert data.attrs["disclaimer"] == SYNTHETIC_DISCLAIMER
    assert data[FEATURES + TARGETS].notna().all().all()
    assert set(data["process_cupro"].unique()) == {0.0, 1.0}


def test_train_test_split_and_metrics(bundle):
    assert len(set(bundle["train_idx"]) & set(bundle["test_idx"])) == 0
    reg = bundle["metrics"]["regression"]
    for t in TARGETS:
        for m in ("rf", "linear"):
            assert set(reg[t][m]) == {"r2", "mae", "rmse"}
            assert reg[t][m]["rmse"] >= reg[t][m]["mae"] >= 0
    # القطر يُفسَّر جيداً من المدخلات (حفظ الكتلة)
    assert reg["diameter_um"]["rf"]["r2"] > 0.5
    assert bundle["metrics"]["classification"]["accuracy"] > 0.6
    assert bundle["meta"]["data_kind"] == "synthetic"


def test_prediction_and_uncertainty(bundle):
    res = run_simulation(default_params("viscose"), with_profiles=False)
    f = features_from_result(res)
    p = predict(bundle, f)
    for t in TARGETS:
        v = p["targets"][t]
        assert v["p5"] <= v["mean"] <= v["p95"]
    assert p["reliable"] and p["out_of_range"] == []
    assert p["stability_label"] in ("مستقر", "حدّي", "غير مستقر")
    assert abs(sum(p["stability"].values()) - 1) < 1e-9


def test_out_of_range_detection(bundle):
    res = run_simulation(default_params("viscose"), with_profiles=False)
    f = features_from_result(res)
    f["dope_temp"] = 500.0
    p = predict(bundle, f)
    assert not p["reliable"] and len(p["out_of_range"]) == 1


def test_missing_features_raise(bundle):
    with pytest.raises(ValueError):
        predict(bundle, {"dp": 400})


def test_save_and_reload(bundle, tmp_path):
    path = save_bundle(bundle, tmp_path / "m.joblib")
    b2 = load_bundle(path)
    x = bundle["X"][:5]
    assert np.allclose(b2["rf"].predict(x), bundle["rf"].predict(x))
    assert load_bundle(tmp_path / "missing.joblib") is None
    (tmp_path / "bad.joblib").write_bytes(b"not a model")
    assert load_bundle(tmp_path / "bad.joblib") is None


def test_training_frame_validation():
    assert validate_training_frame(pd.DataFrame({"a": [1]}))
    df = pd.DataFrame({c: [1.0] * 10 for c in FEATURES + TARGETS})
    assert any("30" in e for e in validate_training_frame(df))
    with pytest.raises(ValueError):
        train_models(df)


def test_explainability(bundle):
    imp = X.impurity_importance(bundle)
    assert len(imp) == len(FEATURES) and imp["الأهمية"].sum() == pytest.approx(1.0)
    perm = X.permutation_importance_target(bundle, "tenacity", n_repeats=2)
    assert len(perm) == len(FEATURES)
    pdp = X.partial_dependence(bundle, "takeup_speed", "dtex", n_grid=8)
    assert pdp.shape == (8, 2)
    # حفظ الكتلة: زيادة سرعة السحب تخفض الكثافة الطولية في المتوسط
    assert pdp.iloc[-1, 1] < pdp.iloc[0, 1]
    f = features_from_result(run_simulation(default_params("cupro"), with_profiles=False))
    sens = X.local_sensitivity(bundle, f)
    assert len(sens) == len(FEATURES) - 1
    assert X.correlations(bundle).shape[0] == len(FEATURES) - 1 + len(TARGETS)
    pat = X.find_patterns(bundle, 3)
    assert pat["عدد العينات"].sum() == len(bundle["X"])
    assert "ليس إثباتاً لعلاقة سببية" in X.explain_text(bundle, "elongation")


def test_dataset_from_results():
    rs = [run_simulation(default_params(p), with_profiles=False) for p in ("viscose", "cupro")]
    df = dataset_from_results(rs)
    assert len(df) == 2 and (df["data_origin"] == "simulation").all()
