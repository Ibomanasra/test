"""اختبارات النماذج الكيميائية."""
import numpy as np
import pytest

from core import chemical_models as chem
from core.constants import M_AGU, M_CS2
from core.physical_models import dp_from_intrinsic_viscosity, dp_to_molar_mass, intrinsic_viscosity_mL_g


def test_ekenstam_decreases_monotonically():
    t = np.linspace(0, 100, 50)
    dp = chem.ekenstam_dp(1000, 1e-4, t)
    assert dp[0] == pytest.approx(1000)
    assert np.all(np.diff(dp) < 0)
    # 1/DP خطي في الزمن
    assert np.allclose(np.diff(1 / dp), np.diff(1 / dp)[0])


def test_aging_faster_at_higher_temperature():
    assert chem.aging_rate(40) > chem.aging_rate(28) > chem.aging_rate(20)


def test_aging_rate_scales_with_conversion():
    assert chem.aging_rate(28, 0.5) == pytest.approx(0.5 * chem.aging_rate(28, 1.0))


def test_alkalization_increases_with_naoh():
    xs = [chem.alkalization(c, 25)["conversion"] for c in (8, 12, 16, 20)]
    assert all(b > a for a, b in zip(xs, xs[1:]))
    assert 0 < xs[0] < 0.2 and xs[-1] > 0.95


def test_xanthation_bounded_and_increasing():
    t = np.linspace(0, 5, 30)
    r = chem.xanthation(32, t, 28)
    assert r["gamma"][0] == 0
    assert np.all(np.diff(r["gamma"]) > 0)
    assert r["gamma"][-1] <= r["gamma_max"] + 1e-9
    # الحد النظري = مولات CS2 لكل AGU × 100 × الكفاءة
    assert r["mol_ratio"] == pytest.approx(0.32 * M_AGU / M_CS2)
    assert r["gamma_max"] == pytest.approx(100 * r["mol_ratio"] * r["efficiency"])


def test_xanthation_efficiency_drops_with_temperature():
    assert chem.xanthation(32, 1, 35)["efficiency"] < chem.xanthation(32, 1, 25)["efficiency"]


def test_stoichiometry_ratio():
    s = chem.stoichiometry_cs2(30, 1.0)
    assert s["ratio"] == pytest.approx(0.30 * M_AGU / M_CS2)


def test_ripening_reduces_gamma_and_gel_risk():
    t = np.linspace(0, 200, 100)
    r = chem.ripening(45, t, 18)
    assert np.all(np.diff(r["gamma"]) < 0)
    assert r["visc_factor"][-1] > r["visc_factor"][10]  # ارتفاع اللزوجة قرب التهلّم
    assert 0 <= r["ripeness"].min() and r["ripeness"].max() < 1


def test_dissolution_monotonic():
    assert chem.dissolution_viscose(10)["solubility"] < chem.dissolution_viscose(30)["solubility"]
    assert chem.dissolution_cupro(0.2, 10)["solubility"] < chem.dissolution_cupro(0.9, 10)["solubility"]
    # الإذابة في النحاس والأمونيا أفضل عند الحرارة المنخفضة
    assert chem.dissolution_cupro(0.9, 5)["solubility"] > chem.dissolution_cupro(0.9, 35)["solubility"]


def test_cupro_degradation_needs_oxygen():
    assert chem.cupro_degradation_rate(0.0, 10) < chem.cupro_degradation_rate(0.5, 10)


def test_regeneration_rates():
    k1 = chem.regeneration_rate_viscose(10, 0, 50)
    assert chem.regeneration_rate_viscose(10, 2, 50) < k1           # الزنك يبطئ
    assert chem.regeneration_rate_viscose(12, 0, 50) > k1           # الحمض يسرّع
    assert chem.regeneration_rate_viscose(10, 0, 60) > k1           # الحرارة تسرّع
    assert chem.regeneration_rate_viscose(0, 0, 50) == 0


def test_dp_intrinsic_viscosity_roundtrip_and_molar_mass():
    for dp in (200, 800, 3000):
        assert dp_from_intrinsic_viscosity(intrinsic_viscosity_mL_g(dp)) == pytest.approx(dp)
    assert dp_to_molar_mass(1000) == pytest.approx(162140)
    with pytest.raises(ValueError):
        intrinsic_viscosity_mL_g(0)


def test_equations_distinct_processes():
    """عدم الخلط: معادلات الكوبرو لا تحتوي CS2 ومعادلات الفسكوز لا تحتوي النحاس."""
    assert not any("CS_2" in e for e in chem.CUPRO_EQUATIONS.values())
    assert not any("Cu" in e for e in chem.VISCOSE_EQUATIONS.values())
