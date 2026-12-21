"""وحدة طريقة النحاس والأمونيا (Cupro / Cuprammonium Process).

مستقلة تماماً عن الفسكوز: لا زانثاتة ولا CS₂؛ المذيب هو كاشف شفايتزر،
والغزل بطريقة «الغزل مع الشد» في ماء دافئ ثم حمام حمضي مخفف لإزالة النحاس.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import chemical_models as chem
from core.physical_models import zero_shear_viscosity

STEPS = [
    ("السليلوز كمادة خام", "يُستخدم تقليدياً زغب القطن (Cotton Linters) عالي النقاوة، ويمكن استخدام لب خشب عالي ألفا-سليلوز."),
    ("معقد النحاس والأمونيا", "يتكون من تفاعل هيدروكسيد النحاس(II) مع الأمونيا معقداً أزرق داكناً هو رباعي أمين النحاس."),
    ("كاشف شفايتزر (Schweizer's Reagent)", "اكتشفه ماتياس إدوارد شفايتزر عام 1857: [Cu(NH₃)₄(H₂O)₂](OH)₂ وهو من أقدم مذيبات السليلوز المعروفة."),
    ("إذابة السليلوز", "يرتبط النحاس بمجموعتي الهيدروكسيل المتجاورتين (C2 و C3) في وحدة الغلوكوز بعد نزع بروتونهما، فيتكوّن معقد مخلبي يكسر الروابط الهيدروجينية بين السلاسل فتذوب."),
    ("تكوين المحلول", "محلول أزرق لزج حساس للأكسجين والضوء: يؤدي الأكسجين إلى تكسير السلاسل وخفض درجة البلمرة، لذلك يُحمى المحلول عادة من الهواء."),
    ("مرور المحلول عبر فوهة الغزل", "ثقوب أكبر نسبياً من الفسكوز؛ يخرج المحلول إلى ماء دافئ منخفض العسر داخل قمع غزل (Funnel)."),
    ("عملية الترسيب مع الشد", "يتخثر الخيط ببطء في الماء فيمكن شده بنسبة كبيرة جداً (عشرات المرات) أثناء نزوله في القمع – ولهذا تنتج الكوبرو شعيرات دقيقة جداً."),
    ("إعادة تكوين السليلوز", "في حمام حمضي مخفف يتفكك معقد النحاس وتُزال أيونات النحاس والأمونيا فيعود السليلوز (سليلوز II)."),
    ("غسل الألياف", "تُغسل الألياف لإزالة بقايا النحاس والحمض؛ ويُسترجع النحاس والأمونيا صناعياً لأسباب اقتصادية وبيئية."),
    ("الخصائص النهائية", "ألياف ناعمة جداً ذات لمعان حريري، مقطع دائري تقريباً بلا قشرة واضحة، امتصاص رطوبة عالٍ، ومتانة متوسطة."),
]

FLOW = ["السليلوز", "محلول النحاس والأمونيا", "إذابة السليلوز", "محلول السليلوز", "فوهة الغزل", "حمام الترسيب", "ألياف الكوبرو"]

NOTE = ("المعادلة المؤكدة هنا هي تكوين المعقد الأميني للنحاس. أما بنية معقد النحاس-السليلوز "
        "فتُعرض كتمثيل تعليمي مبسط (ربط النحاس بمجموعتي OH عند C2/C3)، وليست معادلة جزيئية كاملة موزونة.")


def stage_timeseries(p: dict) -> dict[str, pd.DataFrame]:
    raw = chem.RAW_MATERIALS[p["raw_material"]]
    out = {}
    r = np.linspace(0.05, 1.6, 80)
    temps = sorted({max(0, p["dissolution_temp"] - 10), p["dissolution_temp"], p["dissolution_temp"] + 10})
    df = pd.DataFrame({"النسبة Cu:AGU": r})
    for T in temps:
        df[f"نسبة الإذابة عند {T:.0f}°C"] = [chem.dissolution_cupro(x, T)["solubility"] for x in r]
    out["dissolution"] = df
    t = np.linspace(0, max(p["dissolution_time"] * 3, 12), 120)
    df2 = pd.DataFrame({"الزمن (ساعة)": t})
    for o in sorted({0.0, p["oxygen_exposure"], min(1.0, p["oxygen_exposure"] + 0.4)}):
        df2[f"DP عند تعرض أكسجيني {o:.2f}"] = chem.ekenstam_dp(raw["dp0"], chem.cupro_degradation_rate(o, p["dissolution_temp"]), t)
    out["degradation"] = df2
    dp = float(chem.ekenstam_dp(raw["dp0"], chem.cupro_degradation_rate(p["oxygen_exposure"], p["dissolution_temp"]), p["dissolution_time"]))
    cs = np.linspace(3, 12, 60)
    out["viscosity"] = pd.DataFrame({"تركيز السليلوز (%)": cs,
                                     "اللزوجة η0 (Pa·s)": [zero_shear_viscosity("cupro", c, dp, p["dope_temp"], p["ea_visc"] * 1000)["eta0"] for c in cs]})
    return out
