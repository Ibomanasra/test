"""ميكانيكا الموائع في فوهة الغزل.

* نيوتوني: قانون هاغن-بوازوي  ΔP = 8 η L Q / (π R⁴)
* قانون القوة: τ_w = K·[(3n+1)/n · Q/(πR³)]ⁿ ,  ΔP = 2Lτ_w/R
* Cross (أو أي سائل معمم غير نيوتوني): معادلة وايسنبرغ–رابينوفيتش
      Q = (πR³/τ_w³) ∫₀^τw τ² γ̇(τ) dτ  ، تُحل عددياً لإيجاد τ_w.
* مقاومة المرشح (دارسي): ΔP_f = η0·Q_total·R_f
* عدد رينولدز المعمم (Metzner–Reed): Re = ρ v D / η_MR ،  η_MR = τ_w / (8v/D)

الافتراضات: تدفق صفحي متطور كلياً، متساوي الحرارة، غير قابل للانضغاط،
بدون انزلاق عند الجدار، مع إهمال خسائر المدخل (Bagley) والتأثيرات المرنة.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from .constants import BAR, G_ACC, P_ATM, RHO_BATH, RHO_DOPE
from .physical_models import Rheology

# شبكة نسبية لمعدل القص للتكامل العددي: خطية كثيفة (دقة قرب الجدار حيث يتركز التكامل)
# + لوغاريتمية (دقة عند القص المنخفض)
_GRID = np.unique(np.concatenate([np.linspace(0.0, 1.0, 600)[1:], np.logspace(-9, 0, 120)]))


def _trapz(y, x):
    return float(np.sum((y[1:] + y[:-1]) * np.diff(x)) / 2.0)


def flow_from_wall_shear_rate(rheo: Rheology, gw: float, R: float) -> tuple[float, float]:
    """يعيد (Q, τ_w) لمعدل قص جداري حقيقي γ̇_w في أنبوب نصف قطره R."""
    if rheo.model == "newtonian":
        tw = rheo.eta0 * gw
        return math.pi * R ** 3 * gw / 4.0, tw
    if rheo.model == "power_law":
        n = rheo.n
        tw = rheo.K * gw ** n
        return math.pi * R ** 3 * n / (3 * n + 1) * gw, tw
    g = gw * _GRID
    tau = rheo.stress(g)
    tw = float(tau[-1])
    integral = _trapz(tau ** 2 * g, tau)
    return math.pi * R ** 3 / tw ** 3 * integral, tw


def capillary_pressure_drop(rheo: Rheology, Q: float, R: float, L: float) -> dict:
    """الهبوط في الضغط عبر قناة الثقب لتدفق حجمي Q (m³/s)."""
    if Q <= 0 or R <= 0 or L <= 0:
        raise ValueError("التدفق والأبعاد يجب أن تكون موجبة")
    ga = 4.0 * Q / (math.pi * R ** 3)            # معدل القص الظاهري (نيوتوني)
    if rheo.model == "newtonian":
        gw, tw = ga, rheo.eta0 * ga
    elif rheo.model == "power_law":
        n = rheo.n
        gw = (3 * n + 1) / (4 * n) * ga
        tw = rheo.K * gw ** n
    else:
        f = lambda lg: flow_from_wall_shear_rate(rheo, math.exp(lg), R)[0] - Q
        lo, hi = math.log(ga * 1e-3), math.log(ga * 1e3)
        lg = brentq(f, lo, hi, xtol=1e-10, maxiter=200)
        gw = math.exp(lg)
        tw = flow_from_wall_shear_rate(rheo, gw, R)[1]
    dp = 2.0 * L * tw / R
    return {"dp": dp, "tau_w": tw, "gamma_w": gw, "gamma_app": ga, "eta_wall": tw / gw}


def velocity_profile(rheo: Rheology, gw: float, R: float, npts: int = 41):
    """توزيع السرعة u(r) داخل القناة (m/s) بتكامل γ̇(τ) مع τ(r) = τ_w·r/R."""
    g = gw * _GRID
    tau = rheo.stress(g)
    tw = float(tau[-1])
    r = np.linspace(0.0, R, npts)
    tau_r = tw * r / R
    gam_r = np.interp(tau_r, tau, g)
    # u(r) = ∫_r^R γ̇ dr'
    u = np.zeros_like(r)
    for i in range(npts - 2, -1, -1):
        u[i] = u[i + 1] + 0.5 * (gam_r[i] + gam_r[i + 1]) * (r[i + 1] - r[i])
    return r, u


def hydrostatic_gauge(depth_m: float, rho: float = RHO_BATH) -> float:
    """الضغط المقاس عند عمق معين في الحمام (Pa)."""
    return rho * G_ACC * max(depth_m, 0.0)


def solve_spinneret(rheo: Rheology, *, mode: str, R: float, L: float, n_holes: int,
                    filter_res: float, depth: float, Q_hole: float | None = None,
                    supply_gauge: float | None = None) -> dict:
    """يحل شبكة: مضخة → مرشح (دارسي) → ثقوب الفوهة (توازي) → حمام الترسيب.

    mode="flow": Q_hole معطى → يُحسب الضغط اللازم.
    mode="pressure": ضغط التغذية المقاس معطى → يُحسب التدفق بحل معادلة غير خطية.
    جميع الضغوط بالباسكال.
    """
    p_after_g = hydrostatic_gauge(depth)

    def total_gauge(q):
        cap = capillary_pressure_drop(rheo, q, R, L)
        dpf = rheo.eta0 * q * n_holes * filter_res
        return p_after_g + cap["dp"] + dpf, cap, dpf

    warnings: list[str] = []
    if mode == "flow":
        if Q_hole is None or Q_hole <= 0:
            raise ValueError("معدل التدفق يجب أن يكون موجباً")
        q = Q_hole
        p_supply, cap, dpf = total_gauge(q)
    elif mode == "pressure":
        if supply_gauge is None:
            raise ValueError("ضغط التغذية مطلوب")
        driving = supply_gauge - p_after_g
        if driving <= 1.0:
            raise ValueError(
                "ضغط التغذية لا يتجاوز الضغط الهيدروستاتيكي للحمام؛ لا يوجد تدفق خارج من الفوهة."
            )
        f = lambda lq: total_gauge(math.exp(lq))[0] - supply_gauge
        lo, hi = math.log(1e-16), math.log(1e-4)
        if f(hi) < 0:
            warnings.append("الضغط المطلوب يتجاوز نطاق الحل؛ تم تقييد التدفق عند الحد الأعلى.")
            q = 1e-4
        else:
            q = math.exp(brentq(f, lo, hi, xtol=1e-12, maxiter=300))
        p_supply, cap, dpf = total_gauge(q)
    else:
        raise ValueError(f"نمط تحكم غير معروف: {mode}")

    area = math.pi * R ** 2
    v = q / area
    D = 2 * R
    eta_mr = cap["tau_w"] / (8 * v / D)
    re = RHO_DOPE * v * D / eta_mr
    p_before_g = p_after_g + cap["dp"]
    return {
        "Q_hole": q,                                   # m³/s
        "Q_total": q * n_holes,
        "v_mean": v,                                   # m/s
        "p_supply_gauge": p_supply,
        "p_supply_abs": p_supply + P_ATM,
        "p_before_gauge": p_before_g,                  # قبل الفوهة (بعد المرشح)
        "p_before_abs": p_before_g + P_ATM,
        "p_after_gauge": p_after_g,                    # بعد الفوهة (داخل الحمام)
        "p_after_abs": p_after_g + P_ATM,
        "dp_capillary": cap["dp"],
        "dp_filter": dpf,
        "tau_w": cap["tau_w"],
        "gamma_w": cap["gamma_w"],
        "gamma_app": cap["gamma_app"],
        "eta_wall": cap["eta_wall"],
        "reynolds": re,
        "laminar": re < 2100,
        "warnings": warnings,
    }


def pa_to_bar(p: float) -> float:
    return p / BAR
