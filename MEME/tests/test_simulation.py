"""اختبارات محرك المحاكاة: الترابط، الاتجاهات الفيزيائية، المدخلات غير الصالحة، المحاكاة الديناميكية."""
import math

import numpy as np
import pytest

from core.simulation_engine import DynamicSimulator, run_simulation, summarize, sweep
from core.validation import PARAM_SPECS, SPEC_BY_KEY, ValidationError, default_params, validate_params


def sim(process="viscose", **kw):
    p = default_params(process)
    p.update(kw)
    return run_simulation(p)


@pytest.mark.parametrize("process", ["viscose", "cupro"])
def test_defaults_within_published_ranges(process):
    r = sim(process)
    fb = r["fiber"]
    lo_hi = {"viscose": ((2.0, 2.6), (15, 25), (11, 13)), "cupro": ((1.5, 2.3), (10, 20), (11, 12.5))}[process]
    assert lo_hi[0][0] <= fb["tenacity"] <= lo_hi[0][1]
    assert lo_hi[1][0] <= fb["elongation"] <= lo_hi[1][1]
    assert lo_hi[2][0] <= fb["regain"] <= lo_hi[2][1]
    assert r["stability"]["label"] == "مستقر"
    assert r["warnings"] == []


def test_temperature_lowers_viscosity_and_pressure():
    a, b = sim(dope_temp=15), sim(dope_temp=35)
    assert b["solution"]["eta0"] < a["solution"]["eta0"]
    assert b["flow"]["dp_capillary"] < a["flow"]["dp_capillary"]
    assert b["flow"]["Q_hole"] == pytest.approx(a["flow"]["Q_hole"])  # نمط التحكم بالتدفق


def test_pressure_increases_flow_and_titer():
    a = sim(pressure_mode="pressure", supply_pressure=1.5)
    b = sim(pressure_mode="pressure", supply_pressure=3.0)
    assert b["flow"]["Q_hole"] > a["flow"]["Q_hole"]
    assert b["fiber"]["dtex"] > a["fiber"]["dtex"]
    assert b["flow"]["p_before_abs"] > a["flow"]["p_before_abs"]


def test_pressure_does_not_change_chemistry():
    a = sim(pressure_mode="pressure", supply_pressure=1.5)
    b = sim(pressure_mode="pressure", supply_pressure=5.0)
    assert a["chemistry"] == b["chemistry"]
    assert a["solution"]["eta0"] == b["solution"]["eta0"]


def test_concentration_effects():
    a, b = sim(cellulose_conc=8), sim(cellulose_conc=10)
    assert b["solution"]["eta0"] > a["solution"]["eta0"]
    assert b["flow"]["dp_capillary"] > a["flow"]["dp_capillary"]
    assert b["fiber"]["dtex"] / a["fiber"]["dtex"] == pytest.approx(10 / 8)  # حفظ الكتلة


def test_flow_rate_effects():
    a, b = sim(flow_rate=0.06), sim(flow_rate=0.12)
    assert b["fiber"]["dtex"] == pytest.approx(2 * a["fiber"]["dtex"])
    assert b["flow"]["dp_capillary"] > a["flow"]["dp_capillary"]
    assert b["fiber"]["spin_stretch"] < a["fiber"]["spin_stretch"]


def test_drawing_speed_effects():
    a, b = sim(takeup_speed=40), sim(takeup_speed=70)
    assert b["fiber"]["dtex"] < a["fiber"]["dtex"]
    assert b["fiber"]["diameter_um"] < a["fiber"]["diameter_um"]
    assert b["fiber"]["orientation"] > a["fiber"]["orientation"]
    assert b["fiber"]["tenacity"] > a["fiber"]["tenacity"]
    assert b["fiber"]["elongation"] < a["fiber"]["elongation"]


def test_draw_ratio_effects():
    a, b = sim(draw_ratio=1.1), sim(draw_ratio=1.6)
    assert b["fiber"]["tenacity"] > a["fiber"]["tenacity"]
    assert b["fiber"]["elongation"] < a["fiber"]["elongation"]


def test_spinneret_diameter_effects():
    a, b = sim(hole_diameter=50), sim(hole_diameter=80)
    assert b["flow"]["dp_capillary"] < a["flow"]["dp_capillary"]
    assert b["flow"]["gamma_w"] < a["flow"]["gamma_w"]
    assert b["fiber"]["v0"] < a["fiber"]["v0"]


def test_viscosity_raises_pressure_through_dp():
    a, b = sim(aging_time=40), sim(aging_time=15)
    assert b["chemistry"]["dp_spin"] > a["chemistry"]["dp_spin"]
    assert b["solution"]["eta0"] > a["solution"]["eta0"]
    assert b["flow"]["dp_capillary"] > a["flow"]["dp_capillary"]


def test_newtonian_overestimates_pressure():
    assert sim(rheology_model="newtonian")["flow"]["dp_capillary"] > sim(rheology_model="cross")["flow"]["dp_capillary"]


def test_short_bath_gives_incomplete_coagulation_and_lower_stability():
    a, b = sim(bath_length=0.5), sim(bath_length=0.03, takeup_speed=150)
    assert b["fiber"]["coag_exit"] < a["fiber"]["coag_exit"]
    assert b["stability"]["score"] < a["stability"]["score"]


def test_extreme_stretch_unstable():
    assert sim(takeup_speed=400, flow_rate=0.01)["stability"]["label"] != "مستقر"


def test_over_ripening_flags_gelation():
    r = sim(ripening_time=120, ripening_temp=35)
    assert r["chemistry"]["gamma_spin"] < 15
    assert "درجة النضج (γ)" in r["stability"]["limiting"]


@pytest.mark.parametrize("bad", [
    {"dope_temp": "abc"}, {"dope_temp": float("nan")}, {"flow_rate": -1}, {"hole_diameter": 5000},
    {"process": "lyocell"}, {"rheology_model": "bingham"}, {"cellulose_conc": float("inf")},
])
def test_invalid_inputs_raise_arabic_errors(bad):
    p = default_params("viscose")
    p.update(bad)
    with pytest.raises(ValidationError) as e:
        run_simulation(p)
    assert e.value.errors and all(isinstance(m, str) for m in e.value.errors)


def test_out_of_typical_range_gives_warning():
    p = default_params("viscose")
    p["cellulose_conc"] = 13.0
    _, warns = validate_params(p)
    assert any("النطاق النموذجي" in w for w in warns)


def test_random_valid_inputs_give_finite_results():
    rng = np.random.default_rng(0)
    for i in range(150):
        proc = "viscose" if i % 2 else "cupro"
        p = default_params(proc)
        for s in PARAM_SPECS:
            p[s.key] = rng.uniform(s.hard_min, s.hard_max)
        p["pressure_mode"] = "flow" if i % 3 else "pressure"
        try:
            r = run_simulation(p, with_profiles=True)
        except (ValidationError, ValueError):
            continue
        for k, v in summarize(r).items():
            assert math.isfinite(v), k
        assert r["fiber"]["dtex"] > 0 and r["fiber"]["diameter_um"] > 0
        assert 0 <= r["stability"]["score"] <= 100
        assert 0 <= r["fiber"]["coag_exit"] <= 1
        assert r["flow"]["p_before_abs"] >= r["flow"]["p_after_abs"]


def test_sweep_reports_invalid_points():
    out = sweep(default_params("viscose"), "flow_rate", [0.05, -1.0])
    assert out[0]["_ok"] and not out[1]["_ok"]


def test_dynamic_simulator_first_order_response():
    p = default_params("viscose")
    sim_ = DynamicSimulator(p)
    q = dict(p, dope_temp=40.0)
    sim_.update_setpoints(q)
    tau = 25.0
    sim_.step(dt=tau, substeps=50)
    # بعد τ واحد: 63.2 % من التغير
    assert sim_.state["dope_temp"] == pytest.approx(20 + 20 * (1 - math.exp(-1)), rel=1e-6)
    for _ in range(20):
        row = sim_.step(dt=25)
    assert sim_.state["dope_temp"] == pytest.approx(40, abs=0.01)
    assert row["اللزوجة η0 (Pa·s)"] < sim_.history[0]["اللزوجة η0 (Pa·s)"]
    sim_.reset()
    assert sim_.t == 0 and sim_.history == []


def test_dynamic_pressure_change_changes_flow():
    p = default_params("viscose")
    p["pressure_mode"] = "pressure"
    s = DynamicSimulator(p)
    r0 = s.step(1)
    s.update_setpoints(dict(p, supply_pressure=4.0))
    for _ in range(10):
        r1 = s.step(2)
    assert r1["معدل التدفق لكل ثقب (mL/min)"] > r0["معدل التدفق لكل ثقب (mL/min)"]


def test_dynamic_rejects_invalid_setpoint():
    s = DynamicSimulator(default_params("viscose"))
    with pytest.raises(ValidationError):
        s.update_setpoints(dict(default_params("viscose"), flow_rate=-5))


def test_spec_defaults_valid_for_both_processes():
    for proc in ("viscose", "cupro"):
        clean, warns = validate_params(default_params(proc))
        assert warns == []
        for s in PARAM_SPECS:
            assert s.hard_min <= clean[s.key] <= s.hard_max
    assert SPEC_BY_KEY["flow_rate"].unit == "mL/min"
