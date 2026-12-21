"""محرك المحاكاة المركزي في FiberAI.

يربط سلسلة النماذج:
المادة الخام → المعالجة الكيميائية (DP و γ) → خواص المحلول (اللزوجة)
→ ميكانيكا الموائع في الفوهة (الضغط/التدفق) → تكوين الألياف → الخواص النهائية
→ مؤشر استقرار الغزل.

كل نتيجة تحمل وسماً بأنها «نتيجة حسابية من المحاكي».
"""
from __future__ import annotations

import copy
import math
import time
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from . import chemical_models as chem
from .constants import BAR, RHO_DOPE
from .fiber_formation import (PROC_CAL, coagulation_diffusivity, formation_profile, linear_density,
                              mechanical_properties, orientation_factor)
from .fluid_dynamics import solve_spinneret, velocity_profile
from .physical_models import build_rheology, reference_eta0, zero_shear_viscosity
from .validation import ValidationError, default_params, validate_params

TAU_CRIT = 60_000.0          # Pa – عتبة تقريبية لبداية تشوه الخيط الخارج (افتراض تعليمي)
P_MAX_GAUGE = 80 * BAR       # Pa – حد تشغيل افتراضي للمعدات


# ------------------------------------------------------------------
# المرحلة الكيميائية
# ------------------------------------------------------------------

def chemistry_stage(p: dict) -> dict:
    raw = chem.RAW_MATERIALS[p["raw_material"]]
    dp0 = raw["dp0"]
    if p["process"] == "viscose":
        alk = chem.alkalization(p["naoh_conc"], p["steep_temp"])
        k_age = chem.aging_rate(p["aging_temp"], alk["conversion"])
        dp_aged = float(chem.ekenstam_dp(dp0, k_age, p["aging_time"]))
        xa = chem.xanthation(p["cs2_charge"], p["xanthation_time"], p["xanthation_temp"])
        gamma_x = float(xa["gamma"])
        rip = chem.ripening(gamma_x, p["ripening_time"], p["ripening_temp"])
        gamma_spin = float(rip["gamma"])
        diss = chem.dissolution_viscose(gamma_x)
        return {
            "dp0": dp0, "dp_spin": dp_aged, "alk_conversion": alk["conversion"], "swelling": alk["swelling"],
            "gamma_xanthation": gamma_x, "gamma_max": xa["gamma_max"], "cs2_efficiency": xa["efficiency"],
            "gamma_spin": gamma_spin, "ripeness": float(rip["ripeness"]),
            "visc_factor": float(rip["visc_factor"]), "solubility": diss["solubility"],
            "gel_particles": diss["gel_particles"], "alpha_cellulose": raw["alpha"],
        }
    diss = chem.dissolution_cupro(p["cu_ratio"], p["dissolution_temp"])
    k_deg = chem.cupro_degradation_rate(p["oxygen_exposure"], p["dissolution_temp"])
    dp_spin = float(chem.ekenstam_dp(dp0, k_deg, p["dissolution_time"]))
    return {
        "dp0": dp0, "dp_spin": dp_spin, "solubility": diss["solubility"],
        "gel_particles": diss["gel_particles"], "visc_factor": 1.0, "alpha_cellulose": raw["alpha"],
        "degradation_rate": k_deg,
    }


# ------------------------------------------------------------------
# المحاكاة الكاملة (الحالة المستقرة)
# ------------------------------------------------------------------

def run_simulation(params: dict, *, with_profiles: bool = True) -> dict:
    """يشغل المحاكاة الكاملة ويعيد قاموس النتائج.

    يرفع ValidationError عند المدخلات غير الصالحة.
    """
    p, warnings = validate_params(params)
    proc = p["process"]
    chem_res = chemistry_stage(p)
    dp = chem_res["dp_spin"]

    # ---- خواص المحلول ----
    visc = zero_shear_viscosity(proc, p["cellulose_conc"], dp, p["dope_temp"], p["ea_visc"] * 1000.0,
                                extra_factor=chem_res["visc_factor"])
    rheo = build_rheology(p["rheology_model"], visc["eta0"], visc["eta_solvent"], p["flow_index"],
                          p["relaxation_time"], reference_eta0(proc))

    # ---- الفوهة ----
    R = p["hole_diameter"] * 1e-6 / 2
    L = p["ld_ratio"] * 2 * R
    flow = solve_spinneret(
        rheo, mode=p["pressure_mode"], R=R, L=L, n_holes=p["n_holes"],
        filter_res=p["filter_resistance"] * 1e10, depth=p["immersion_depth"],
        Q_hole=p["flow_rate"] * 1e-6 / 60.0, supply_gauge=p["supply_pressure"] * BAR,
    )
    warnings += flow["warnings"]

    # ---- تكوين الألياف ----
    v0 = flow["v_mean"]
    v_take = p["takeup_speed"] / 60.0
    v_final = v_take * p["draw_ratio"]
    spin_stretch = v_take / v0
    lin = linear_density(flow["Q_hole"], p["cellulose_conc"], RHO_DOPE, v_final)
    D_eff = coagulation_diffusivity(proc, p["bath_temp"], p.get("bath_salt", 0.0), p["bath_acid"])
    if proc == "viscose":
        k_reg = chem.regeneration_rate_viscose(p["bath_acid"], p["bath_zinc"], p["bath_temp"])
    else:
        k_reg = chem.regeneration_rate_cupro(p["bath_acid"], p["bath_temp"])
    f = orientation_factor(proc, spin_stretch, p["draw_ratio"])
    # قطر الخيط بعد الترقق ونسبة التخثر عند الخروج من الحمام
    t_bath = p["bath_length"] / v_take
    r_after = R * spin_stretch ** -0.5
    coag_exit = 1.0 - max(0.0, 1.0 - math.sqrt(D_eff * t_bath) / r_after) ** 2
    mech = mechanical_properties(proc, dp, f, coag_exit)

    # ---- مؤشر الاستقرار ----
    stab = stability_index(p, flow, visc, spin_stretch, coag_exit, chem_res)

    # ---- طبقة القشرة (فسكوز) ----
    if proc == "viscose":
        skin = float(np.clip(0.12 + 0.35 * p["bath_zinc"] / (1 + p["bath_zinc"]) + 0.004 * (p["bath_salt"] - 15), 0.05, 0.7))
    else:
        skin = 0.03

    res: dict[str, Any] = {
        "params": p,
        "process": proc,
        "warnings": warnings,
        "chemistry": chem_res,
        "solution": {
            "eta0": visc["eta0"], "eta0_ref_20C": visc["eta0_ref"], "intrinsic_viscosity": visc["intrinsic_viscosity"],
            "overlap": visc["overlap"], "regime": visc["regime"], "eta_solvent": visc["eta_solvent"],
            "c_g_mL": visc["c_g_mL"], "lambda": rheo.lam, "K": rheo.K, "n": rheo.n,
            "molar_mass": dp * 162.14,
        },
        "flow": {k: v for k, v in flow.items() if k != "warnings"},
        "fiber": {
            "v0": v0, "v_takeup": v_take, "v_final": v_final, "spin_stretch": spin_stretch,
            "total_stretch": spin_stretch * p["draw_ratio"],
            "dtex": lin["dtex"], "diameter_um": lin["diameter"] * 1e6, "denier": lin["denier"],
            "orientation": f, "coag_exit": coag_exit, "t_bath": t_bath, "D_eff": D_eff, "k_reg": k_reg,
            "reg_exit": 1 - math.exp(-k_reg * t_bath), "skin_fraction": skin,
            "throughput_kg_h": lin["mass_flow_cellulose"] * p["n_holes"] * 3600,
            **mech,
        },
        "stability": stab,
        "timestamp": time.time(),
    }
    if with_profiles:
        prof = formation_profile(proc, R_hole=R, v0=v0, v_takeup=v_take, draw_ratio=p["draw_ratio"], D_eff=D_eff,
                                 k_reg=k_reg, bath_length=p["bath_length"], d_dry=lin["diameter"], wrv_pct=mech["wrv"])
        r, u = velocity_profile(rheo, flow["gamma_w"], R)
        gd = np.logspace(-1, 6, 120)
        res["profiles"] = {
            "formation": prof,
            "velocity": {"r": r, "u": u},
            "flow_curve": {"gamma": gd, "eta": rheo.viscosity(gd)},
        }
    return res


def stability_index(p: dict, flow: dict, visc: dict, ss: float, coag: float, chem_res: dict) -> dict:
    """مؤشر استقرار الغزل (0–100) – قواعد هندسية إرشادية شفافة، وليس نموذجاً مثبتاً."""
    proc = p["process"]
    factors: list[tuple[str, float, str]] = []

    def add(name, score, reason):
        factors.append((name, float(np.clip(score, 0, 1)), reason))

    re = flow["reynolds"]
    add("الجريان الصفحي", 1.0 if re < 2100 else 0.3, f"Re = {re:.3g}")
    tau = flow["tau_w"]
    add("إجهاد القص عند الجدار", 1.0 / (1.0 + (tau / TAU_CRIT) ** 4),
        f"τw = {tau/1000:.3g} kPa (العتبة الإرشادية {TAU_CRIT/1000:.0f} kPa)")
    eta = visc["eta0"]
    low, high = (1.0, 80.0) if proc == "viscose" else (2.0, 300.0)
    s_eta = 1.0 / (1.0 + (low / eta) ** 3) / (1.0 + (eta / high) ** 3)
    add("نافذة اللزوجة القابلة للغزل", s_eta, f"η0 = {eta:.3g} Pa·s ، النافذة الإرشادية {low}–{high} Pa·s")
    ss_max = PROC_CAL[proc]["ss_max"] * (1.0 + 0.3 * p.get("bath_zinc", 0.0) if proc == "viscose" else 1.0)
    add("نسبة سحب الخيط السائل", 1.0 / (1.0 + (ss / ss_max) ** 6) * (1.0 / (1.0 + (0.15 / ss) ** 4)),
        f"SS = {ss:.3g} (الحد الإرشادي ≈ {ss_max:.3g})")
    add("اكتمال التخثر في الحمام", min(1.0, coag / 0.85) ** 2, f"التخثر عند المخرج = {coag*100:.0f}%")
    add("تجانس المحلول (جسيمات هلامية)", chem_res["solubility"] ** 3,
        f"نسبة الذوبان = {chem_res['solubility']*100:.1f}%")
    pg = flow["p_supply_gauge"]
    add("ضغط التشغيل", 1.0 if pg < P_MAX_GAUGE else 0.2, f"ضغط المضخة = {pg/BAR:.3g} bar(g)")
    if proc == "viscose":
        g = chem_res["gamma_spin"]
        add("درجة النضج (γ)", 1.0 / (1.0 + math.exp(-(g - 17.0) / 1.5)),
            f"γ عند الغزل = {g:.1f} (خطر التهلّم تحت ≈ 15)")
    score = 100.0 * float(np.prod([f[1] for f in factors]))
    label = "مستقر" if score >= 70 else ("حدّي" if score >= 40 else "غير مستقر")
    limiting = sorted(factors, key=lambda x: x[1])[:3]
    return {"score": score, "label": label,
            "factors": [{"name": n, "score": s, "detail": d} for n, s, d in factors],
            "limiting": [n for n, s, d in limiting if s < 0.9]}


def summarize(res: dict) -> dict:
    """ملخص رقمي مسطح (للجداول والذكاء الاصطناعي وقاعدة البيانات)."""
    fl, fb, so = res["flow"], res["fiber"], res["solution"]
    return {
        "درجة البلمرة عند الغزل": res["chemistry"]["dp_spin"],
        "اللزوجة η0 (Pa·s)": so["eta0"],
        "اللزوجة عند الجدار (Pa·s)": fl["eta_wall"],
        "ضغط المضخة (bar g)": fl["p_supply_gauge"] / BAR,
        "الضغط قبل الفوهة (bar g)": fl["p_before_gauge"] / BAR,
        "الضغط قبل الفوهة (bar abs)": fl["p_before_abs"] / BAR,
        "الضغط بعد الفوهة (bar abs)": fl["p_after_abs"] / BAR,
        "فرق الضغط عبر الفوهة (bar)": fl["dp_capillary"] / BAR,
        "معدل التدفق لكل ثقب (mL/min)": fl["Q_hole"] * 6e7,
        "سرعة الخروج v0 (m/min)": fb["v0"] * 60,
        "معدل القص عند الجدار (1/s)": fl["gamma_w"],
        "إجهاد القص عند الجدار (kPa)": fl["tau_w"] / 1000,
        "عدد رينولدز": fl["reynolds"],
        "نسبة سحب الخيط السائل": fb["spin_stretch"],
        "الكثافة الطولية (dtex)": fb["dtex"],
        "قطر الليف الجاف (µm)": fb["diameter_um"],
        "معامل التوجه (Hermans)": fb["orientation"],
        "التخثر عند مخرج الحمام (%)": fb["coag_exit"] * 100,
        "المتانة (cN/dtex)": fb["tenacity"],
        "الاستطالة عند القطع (%)": fb["elongation"],
        "التبلور (تقدير)": fb["crystallinity"],
        "استعادة الرطوبة (%)": fb["regain"],
        "الإنتاجية (kg/h)": fb["throughput_kg_h"],
        "مؤشر الاستقرار": res["stability"]["score"],
    }


def sweep(params: dict, key: str, values) -> list[dict]:
    """تحليل الحساسية: تغيير متغير واحد مع تثبيت البقية."""
    out = []
    for v in values:
        q = dict(params)
        q[key] = float(v)
        try:
            r = run_simulation(q, with_profiles=False)
            row = summarize(r)
            row["_x"] = float(v)
            row["_ok"] = True
        except (ValidationError, ValueError) as e:
            row = {"_x": float(v), "_ok": False, "_err": str(e)}
        out.append(row)
    return out


# ------------------------------------------------------------------
# المحاكاة الديناميكية المباشرة
# ------------------------------------------------------------------

DYN_TAUS = {           # ثوابت زمنية (s) لاستجابة المتغيرات الفعلية للقيم المضبوطة (افتراضات تعليمية)
    "dope_temp": 25.0,         # مبادل حراري
    "supply_pressure": 3.0,    # تنظيم ضغط المضخة
    "flow_rate": 2.0,          # تغيير سرعة مضخة القياس
    "cellulose_conc": 60.0,    # خلط في خزان التغذية
    "takeup_speed": 2.0,       # تسارع بكرة السحب
    "draw_ratio": 2.0,
    "bath_temp": 40.0,         # سعة حرارية كبيرة للحمام
    "bath_acid": 80.0,
}


@dataclass
class DynamicSimulator:
    """محاكاة زمنية لخط الغزل: المتغيرات الفعلية تتبع القيم المضبوطة باستجابة
    من الرتبة الأولى (dx/dt = (x_set − x)/τ)، ثم تُحسب المخرجات من النماذج
    المستقرة لحظياً (تقريب شبه مستقر Quasi-steady)."""

    setpoints: dict
    state: dict = field(default_factory=dict)
    t: float = 0.0
    history: list = field(default_factory=list)
    running: bool = False
    last_error: str | None = None

    def __post_init__(self):
        self.setpoints = dict(self.setpoints)
        self.state = copy.deepcopy(self.setpoints)

    def update_setpoints(self, sp: dict):
        validate_params(sp)
        # المتغيرات الكيميائية/الهندسية التي لا تُحاكى ديناميكياً تتغير فوراً
        for k, v in sp.items():
            if k not in DYN_TAUS:
                self.state[k] = v
        self.setpoints = dict(sp)

    def step(self, dt: float = 1.0, substeps: int = 5) -> dict | None:
        h = dt / substeps
        for _ in range(substeps):
            for k, tau in DYN_TAUS.items():
                x, xs = float(self.state[k]), float(self.setpoints[k])
                self.state[k] = xs + (x - xs) * math.exp(-h / tau)
        self.t += dt
        try:
            r = run_simulation(self.state, with_profiles=False)
            self.last_error = None
        except (ValidationError, ValueError) as e:
            self.last_error = str(e)
            return None
        row = {"t": self.t, **summarize(r),
               "درجة حرارة المحلول (°C)": self.state["dope_temp"],
               "تركيز المحلول (%)": self.state["cellulose_conc"],
               "سرعة السحب (m/min)": self.state["takeup_speed"],
               "درجة حرارة الحمام (°C)": self.state["bath_temp"],
               "حالة الاستقرار": r["stability"]["label"]}
        self.history.append(row)
        if len(self.history) > 2000:
            self.history = self.history[-2000:]
        return row

    def reset(self, sp: dict | None = None):
        if sp is not None:
            self.setpoints = dict(sp)
        self.state = copy.deepcopy(self.setpoints)
        self.t = 0.0
        self.history = []
        self.running = False


__all__ = ["run_simulation", "summarize", "sweep", "DynamicSimulator", "default_params", "chemistry_stage"]
