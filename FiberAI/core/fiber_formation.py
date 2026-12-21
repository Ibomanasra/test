"""نموذج تكوين الألياف: من خروج المحلول من الفوهة حتى الليف الجاف.

1. حفظ الكتلة (دقيق): الكثافة الطولية  m' = Q·c / v_final  (kg/m)
   → dtex = m'·10⁷ ،  قطر الليف الجاف d = √(4m'/(πρ_f)).
2. نسبة سحب الخيط السائل (Jet Stretch): SS = v_takeup / v₀ ،  v₀ = Q/(πR²).
3. مقطع القطر في منطقة الترقق (Matovich–Pearson، سائل نيوتوني متساوي الحرارة):
   v(x) = v₀·SS^(x/L_d) ⇒ d(x) = d₀·SS^(−x/(2L_d)).
4. التخثر المتحكم بالانتشار (Paul 1968): عمق جبهة التخثر δ = √(D_eff·t).
5. إعادة التكوين الكيميائية: حركية رتبة أولى X_r = 1 − exp(−k·t).
6. التوجّه (شبه تجريبي): f = f_max·(1 − exp(−β·ln λ_eff)) ، λ_eff = SS^φ·DR.
7. الخواص الميكانيكية: علاقات شبه تجريبية مُعايرة بحيث تعطي الظروف
   الافتراضية قيماً ضمن النطاقات المنشورة؛ ليست تنبؤاً مخبرياً.
"""
from __future__ import annotations

import math

import numpy as np

from .constants import RHO_CELLULOSE, arrhenius_factor

PROC_CAL = {
    # معايرة تعليمية لكل طريقة
    "viscose": {"phi": 0.6, "beta": 1.9, "f_max": 0.78, "f_ref": 0.52, "dp_ref": 380.0,
                "sigma_ref": 2.3, "eps_ref": 20.0, "xc_base": 0.35, "D_ref": 2.0e-9,
                "ss_max": 3.0, "drawdown_len": 0.01},
    "cupro": {"phi": 0.35, "beta": 1.9, "f_max": 0.80, "f_ref": 0.72, "dp_ref": 650.0,
              "sigma_ref": 1.9, "eps_ref": 14.0, "xc_base": 0.40, "D_ref": 0.6e-9,
              "ss_max": 250.0, "drawdown_len": 0.5},
}
DP_CRIT = 100.0       # درجة بلمرة تقل عندها المتانة بشدة (علاقة نوع Flory: σ ∝ 1 − A/M)


def coagulation_diffusivity(process: str, bath_temp: float, salt_pct: float, acid_pct: float) -> float:
    """معامل انتشار فعال لتبادل المذيب/غير المذيب (m²/s) – قيمة معايرة تعليمية."""
    cal = PROC_CAL[process]
    D = cal["D_ref"] * arrhenius_factor(25_000.0, bath_temp, 50.0 if process == "viscose" else 38.0)
    if process == "viscose":
        D *= (1.0 + 0.03 * salt_pct) * (0.6 + 0.04 * acid_pct)
    return D


def linear_density(Q_hole: float, conc_wt_pct: float, rho_dope: float, v_final: float) -> dict:
    """حفظ الكتلة: كتلة السليلوز الداخلة = كتلة الليف الخارج في وحدة الزمن."""
    if v_final <= 0:
        raise ValueError("سرعة السحب يجب أن تكون موجبة")
    c_mass = conc_wt_pct / 100.0 * rho_dope                 # kg/m³ سليلوز في المحلول
    m_lin = Q_hole * c_mass / v_final                       # kg/m
    dtex = m_lin * 1e7
    d = math.sqrt(4.0 * m_lin / (math.pi * RHO_CELLULOSE))
    return {"m_lin": m_lin, "dtex": dtex, "tex": dtex / 10, "denier": dtex * 0.9, "diameter": d,
            "mass_flow_cellulose": Q_hole * c_mass}


def orientation_factor(process: str, spin_stretch: float, draw_ratio: float) -> float:
    cal = PROC_CAL[process]
    lam_eff = max(spin_stretch, 1e-3) ** cal["phi"] * draw_ratio
    lam_eff = max(lam_eff, 1.0)
    return cal["f_max"] * (1.0 - math.exp(-cal["beta"] * math.log(lam_eff)))


def mechanical_properties(process: str, dp: float, f: float, coag_degree: float) -> dict:
    cal = PROC_CAL[process]
    g_dp = max(0.0, 1.0 - DP_CRIT / dp) / (1.0 - DP_CRIT / cal["dp_ref"])
    h_f = 0.35 + 0.65 * f / cal["f_ref"]
    q = 0.7 + 0.3 * min(max(coag_degree, 0.0), 1.0)
    tenacity = cal["sigma_ref"] * g_dp * h_f * q
    elong = cal["eps_ref"] * (cal["f_ref"] / max(f, 0.05)) ** 0.8 * (0.85 + 0.15 * q)
    xc = min(0.6, max(0.2, cal["xc_base"] + 0.1 * (f - cal["f_ref"])))
    regain = 20.0 * (1.0 - xc)
    wrv = 100.0 * (1.0 - xc) / 0.65 * 0.9                    # نسبة احتباس الماء % (تقدير)
    modulus = tenacity * 10.0 / max(elong / 100.0, 0.02) * 0.25  # cN/tex تقريبي
    return {"tenacity": float(np.clip(tenacity, 0.05, 6.0)),
            "elongation": float(np.clip(elong, 2.0, 60.0)),
            "crystallinity": xc, "regain": regain, "wrv": wrv,
            "modulus_cN_tex": modulus, "g_dp": g_dp, "h_f": h_f}


def formation_profile(process: str, *, R_hole: float, v0: float, v_takeup: float, draw_ratio: float,
                      D_eff: float, k_reg: float, bath_length: float, d_dry: float,
                      wrv_pct: float, n: int = 160) -> dict:
    """مقطع على طول خط الغزل: القطر والسرعة ودرجة التخثر وإعادة التكوين.

    المناطق: (1) الترقق في الحمام (2) بقية الحمام (3) السحب اللدن (4) الغسل (5) التجفيف.
    """
    cal = PROC_CAL[process]
    ss = v_takeup / v0
    Ld = min(cal["drawdown_len"], bath_length * 0.9)
    x1 = np.linspace(0.0, Ld, n // 4)
    v1 = v0 * ss ** (x1 / Ld)
    d1 = 2 * R_hole * ss ** (-x1 / (2 * Ld))
    # زمن الإقامة على طول المسار
    t1 = np.concatenate([[0.0], np.cumsum(np.diff(x1) / (0.5 * (v1[1:] + v1[:-1])))])
    x2 = np.linspace(Ld, bath_length, n // 4)[1:]
    v2 = np.full_like(x2, v_takeup)
    t2 = t1[-1] + (x2 - Ld) / v_takeup
    d_end_drawdown = d1[-1]
    d2 = np.full_like(x2, d_end_drawdown)
    x = np.concatenate([x1, x2])
    t = np.concatenate([t1, t2])
    v = np.concatenate([v1, v2])
    d_liquid = np.concatenate([d1, d2])
    # التخثر: جبهة انتشار δ = √(D t) ، نسبة المساحة المتخثرة
    radius = d_liquid / 2
    delta = np.sqrt(D_eff * t)
    coag = 1.0 - np.clip(1.0 - delta / radius, 0.0, 1.0) ** 2
    reg = 1.0 - np.exp(-k_reg * t)
    # القطر الهلامي المتوقع بعد اكتمال التخثر (فقد المذيب) ثم السحب ثم التجفيف
    d_gel_final = d_dry * math.sqrt(1.0 + wrv_pct / 100.0 * RHO_CELLULOSE / 1000.0) * math.sqrt(draw_ratio)
    d_shrink = d_liquid - (d_liquid - np.maximum(d_gel_final, 0)) * coag * 0.6
    d_shrink = np.maximum(d_shrink, d_gel_final)
    stages = np.array(["ترقق الخيط السائل"] * len(x1) + ["التخثر في الحمام"] * len(x2))
    # مراحل ما بعد الحمام (قيم تمثيلية للمسافة)
    xs = bath_length + np.array([0.5, 1.0, 2.0, 3.0])
    v_after = np.array([v_takeup, v_takeup * draw_ratio, v_takeup * draw_ratio, v_takeup * draw_ratio])
    d_gel = d_gel_final * math.sqrt(draw_ratio)
    d_after = np.array([d_gel, d_gel_final, d_gel_final, d_dry])
    t_after = t[-1] + np.cumsum((xs - np.concatenate([[x[-1]], xs[:-1]])) / v_after)
    coag_after = np.ones(4)
    reg_after = np.array([max(reg[-1], 0.0), min(1.0, reg[-1] + 0.5 * (1 - reg[-1])), 1.0, 1.0])
    return {
        "x": np.concatenate([x, xs]),
        "t": np.concatenate([t, t_after]),
        "v": np.concatenate([v, v_after]),
        "diameter": np.concatenate([d_shrink, d_after]),
        "coagulation": np.concatenate([coag, coag_after]),
        "regeneration": np.concatenate([reg, reg_after]),
        "stage": np.concatenate([stages, np.array(["السحب اللدن", "بعد السحب", "الغسل", "التجفيف"])]),
        "t_bath": float(t[-1]),
        "coag_exit": float(coag[-1]),
        "reg_exit": float(reg[-1]),
        "skin_thickness": float(min(math.sqrt(D_eff * min(t[-1], 0.15)), radius[-1])),
        "radius_bath_exit": float(radius[-1]),
    }
