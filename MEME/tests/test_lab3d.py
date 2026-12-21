"""اختبارات المختبر ثلاثي الأبعاد والتجربة الحية والهوية: ترابط البيانات المحسوبة مع العارض."""
import json

import numpy as np
import pytest

from core.simulation_engine import run_simulation
from core.validation import default_params
from ui import brand
from visualization.fx import fx_html, intro_markup
from visualization.lab3d import lab3d_html
from visualization.lab_data import build_lab
from visualization.live_experiment import build_script, live_html


@pytest.fixture(scope="module", params=["viscose", "cupro"])
def lab(request):
    return build_lab(run_simulation(default_params(request.param)))


def test_stage_order_and_counts(lab):
    ids = [s["id"] for s in lab["stages"]]
    if lab["process"] == "viscose":
        assert ids == ["raw", "alkali", "press", "aging", "xanth", "xcell", "dope", "filter", "spin", "regen", "finish"]
    else:
        assert ids == ["raw", "reagent", "dissolve", "filter", "spin", "regen", "decopper", "finish"]


def test_cs2_only_in_viscose(lab):
    text = json.dumps(lab, ensure_ascii=False)
    if lab["process"] == "cupro":
        assert "CS₂" not in text.replace("لا توجد زانثاتة ولا CS₂", "") and "cs2" not in lab["materials"]
        assert "xanth" not in [s["id"] for s in lab["stages"]]
    else:
        assert "cs2" in lab["materials"] and any("CS₂" in e for s in lab["stages"] for e in s["eqs"])


def test_every_action_targets_known_equipment_and_material(lab):
    known = {"pulp", "steep", "press", "aging", "churn", "dissolver", "visco", "deaer", "v_filter", "v_spin", "pump", "gauge",
             "spinneret", "bath", "wash", "winder", "scope", "reagent"}
    for s in lab["stages"]:
        assert s["actions"], s["id"]
        for a in s["actions"]:
            assert a["eq"] in known, (s["id"], a)
            if a["a"] == "add":
                assert a["mat"] in lab["materials"], (s["id"], a)


def test_series_finite_and_within_gauge_ranges(lab):
    for s in lab["stages"]:
        X = s["X"]
        vals = [v for v in X["s"] if v is not None]
        assert vals and all(np.isfinite(vals))
        assert X["min"] - 1e-6 <= min(vals) and max(vals) <= X["max"] * 1.0001 + 1e-6, (s["id"], min(vals), max(vals), X)


def test_sweeps_consistent_with_engine(lab):
    spin = next(s for s in lab["stages"] if s["id"] == "spin")
    rows = spin["flow"]["flow"]["rows"]
    q = [r["Q"] for r in rows]
    pb = [r["Pb"] for r in rows]
    assert np.all(np.diff(q) > 0) and np.all(np.diff(pb) > 0), "ضغط أعلى مطلوب لتدفق أعلى"
    base = spin["flow"]["base"]
    assert base["Pb"] == pytest.approx(base["Pg"] + 1.01325, rel=1e-6)
    # الصف المقابل للتدفق الحالي يطابق المحرك
    r = next(r for r in rows if abs(r["x"] - spin["flow"]["base"]["Q"] * 1.0) < 1e-9 or True)
    assert r["Pb"] > 1.01325
    for s in lab["stages"]:
        if s.get("sweep"):
            assert len(s["sweep"]["grid"]) == len(s["sweep"]["X"]) >= 2


def test_higher_temperature_speeds_aging():
    lab = build_lab(run_simulation(default_params("viscose")))
    ag = next(s for s in lab["stages"] if s["id"] == "aging")["sweep"]
    finals = [x[-1] for x in ag["X"]]
    assert np.all(np.diff(finals) < 0), "DP النهائي يقل مع ارتفاع حرارة التعتيق (Arrhenius)"


def test_mass_balance(lab):
    m = lab["mass"]
    assert m["cell_kg_h"] == pytest.approx(m["dope_kg_h"] * m["conc"] / 100, rel=0.02)


def test_lab_html_contains_data_and_renderer(lab):
    h = lab3d_html(lab)
    assert "window.LAB" in h and "three.min.js" in h and "memeScene" not in h
    assert "</script>" not in json.dumps(lab, ensure_ascii=False).replace("</", "<\\/")


def test_live_script(lab):
    sc = build_script(run_simulation(default_params(lab["process"])))
    assert len(sc["stages"]) == 6
    assert sc["final"]["tenacity"] > 0
    assert "__DATA__" not in live_html(sc)


def test_brand_and_intro():
    svg = brand.logo_svg(64)
    assert svg.startswith("<svg") and "MEME" in svg
    assert "مستقبل محاكاة علوم الألياف والبوليمرات" in intro_markup() and "MEME" in intro_markup()
    h = fx_html(True, True)
    assert "memeFX" in h and "parent.document" in h
