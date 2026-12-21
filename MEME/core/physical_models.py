"""النماذج الفيزيائية: اللزوجة وعلاقتها بالتركيز ودرجة البلمرة والحرارة ومعدل القص.

النماذج المستخدمة (موثقة في core/model_docs.py):
1. علاقة درجة البلمرة باللزوجة الحدية في محلول CED (SCAN-CM 15:88 / Immergut et al. 1953):
       DP^0.905 = 0.75·[η]    ([η] بوحدة mL/g)
2. اللزوجة النوعية: حد هاغينز (Huggins) للمحاليل المخففة + قانون تحجيم التشابك
   (Graessley 1980؛ de Gennes 1979) للمحاليل المركزة المتشابكة:
       η_sp = X + k_H·X² + B·X^b ,  X = c[η] ,  η0 = η_s·(1 + η_sp)
3. اعتماد اللزوجة على درجة الحرارة (أرهينيوس–أندراده):
       η0(T) = η0(Tref)·exp(Eₐ/R·(1/T − 1/Tref))
4. ترقق القص: نموذج Cross أو قانون القوة.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .constants import M_AGU, RHO_DOPE, arrhenius_factor

T_REF_C = 20.0

# ثوابت مُعايرة بحيث تعطي الظروف الافتراضية لزوجة من رتبة القيم المنشورة
# (محلول الفسكوز ≈ بضع إلى عشرات Pa·s). B معايرة تعليمية؛ k_H و b من رتبة القيم النموذجية.
HUGGINS_K = 0.4
ENTANGLE_EXP = 4.0           # أس التحجيم في النظام المتشابك (القيم المنشورة ≈ 3.5–4.7)
ENTANGLE_B = {"viscose": 0.0043, "cupro": 0.0043}
SOLVENT_VISC_20C = {"viscose": 2.0e-3, "cupro": 1.5e-3}   # Pa·s (افتراض: محلول مائي قلوي/أموني)
SOLVENT_EA = 16_000.0                                      # J/mol – قريب من قيمة الماء


def dp_to_molar_mass(dp: float) -> float:
    """الكتلة المولية التقريبية (g/mol) = DP × 162.14."""
    if dp <= 0:
        raise ValueError("درجة البلمرة يجب أن تكون موجبة")
    return dp * M_AGU


def intrinsic_viscosity_mL_g(dp: float) -> float:
    """[η] (mL/g) من DP بعلاقة SCAN-CM 15:88: DP^0.905 = 0.75[η]."""
    if dp <= 0:
        raise ValueError("درجة البلمرة يجب أن تكون موجبة")
    return dp ** 0.905 / 0.75


def dp_from_intrinsic_viscosity(eta_mL_g: float) -> float:
    return (0.75 * eta_mL_g) ** (1.0 / 0.905)


def mass_concentration_g_mL(conc_wt_pct: float, rho_dope: float = RHO_DOPE) -> float:
    """تحويل النسبة الوزنية إلى تركيز كتلي g/mL."""
    return conc_wt_pct / 100.0 * rho_dope / 1000.0


def solvent_viscosity(process: str, t_c: float) -> float:
    return SOLVENT_VISC_20C[process] * arrhenius_factor(-SOLVENT_EA, t_c, T_REF_C)


def zero_shear_viscosity(process: str, conc_wt_pct: float, dp: float, t_c: float,
                         ea_j_mol: float, extra_factor: float = 1.0) -> dict:
    """اللزوجة عند معدل قص صفري η0 (Pa·s) مع النتائج الوسيطة.

    extra_factor: معامل إضافي (مثلاً تأثير النضج في الفسكوز).
    """
    if conc_wt_pct <= 0:
        raise ValueError("التركيز يجب أن يكون موجباً")
    c = mass_concentration_g_mL(conc_wt_pct)
    eta_int = intrinsic_viscosity_mL_g(dp)
    overlap = c * eta_int                         # c[η] بلا أبعاد (درجة التداخل)
    eta_sp = overlap + HUGGINS_K * overlap ** 2 + ENTANGLE_B[process] * overlap ** ENTANGLE_EXP
    eta_s_ref = SOLVENT_VISC_20C[process]
    eta0_ref = eta_s_ref * (1.0 + eta_sp) * extra_factor
    # اللزوجة عند درجة الحرارة المطلوبة (طاقة التنشيط إشارتها موجبة → تقل اللزوجة بارتفاع الحرارة)
    temp_factor = arrhenius_factor(-ea_j_mol, t_c, T_REF_C)
    eta0 = eta0_ref * temp_factor
    return {
        "c_g_mL": c,
        "intrinsic_viscosity": eta_int,
        "overlap": overlap,
        "eta_sp": eta_sp,
        "eta0_ref": eta0_ref,
        "temp_factor": temp_factor,
        "eta0": eta0,
        "eta_solvent": solvent_viscosity(process, t_c),
        "regime": "مخفف" if overlap < 1 else ("شبه مخفف" if overlap < 10 else "مركّز ومتشابك"),
    }


@dataclass
class Rheology:
    """وصف ريولوجي لمحلول الغزل."""

    model: str          # "newtonian" | "power_law" | "cross"
    eta0: float         # Pa·s
    eta_inf: float      # Pa·s
    n: float            # أس الجريان
    lam: float          # s زمن الاسترخاء (Cross)

    @property
    def K(self) -> float:
        """معامل الاتساق لقانون القوة المكافئ عند القص العالي: K = η0·λ^(n−1)."""
        return self.eta0 * self.lam ** (self.n - 1.0)

    def viscosity(self, gamma_dot):
        g = np.maximum(np.asarray(gamma_dot, dtype=float), 1e-12)
        if self.model == "newtonian":
            return np.full_like(g, self.eta0)
        if self.model == "power_law":
            return self.K * g ** (self.n - 1.0)
        if self.model == "cross":
            return self.eta_inf + (self.eta0 - self.eta_inf) / (1.0 + (self.lam * g) ** (1.0 - self.n))
        raise ValueError(f"نموذج ريولوجي غير معروف: {self.model}")

    def stress(self, gamma_dot):
        g = np.asarray(gamma_dot, dtype=float)
        return self.viscosity(g) * g


def build_rheology(model: str, eta0: float, eta_solvent: float, n: float,
                   lam_ref: float, eta0_ref_state: float) -> Rheology:
    """يبني الوصف الريولوجي. زمن الاسترخاء يتناسب تقريبياً مع η0 (λ ∝ η0)،
    وهو تقريب شائع (مبدأ تراكب الزمن-الحرارة/التركيز)."""
    if n <= 0 or n > 1:
        raise ValueError("أس الجريان n يجب أن يكون في (0, 1]")
    lam = lam_ref * eta0 / eta0_ref_state
    return Rheology(model=model, eta0=eta0, eta_inf=min(eta_solvent, eta0 * 0.5), n=n, lam=lam)


def reference_eta0(process: str) -> float:
    """η0 عند الحالة المرجعية التي يُعرّف عندها λ المدخل (9 % ، DP=400 ، 20 °C)."""
    ref = {"viscose": (9.0, 400.0), "cupro": (8.0, 650.0)}[process]
    return zero_shear_viscosity(process, ref[0], ref[1], T_REF_C, 30_000.0)["eta0"]
