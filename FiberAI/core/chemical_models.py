"""النماذج الكيميائية المبسطة لعمليات الفسكوز والكوبرو.

تنبيه علمي: هذه نماذج شبه تجريبية (Semi-empirical) تعليمية. الأشكال الرياضية
(حركية الرتبة الأولى، معادلة إكنستام لانقسام السلاسل العشوائي، أرهينيوس)
معروفة في الأدبيات، أما الثوابت فقد عُيّرت تقريبياً لتعطي قيماً من رتبة
القيم المنشورة، وليست قياسات مخبرية.
"""
from __future__ import annotations

import math

import numpy as np

from .constants import M_AGU, M_CS2, arrhenius_factor

# ------------------------------------------------------------------
# معاملات المادة الخام (قيم نموذجية؛ انظر data/material_data.csv)
# ------------------------------------------------------------------
RAW_MATERIALS = {
    "wood_pulp": {"dp0": 800.0, "alpha": 0.93, "hemi": 0.04},
    "cotton_linters": {"dp0": 1500.0, "alpha": 0.985, "hemi": 0.01},
    "bamboo_pulp": {"dp0": 700.0, "alpha": 0.91, "hemi": 0.06},
}


def logistic(x: float, x50: float, width: float) -> float:
    return 1.0 / (1.0 + math.exp(-(x - x50) / width))


# ======================= الفسكوز =======================

def alkalization(naoh_pct: float, temp_c: float) -> dict:
    """المعالجة القلوية: تحويل السليلوز I إلى سليلوز قلوي (Na-Cellulose I).

    شبه تجريبي: نسبة التحويل دالة لوجستية في تركيز NaOH، يزداد تركيز
    نقطة المنتصف قليلاً مع الحرارة (الانتفاخ أقوى عند الحرارة الأدنى).
    """
    c50 = 12.0 + 0.05 * (temp_c - 20.0)
    x = logistic(naoh_pct, c50, 1.2)
    swelling = 1.0 + 1.5 * x * max(0.3, 1.0 - 0.005 * (temp_c - 20.0))
    return {"conversion": x, "swelling": swelling, "c50": c50}


AGING_K_REF = 4.2e-5        # 1/h عند 28 °C (معايرة تعليمية)
AGING_EA = 90_000.0         # J/mol (افتراض من رتبة تفاعلات الأكسدة)


def aging_rate(temp_c: float, conversion: float = 1.0) -> float:
    return AGING_K_REF * arrhenius_factor(AGING_EA, temp_c, 28.0) * conversion


def ekenstam_dp(dp0: float, k_per_h: float, t_h):
    """معادلة إكنستام لانقسام السلاسل العشوائي: 1/DP = 1/DP0 + k·t."""
    t = np.asarray(t_h, dtype=float)
    return 1.0 / (1.0 / dp0 + k_per_h * t)


XANTH_K_REF = 1.5           # 1/h عند 28 °C
XANTH_EA = 60_000.0


def xanthation(cs2_pct: float, t_h, temp_c: float) -> dict:
    """تفاعل السليلوز القلوي مع CS₂ وتكوين زانثات السليلوز.

    γ (قيمة غاما) = عدد مجموعات الزانثات لكل 100 وحدة غلوكوز.
    الحد النظري = مولات CS₂ لكل وحدة × 100؛ جزء منها فقط يتحول إلى زانثات
    والباقي يُستهلك في تفاعلات جانبية (تريثيوكربونات الصوديوم) – كفاءة تقل مع الحرارة.
    """
    mol_ratio = cs2_pct / 100.0 * M_AGU / M_CS2          # mol CS2 / mol AGU
    efficiency = min(0.85, max(0.4, 0.72 - 0.006 * (temp_c - 28.0)))
    gamma_max = min(100.0 * mol_ratio * efficiency, 300.0)
    k = XANTH_K_REF * arrhenius_factor(XANTH_EA, temp_c, 28.0)
    t = np.asarray(t_h, dtype=float)
    gamma = gamma_max * (1.0 - np.exp(-k * t))
    return {"gamma": gamma, "gamma_max": gamma_max, "efficiency": efficiency,
            "mol_ratio": mol_ratio, "k": k, "byproduct_fraction": 1.0 - efficiency}


def dissolution_viscose(gamma: float) -> dict:
    """قابلية ذوبان الزانثات في NaOH المخفف كدالة في γ (شبه تجريبي)."""
    sol = logistic(gamma, 22.0, 3.0)
    return {"solubility": sol, "gel_particles": 1.0 - sol}


RIPEN_K_REF = 0.012          # 1/h عند 18 °C
RIPEN_EA = 70_000.0
GEL_GAMMA = 15.0


def ripening(gamma0: float, t_h, temp_c: float) -> dict:
    """النضج: انخفاض γ (تحلل/إعادة توزيع مجموعات الزانثات) بحركية رتبة أولى.

    تغير اللزوجة نوعي: انخفاض أولي ثم ارتفاع حاد عند الاقتراب من التهلّم.
    """
    k = RIPEN_K_REF * arrhenius_factor(RIPEN_EA, temp_c, 18.0)
    t = np.asarray(t_h, dtype=float)
    gamma = gamma0 * np.exp(-k * t)
    visc_factor = (1.0 - 0.3 * (1.0 - np.exp(-t / 6.0))) * (1.0 + 2.0 * np.exp(-(gamma - GEL_GAMMA) / 4.0))
    ripeness = 1.0 - gamma / max(gamma0, 1e-9)
    return {"gamma": gamma, "visc_factor": visc_factor, "ripeness": ripeness, "k": k}


def regeneration_rate_viscose(acid_pct: float, zinc_pct: float, bath_temp_c: float) -> float:
    """ثابت سرعة إعادة تكوين السليلوز من الزانثات في الحمام الحمضي (1/s).

    k ∝ [H₂SO₄]·exp(−Eₐ/RT) / (1 + 0.6·[Zn]) – الزنك يبطئ إعادة التكوين
    (تكوين زانثات الزنك)، وهي ملاحظة نوعية معروفة في الأدبيات.
    """
    return 0.35 * max(acid_pct, 0.0) / 10.0 * arrhenius_factor(55_000.0, bath_temp_c, 50.0) / (1.0 + 0.6 * zinc_pct)


# ======================= الكوبرو =======================

def dissolution_cupro(cu_ratio: float, temp_c: float) -> dict:
    """نسبة إذابة السليلوز في محلول النحاس والأمونيا (تمثيل تعليمي نوعي).

    الإذابة تتطلب تكوين معقد بين أيونات النحاس ومجموعتي الهيدروكسيل
    المتجاورتين (C2 و C3)، وتكون أفضل عند الحرارة المنخفضة.
    """
    sol = logistic(cu_ratio, 0.45, 0.08) * (1.0 / (1.0 + math.exp((temp_c - 25.0) / 4.0)))
    return {"solubility": sol, "gel_particles": 1.0 - sol}


CUPRO_DEG_K = 1.3e-3          # 1/h عند تعرض أكسجيني = 1 و 10 °C (معايرة تعليمية)


def cupro_degradation_rate(oxygen: float, temp_c: float) -> float:
    return CUPRO_DEG_K * max(oxygen, 0.0) * arrhenius_factor(80_000.0, temp_c, 10.0) + 1e-6


def regeneration_rate_cupro(acid_pct: float, bath_temp_c: float) -> float:
    """سرعة إزالة النحاس واستكمال إعادة التكوين (1/s) – شبه تجريبي."""
    return 0.5 * (0.05 + max(acid_pct, 0.0) / 3.0) * arrhenius_factor(40_000.0, bath_temp_c, 38.0)


# ======================= المعادلات (للعرض) =======================

VISCOSE_EQUATIONS = {
    "alkalization": r"\mathrm{Cell{-}OH + NaOH \rightleftharpoons Cell{-}O^-Na^+ \cdot H_2O}",
    "xanthation": r"\mathrm{Cell{-}O^-Na^+ + CS_2 \longrightarrow Cell{-}O{-}C({=}S){-}S^-Na^+}",
    "byproduct": r"\mathrm{3\,CS_2 + 6\,NaOH \longrightarrow 2\,Na_2CS_3 + Na_2CO_3 + 3\,H_2O}",
    "regeneration": r"\mathrm{2\,Cell{-}O{-}CS_2Na + H_2SO_4 \longrightarrow 2\,Cell{-}OH + 2\,CS_2 + Na_2SO_4}",
    "neutralization": r"\mathrm{2\,NaOH + H_2SO_4 \longrightarrow Na_2SO_4 + 2\,H_2O}",
    "trithio_acid": r"\mathrm{Na_2CS_3 + H_2SO_4 \longrightarrow Na_2SO_4 + H_2S + CS_2}",
}

CUPRO_EQUATIONS = {
    "reagent": r"\mathrm{Cu(OH)_2 + 4\,NH_3 \longrightarrow [Cu(NH_3)_4](OH)_2}",
    "schweizer": r"\mathrm{[Cu(NH_3)_4(H_2O)_2]^{2+}\ \text{(كاشف شفايتزر)}}",
}


def stoichiometry_cs2(cs2_pct: float, cellulose_mass_kg: float = 1.0) -> dict:
    """حساب تعليمي لنسبة المولات (لا يمثل وصفة تشغيلية)."""
    mol_agu = cellulose_mass_kg * 1000.0 / M_AGU
    mol_cs2 = cellulose_mass_kg * cs2_pct / 100.0 * 1000.0 / M_CS2
    return {"mol_agu": mol_agu, "mol_cs2": mol_cs2, "ratio": mol_cs2 / mol_agu}
