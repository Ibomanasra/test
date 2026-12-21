"""تعريف متغيرات المحاكاة ونطاقاتها والتحقق من صحة المدخلات.

لكل متغير:
* نطاق صلب (hard): خارج هذا النطاق تُرفض القيمة برسالة خطأ عربية.
* نطاق نموذجي (typ): النطاق الذي صُممت/عُيّرت النماذج المبسطة ضمنه؛
  خارجه تُحسب النتيجة لكن مع تحذير بأنها خارج نطاق صلاحية النموذج.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any


class ValidationError(ValueError):
    """خطأ في المدخلات مع رسائل عربية."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("؛ ".join(errors))


@dataclass(frozen=True)
class ParamSpec:
    key: str
    label: str            # الاسم العربي (مع المصطلح الإنجليزي)
    unit: str
    hard_min: float
    hard_max: float
    typ_min: float
    typ_max: float
    default: dict         # {"viscose": x, "cupro": y}
    step: float
    group: str
    processes: tuple = ("viscose", "cupro")
    help: str = ""
    typ_by_process: dict = field(default_factory=dict)  # نطاق نموذجي مختلف لكل طريقة

    def typ_range(self, process: str) -> tuple[float, float]:
        return self.typ_by_process.get(process, (self.typ_min, self.typ_max))


G_CHEM_V = "المعالجة الكيميائية – الفسكوز"
G_CHEM_C = "المعالجة الكيميائية – الكوبرو"
G_DOPE = "محلول الغزل"
G_SPIN = "الغزل والتدفق"
G_BATH = "حمام الترسيب"
G_DRAW = "السحب"
G_RHEO = "النموذج الريولوجي (متقدم)"

PARAM_SPECS: list[ParamSpec] = [
    # ---------------- الفسكوز: المعالجة الكيميائية ----------------
    ParamSpec("naoh_conc", "تركيز هيدروكسيد الصوديوم للنقع (NaOH Steeping)", "% وزناً", 5, 30, 16, 20,
              {"viscose": 18.0, "cupro": 18.0}, 0.5, G_CHEM_V, ("viscose",),
              "يتحكم في تحويل السليلوز إلى سليلوز قلوي (Alkali Cellulose)."),
    ParamSpec("steep_temp", "درجة حرارة النقع القلوي", "°C", 5, 70, 18, 50,
              {"viscose": 30.0, "cupro": 30.0}, 1, G_CHEM_V, ("viscose",)),
    ParamSpec("aging_time", "زمن التعتيق (Pre-ripening / Ageing)", "ساعة", 0, 96, 0, 72,
              {"viscose": 30.0, "cupro": 30.0}, 1, G_CHEM_V, ("viscose",),
              "خلاله تنخفض درجة البلمرة بالأكسدة القلوية."),
    ParamSpec("aging_temp", "درجة حرارة التعتيق", "°C", 5, 70, 18, 50,
              {"viscose": 28.0, "cupro": 28.0}, 1, G_CHEM_V, ("viscose",)),
    ParamSpec("cs2_charge", "نسبة ثاني كبريتيد الكربون CS₂ (نسبةً إلى السليلوز)", "% وزناً", 10, 60, 25, 40,
              {"viscose": 32.0, "cupro": 32.0}, 0.5, G_CHEM_V, ("viscose",)),
    ParamSpec("xanthation_time", "زمن الزانثاتة (Xanthation)", "ساعة", 0.1, 6, 1, 3,
              {"viscose": 1.5, "cupro": 1.5}, 0.1, G_CHEM_V, ("viscose",)),
    ParamSpec("xanthation_temp", "درجة حرارة الزانثاتة", "°C", 10, 45, 20, 35,
              {"viscose": 28.0, "cupro": 28.0}, 1, G_CHEM_V, ("viscose",)),
    ParamSpec("ripening_time", "زمن النضج (Ripening)", "ساعة", 0, 120, 6, 48,
              {"viscose": 24.0, "cupro": 24.0}, 1, G_CHEM_V, ("viscose",)),
    ParamSpec("ripening_temp", "درجة حرارة النضج", "°C", 0, 40, 10, 25,
              {"viscose": 18.0, "cupro": 18.0}, 1, G_CHEM_V, ("viscose",)),
    # ---------------- الكوبرو: المعالجة الكيميائية ----------------
    ParamSpec("cu_ratio", "النسبة المولية نحاس : وحدة غلوكوز (Cu:AGU)", "mol/mol", 0.05, 1.6, 0.5, 1.2,
              {"viscose": 0.9, "cupro": 0.9}, 0.05, G_CHEM_C, ("cupro",),
              "قيمة نموذجية تعليمية للتحكم في نسبة الإذابة؛ ليست وصفة تشغيلية."),
    ParamSpec("dissolution_temp", "درجة حرارة الإذابة في محلول النحاس والأمونيا", "°C", 0, 40, 2, 20,
              {"viscose": 10.0, "cupro": 10.0}, 1, G_CHEM_C, ("cupro",)),
    ParamSpec("dissolution_time", "زمن الإذابة", "ساعة", 0.2, 24, 1, 8,
              {"viscose": 3.0, "cupro": 3.0}, 0.1, G_CHEM_C, ("cupro",)),
    ParamSpec("oxygen_exposure", "مؤشر التعرض للأكسجين (نسبي)", "0–1", 0, 1, 0, 0.5,
              {"viscose": 0.2, "cupro": 0.2}, 0.05, G_CHEM_C, ("cupro",),
              "محاليل النحاس والأمونيا للسليلوز حساسة للأكسجين الذي يخفض درجة البلمرة."),
    # ---------------- المحلول ----------------
    ParamSpec("cellulose_conc", "تركيز السليلوز في المحلول (Concentration)", "% وزناً", 2, 15, 6, 11,
              {"viscose": 9.0, "cupro": 8.0}, 0.1, G_DOPE),
    ParamSpec("dope_temp", "درجة حرارة المحلول (Temperature)", "°C", 0, 80, 12, 40,
              {"viscose": 20.0, "cupro": 20.0}, 0.5, G_DOPE),
    # ---------------- الغزل ----------------
    ParamSpec("supply_pressure", "ضغط التغذية المقاس (Gauge Pressure)", "bar(g)", 0.05, 120, 0.3, 60,
              {"viscose": 2.0, "cupro": 1.0}, 0.05, G_SPIN, help="يُستخدم في نمط التحكم بالضغط."),
    ParamSpec("flow_rate", "معدل التدفق لكل ثقب (Flow Rate)", "mL/min", 0.002, 3.0, 0.02, 0.8,
              {"viscose": 0.08, "cupro": 0.13}, 0.002, G_SPIN, help="يُستخدم في نمط مضخة القياس (Gear Pump)."),
    ParamSpec("hole_diameter", "قطر ثقب فوهة الغزل (Spinneret Diameter)", "µm", 20, 1200, 40, 100,
              {"viscose": 60.0, "cupro": 250.0}, 1, G_SPIN,
              typ_by_process={"viscose": (40, 100), "cupro": (100, 900)}),
    ParamSpec("ld_ratio", "نسبة طول القناة إلى قطرها L/D", "-", 0.5, 20, 1, 5,
              {"viscose": 1.5, "cupro": 1.5}, 0.1, G_SPIN),
    ParamSpec("n_holes", "عدد ثقوب الفوهة", "ثقب", 1, 60000, 1, 30000,
              {"viscose": 1000, "cupro": 100}, 1, G_SPIN),
    ParamSpec("filter_resistance", "مقاومة المرشح والتوزيع (Darcy)", "×10¹⁰ m⁻³", 0, 20, 0, 5,
              {"viscose": 1.0, "cupro": 1.0}, 0.1, G_SPIN),
    # ---------------- حمام الترسيب ----------------
    ParamSpec("bath_temp", "درجة حرارة حمام الترسيب", "°C", 5, 95, 35, 60,
              {"viscose": 50.0, "cupro": 38.0}, 1, G_BATH,
              typ_by_process={"viscose": (40, 60), "cupro": (25, 45)}),
    ParamSpec("bath_acid", "تركيز حمض الكبريتيك في الحمام (H₂SO₄)", "% وزناً", 0, 25, 1, 13,
              {"viscose": 10.0, "cupro": 3.0}, 0.1, G_BATH,
              "في الكوبرو: يمثّل الحمام الحمضي الثاني لإزالة النحاس واستكمال إعادة التكوين.",
              typ_by_process={"viscose": (7, 13), "cupro": (1, 6)}),
    ParamSpec("bath_salt", "تركيز كبريتات الصوديوم (Na₂SO₄)", "% وزناً", 0, 30, 14, 25,
              {"viscose": 20.0, "cupro": 0.0}, 0.5, G_BATH, ("viscose",)),
    ParamSpec("bath_zinc", "تركيز كبريتات الزنك (ZnSO₄)", "% وزناً", 0, 6, 0, 3,
              {"viscose": 1.0, "cupro": 0.0}, 0.1, G_BATH, ("viscose",)),
    ParamSpec("bath_length", "طول مسار الخيط في الحمام", "m", 0.02, 5, 0.1, 1.5,
              {"viscose": 0.5, "cupro": 1.0}, 0.01, G_BATH),
    ParamSpec("immersion_depth", "عمق الفوهة تحت سطح الحمام", "m", 0.0, 1.5, 0.02, 0.5,
              {"viscose": 0.1, "cupro": 0.1}, 0.01, G_BATH),
    # ---------------- السحب ----------------
    ParamSpec("takeup_speed", "سرعة السحب / اللف (Drawing Speed)", "m/min", 1, 400, 20, 150,
              {"viscose": 50.0, "cupro": 100.0}, 1, G_DRAW),
    ParamSpec("draw_ratio", "نسبة السحب اللدن (Plastic Stretch)", "-", 1.0, 3.0, 1.0, 1.8,
              {"viscose": 1.3, "cupro": 1.0}, 0.01, G_DRAW),
    # ---------------- الريولوجيا ----------------
    ParamSpec("flow_index", "أس سلوك الجريان n (Flow Index)", "-", 0.15, 1.0, 0.35, 0.85,
              {"viscose": 0.55, "cupro": 0.5}, 0.01, G_RHEO),
    ParamSpec("relaxation_time", "زمن الاسترخاء المرجعي λ (Cross)", "s", 0.0001, 2.0, 0.002, 0.3,
              {"viscose": 0.02, "cupro": 0.03}, 0.0001, G_RHEO),
    ParamSpec("ea_visc", "طاقة تنشيط الجريان Eₐ (Viscous Flow)", "kJ/mol", 5, 80, 20, 50,
              {"viscose": 35.0, "cupro": 30.0}, 1, G_RHEO),
]

SPEC_BY_KEY = {s.key: s for s in PARAM_SPECS}

CHOICES = {
    "process": {"viscose": "الفسكوز (Viscose)", "cupro": "الكوبرو – النحاس والأمونيا (Cupro)"},
    "raw_material": {
        "wood_pulp": "لب الخشب المذاب (Dissolving Wood Pulp)",
        "cotton_linters": "زغب القطن (Cotton Linters)",
        "bamboo_pulp": "لب الخيزران (Bamboo Pulp)",
    },
    "rheology_model": {
        "cross": "نموذج Cross (ترقق بالقص مع هضبة نيوتونية)",
        "power_law": "قانون القوة (Power-Law)",
        "newtonian": "نيوتوني – هاغن-بوازوي (Hagen–Poiseuille)",
    },
    "pressure_mode": {
        "flow": "التحكم بالتدفق (مضخة قياس Gear Pump)",
        "pressure": "التحكم بالضغط (ضغط تغذية ثابت)",
    },
}

CHOICE_DEFAULTS = {
    "viscose": {"process": "viscose", "raw_material": "wood_pulp", "rheology_model": "cross", "pressure_mode": "flow"},
    "cupro": {"process": "cupro", "raw_material": "cotton_linters", "rheology_model": "cross", "pressure_mode": "flow"},
}


def default_params(process: str = "viscose") -> dict[str, Any]:
    if process not in CHOICES["process"]:
        raise ValidationError([f"طريقة التصنيع غير معروفة: {process}"])
    p: dict[str, Any] = dict(CHOICE_DEFAULTS[process])
    for s in PARAM_SPECS:
        p[s.key] = s.default[process]
    return p


def validate_params(params: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """يتحقق من المدخلات ويعيد (المعاملات المنظفة، قائمة التحذيرات).

    يرفع ValidationError عند وجود قيم غير صالحة (نوع خاطئ، NaN، خارج النطاق الصلب).
    """
    errors: list[str] = []
    warnings: list[str] = []
    process = params.get("process", "viscose")
    if process not in CHOICES["process"]:
        raise ValidationError([f"طريقة التصنيع غير معروفة: «{process}». الخيارات: الفسكوز أو الكوبرو."])
    clean = default_params(process)
    for k in ("raw_material", "rheology_model", "pressure_mode"):
        v = params.get(k, clean[k])
        if v not in CHOICES[k]:
            errors.append(f"قيمة غير صالحة للحقل «{k}»: {v}")
        else:
            clean[k] = v
    for s in PARAM_SPECS:
        if s.key not in params:
            continue
        raw = params[s.key]
        try:
            v = float(raw)
        except (TypeError, ValueError):
            errors.append(f"«{s.label}»: القيمة «{raw}» ليست رقماً.")
            continue
        if math.isnan(v) or math.isinf(v):
            errors.append(f"«{s.label}»: القيمة غير معرّفة (NaN/∞).")
            continue
        if v < s.hard_min or v > s.hard_max:
            errors.append(
                f"«{s.label}» = {v:g} {s.unit} خارج النطاق المسموح [{s.hard_min:g} – {s.hard_max:g}]."
            )
            continue
        clean[s.key] = v
        if process in s.processes:
            lo, hi = s.typ_range(process)
            if v < lo or v > hi:
                warnings.append(
                    f"«{s.label}» = {v:g} {s.unit} خارج النطاق النموذجي [{lo:g} – {hi:g}]؛ "
                    "النتائج استقراء خارج نطاق معايرة النموذج ويجب التعامل معها بحذر."
                )
    clean["n_holes"] = int(round(clean["n_holes"]))
    if errors:
        raise ValidationError(errors)
    return clean, warnings
