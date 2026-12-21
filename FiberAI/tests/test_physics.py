"""اختبارات النماذج الفيزيائية وميكانيكا الموائع والوحدات."""
import math

import numpy as np
import pytest

from core.constants import BAR, G_ACC, P_ATM, RHO_BATH, RHO_CELLULOSE
from core.fiber_formation import linear_density, orientation_factor
from core.fluid_dynamics import (capillary_pressure_drop, flow_from_wall_shear_rate, hydrostatic_gauge,
                                 solve_spinneret, velocity_profile)
from core.physical_models import Rheology, zero_shear_viscosity

R, L = 30e-6, 90e-6
Q = 0.08e-6 / 60


def test_hagen_poiseuille_exact():
    rh = Rheology("newtonian", 5.0, 0.0, 1.0, 0.01)
    r = capillary_pressure_drop(rh, Q, R, L)
    assert r["dp"] == pytest.approx(8 * 5.0 * L * Q / (math.pi * R ** 4), rel=1e-12)


def test_power_law_closed_form():
    rh = Rheology("power_law", 5.0, 0.0, 0.5, 0.02)
    r = capillary_pressure_drop(rh, Q, R, L)
    n, K = 0.5, rh.K
    tw = K * ((3 * n + 1) / n * Q / (math.pi * R ** 3)) ** n
    assert r["dp"] == pytest.approx(2 * L * tw / R, rel=1e-10)
    assert K == pytest.approx(5.0 * 0.02 ** (n - 1))


def test_cross_reduces_to_newtonian_when_lambda_small():
    rn = Rheology("newtonian", 5.0, 0.0, 1.0, 1e-12)
    rc = Rheology("cross", 5.0, 0.0, 0.5, 1e-12)
    assert capillary_pressure_drop(rc, Q, R, L)["dp"] == pytest.approx(capillary_pressure_drop(rn, Q, R, L)["dp"], rel=1e-3)


def test_cross_numeric_flow_is_consistent():
    rc = Rheology("cross", 5.0, 0.002, 0.5, 0.02)
    r = capillary_pressure_drop(rc, Q, R, L)
    q_back, _ = flow_from_wall_shear_rate(rc, r["gamma_w"], R)
    assert q_back == pytest.approx(Q, rel=1e-6)
    # ترقق القص: اللزوجة عند الجدار أقل من η0 والضغط أقل من النيوتوني
    assert r["eta_wall"] < 5.0
    assert r["dp"] < capillary_pressure_drop(Rheology("newtonian", 5.0, 0, 1, 1), Q, R, L)["dp"]


@pytest.mark.parametrize("model,n", [("newtonian", 1.0), ("power_law", 0.5), ("cross", 0.5)])
def test_velocity_profile_integrates_to_flow(model, n):
    rh = Rheology(model, 5.0, 0.002, n, 0.02)
    cap = capillary_pressure_drop(rh, Q, R, L)
    r, u = velocity_profile(rh, cap["gamma_w"], R, npts=401)
    q_int = np.trapezoid(2 * np.pi * r * u, r)
    assert q_int == pytest.approx(Q, rel=0.02)
    assert u[-1] == pytest.approx(0.0, abs=1e-12) and u[0] == u.max()


def test_newtonian_profile_max_is_twice_mean():
    rh = Rheology("newtonian", 5.0, 0.0, 1.0, 0.02)
    cap = capillary_pressure_drop(rh, Q, R, L)
    r, u = velocity_profile(rh, cap["gamma_w"], R, npts=401)
    assert u[0] / (Q / (math.pi * R ** 2)) == pytest.approx(2.0, rel=0.01)


def test_pressure_mode_inverts_flow_mode():
    rh = Rheology("cross", 6.0, 0.002, 0.55, 0.02)
    kw = dict(R=R, L=L, n_holes=1000, filter_res=1e10, depth=0.1)
    a = solve_spinneret(rh, mode="flow", Q_hole=Q, **kw)
    b = solve_spinneret(rh, mode="pressure", supply_gauge=a["p_supply_gauge"], **kw)
    assert b["Q_hole"] == pytest.approx(Q, rel=1e-5)


def test_absolute_vs_gauge_pressure_and_pressure_chain():
    rh = Rheology("cross", 6.0, 0.002, 0.55, 0.02)
    r = solve_spinneret(rh, mode="flow", Q_hole=Q, R=R, L=L, n_holes=100, filter_res=1e10, depth=0.2)
    for k in ("supply", "before", "after"):
        assert r[f"p_{k}_abs"] == pytest.approx(r[f"p_{k}_gauge"] + P_ATM)
    assert r["p_after_gauge"] == pytest.approx(RHO_BATH * G_ACC * 0.2)
    assert r["p_supply_gauge"] > r["p_before_gauge"] > r["p_after_gauge"]
    assert r["p_before_gauge"] - r["p_after_gauge"] == pytest.approx(r["dp_capillary"])
    assert r["laminar"]


def test_pressure_below_hydrostatic_raises():
    rh = Rheology("cross", 6.0, 0.002, 0.55, 0.02)
    with pytest.raises(ValueError):
        solve_spinneret(rh, mode="pressure", supply_gauge=10.0, R=R, L=L, n_holes=10, filter_res=0, depth=0.5)


def test_viscosity_dependencies():
    base = zero_shear_viscosity("viscose", 9, 400, 20, 35000)["eta0"]
    assert zero_shear_viscosity("viscose", 9, 400, 35, 35000)["eta0"] < base       # الحرارة
    assert zero_shear_viscosity("viscose", 10, 400, 20, 35000)["eta0"] > base      # التركيز
    assert zero_shear_viscosity("viscose", 9, 500, 20, 35000)["eta0"] > base       # DP
    # أرهينيوس: النسبة تساوي exp(Ea/R(1/T1 - 1/T2))
    e1 = zero_shear_viscosity("viscose", 9, 400, 20, 35000)["eta0"]
    e2 = zero_shear_viscosity("viscose", 9, 400, 40, 35000)["eta0"]
    assert e1 / e2 == pytest.approx(math.exp(35000 / 8.314462618 * (1 / 293.15 - 1 / 313.15)), rel=1e-9)


def test_linear_density_mass_balance_units():
    # 0.1 mL/min ، 9 % ، ρ = 1100 ، 50 m/min
    q = 0.1e-6 / 60
    r = linear_density(q, 9.0, 1100.0, 50 / 60)
    m_lin = q * 0.09 * 1100 / (50 / 60)
    assert r["dtex"] == pytest.approx(m_lin * 1e7)
    assert r["diameter"] == pytest.approx(math.sqrt(4 * m_lin / (math.pi * RHO_CELLULOSE)))
    assert r["denier"] == pytest.approx(0.9 * r["dtex"])


def test_orientation_increases_with_stretch():
    assert orientation_factor("viscose", 1.0, 1.0) == pytest.approx(0.0)
    assert orientation_factor("viscose", 2, 1.5) > orientation_factor("viscose", 2, 1.1)
    assert orientation_factor("viscose", 100, 3) < 0.78 + 1e-9


def test_hydrostatic_units():
    assert hydrostatic_gauge(1.0, 1000) / BAR == pytest.approx(0.0980665)
