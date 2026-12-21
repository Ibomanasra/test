"""وحدة عملية الفسكوز (Viscose Process): المراحل الثماني، شرحها، ومنحنياتها الزمنية.

ملاحظة: المحتوى تعليمي ولا يتضمن وصفات تشغيلية أو كميات خلط عملية.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from core import chemical_models as chem
from core.physical_models import zero_shear_viscosity

STAGES = [
    {
        "id": "alkali", "title": "المرحلة 1: المعالجة القلوية (Steeping / Alkalization)",
        "icon": "🧪",
        "science": (
            "يُنقع السليلوز في محلول مركّز من هيدروكسيد الصوديوم. تخترق أيونات الصوديوم والماء "
            "المناطق غير البلورية ثم البلورية، فتنتفخ الألياف وتتحول البنية البلورية من السليلوز I "
            "إلى «سليلوز الصوديوم I» (Alkali Cellulose). يذوب جزء من الهيميسليلوز قصير السلاسل "
            "ويُزال مع القلوي الزائد بالعصر (Pressing). الهدف: جعل مجموعات الهيدروكسيل متاحة للتفاعل."
        ),
        "equations": ["alkalization"],
        "variables": ["naoh_conc", "steep_temp"],
        "effects": "زيادة تركيز NaOH فوق ≈ 12–14 % ترفع نسبة التحويل والانتفاخ؛ الحرارة الأعلى تُضعف الانتفاخ.",
    },
    {
        "id": "aging", "title": "المرحلة 2: التقطيع والتعتيق (Shredding & Ageing)",
        "icon": "⏳",
        "science": (
            "يُفتت السليلوز القلوي إلى فتات (Crumbs) لزيادة السطح، ثم يُترك للتعتيق في وجود الأكسجين. "
            "تحدث أكسدة قلوية تُقصّر السلاسل عشوائياً فتنخفض درجة البلمرة إلى المستوى المطلوب "
            "للحصول على لزوجة مناسبة للغزل. نمذجنا ذلك بمعادلة إكنستام: 1/DP = 1/DP₀ + k·t ، "
            "مع اعتماد k على الحرارة وفق أرهينيوس."
        ),
        "equations": [],
        "variables": ["aging_time", "aging_temp"],
        "effects": "زمن أطول أو حرارة أعلى ← درجة بلمرة أقل ← لزوجة أقل ومتانة أقل للألياف.",
    },
    {
        "id": "xanth", "title": "المرحلة 3: الزانثاتة (Xanthation)",
        "icon": "⚗️",
        "science": (
            "يتفاعل السليلوز القلوي مع ثاني كبريتيد الكربون CS₂ مكوّناً زانثات السليلوز الصوديومية "
            "(Cellulose Xanthate) ذات اللون البرتقالي. يُعبّر عن درجة الاستبدال بقيمة γ "
            "(عدد مجموعات الزانثات لكل 100 وحدة غلوكوز). يُستهلك جزء من CS₂ في تفاعلات جانبية "
            "تنتج تريثيوكربونات الصوديوم وهي سبب اللون البرتقالي/الأصفر."
        ),
        "equations": ["xanthation", "byproduct"],
        "variables": ["cs2_charge", "xanthation_time", "xanthation_temp"],
        "effects": "زيادة CS₂ والزمن ترفع γ وتحسن الذوبان؛ الحرارة الأعلى تسرّع التفاعل لكنها تزيد النواتج الجانبية.",
    },
    {
        "id": "dissolve", "title": "المرحلة 4: الإذابة (Dissolution)",
        "icon": "💧",
        "science": (
            "تُذاب الزانثات في محلول مخفف من هيدروكسيد الصوديوم فيتكوّن «محلول الفسكوز» "
            "وهو محلول بوليمري لزج غير نيوتوني. تعتمد لزوجته على تركيز السليلوز ودرجة البلمرة "
            "والحرارة. نسبة الذوبان تعتمد على γ: القيم المنخفضة تترك جسيمات هلامية تسد المرشحات."
        ),
        "equations": [],
        "variables": ["cellulose_conc", "dope_temp"],
        "effects": "التركيز الأعلى يرفع اللزوجة بقوة (η0 ∝ c⁴ تقريباً في النظام المتشابك).",
    },
    {
        "id": "ripen", "title": "المرحلة 5: النضج (Ripening)",
        "icon": "🕰️",
        "science": (
            "يُترك المحلول عند حرارة مضبوطة مع الترشيح وإزالة الفقاعات. تتحلل بعض مجموعات الزانثات "
            "وتُعاد توزيعها فتنخفض γ ويصبح المحلول أسهل تخثراً. تنخفض اللزوجة في البداية ثم ترتفع "
            "عند النضج الزائد مع خطر التهلّم. منحنى اللزوجة هنا نوعي توضيحي."
        ),
        "equations": [],
        "variables": ["ripening_time", "ripening_temp"],
        "effects": "نضج أطول ← γ أقل ← تخثر أسرع في الحمام؛ النضج الزائد ← تهلّم وعدم استقرار.",
    },
    {
        "id": "spin", "title": "المرحلة 6: الغزل الرطب (Wet Spinning)",
        "icon": "🧵",
        "science": (
            "يُدفع المحلول بمضخة قياس عبر مرشحات ثم عبر فوهة غزل (Spinneret) بها آلاف الثقوب الدقيقة "
            "المغمورة في حمام الترسيب. فرق الضغط عبر الثقوب يحدده معدل التدفق واللزوجة وأبعاد الثقب "
            "(هاغن-بوازوي للسائل النيوتوني، وتصحيح رابينوفيتش للسائل المترقق بالقص)."
        ),
        "equations": [],
        "variables": ["flow_rate", "hole_diameter", "supply_pressure", "n_holes"],
        "effects": "قطر أصغر أو تدفق أعلى أو لزوجة أعلى ← فرق ضغط أكبر وإجهاد قص أعلى.",
    },
    {
        "id": "coag", "title": "المرحلة 7: حمام الترسيب وإعادة التكوين (Coagulation & Regeneration)",
        "icon": "🛁",
        "science": (
            "حمام مولر (Müller bath) يحتوي حمض الكبريتيك وكبريتات الصوديوم وكبريتات الزنك. "
            "الملح يُخثّر الخيط فيزيائياً (سحب الماء)، والحمض يعادل القلوي ويحلل الزانثات معيداً "
            "السليلوز (سليلوز II) مع تحرير CS₂. الزنك يبطئ إعادة التكوين ويسمح بسحب أكبر "
            "ويؤثر في تكوين القشرة (Skin) – ومن هنا المقطع المسنن للفسكوز."
        ),
        "equations": ["regeneration", "neutralization", "trithio_acid"],
        "variables": ["bath_temp", "bath_acid", "bath_salt", "bath_zinc", "bath_length"],
        "effects": "حرارة وحمض أعلى ← إعادة تكوين أسرع؛ الزنك ← إعادة تكوين أبطأ وقشرة أسمك.",
    },
    {
        "id": "finish", "title": "المرحلة 8: السحب والغسل والتجفيف (Stretching, Washing, Drying)",
        "icon": "🌀",
        "science": (
            "يُسحب الخيط وهو في الحالة الهلامية (السحب اللدن) فتتوجه سلاسل السليلوز باتجاه محور الليف، "
            "فترتفع المتانة وتقل الاستطالة. ثم يُغسل لإزالة الحمض والأملاح ومركبات الكبريت، "
            "ويُعالج بالتبييض/التشطيب ويُجفف. أثناء التجفيف ينكمش الليف ويتكوّن تبلور السليلوز II."
        ),
        "equations": [],
        "variables": ["takeup_speed", "draw_ratio"],
        "effects": "نسبة سحب أعلى ← توجه أعلى ← متانة أعلى واستطالة أقل (حتى حد الانقطاع).",
    },
]


def stage_timeseries(p: dict) -> dict[str, pd.DataFrame]:
    """منحنيات زمنية محسوبة لكل مرحلة كيميائية في الفسكوز."""
    raw = chem.RAW_MATERIALS[p["raw_material"]]
    out: dict[str, pd.DataFrame] = {}
    # 1) القلونة مقابل التركيز + الزمن
    conc = np.linspace(5, 30, 60)
    out["alkali_conc"] = pd.DataFrame({
        "تركيز NaOH (%)": conc,
        "نسبة التحويل إلى سليلوز قلوي": [chem.alkalization(c, p["steep_temp"])["conversion"] for c in conc],
        "درجة الانتفاخ (نسبية)": [chem.alkalization(c, p["steep_temp"])["swelling"] for c in conc],
    })
    alk = chem.alkalization(p["naoh_conc"], p["steep_temp"])
    t = np.linspace(0, 1.5, 60)
    out["alkali_time"] = pd.DataFrame({"الزمن (ساعة)": t, "نسبة التحويل": alk["conversion"] * (1 - np.exp(-t / 0.2))})
    # 2) التعتيق
    t_age = np.linspace(0, max(p["aging_time"] * 1.5, 12), 100)
    temps = sorted({p["aging_temp"] - 10, p["aging_temp"], p["aging_temp"] + 10})
    df = pd.DataFrame({"الزمن (ساعة)": t_age})
    for T in temps:
        df[f"DP عند {T:.0f}°C"] = chem.ekenstam_dp(raw["dp0"], chem.aging_rate(T, alk["conversion"]), t_age)
    out["aging"] = df
    # 3) الزانثاتة
    t_x = np.linspace(0, max(p["xanthation_time"] * 2, 3), 100)
    xa = chem.xanthation(p["cs2_charge"], t_x, p["xanthation_temp"])
    out["xanth"] = pd.DataFrame({"الزمن (ساعة)": t_x, "قيمة γ": xa["gamma"],
                                 "الحد الأقصى γ_max": np.full_like(t_x, xa["gamma_max"])})
    gamma_x = float(chem.xanthation(p["cs2_charge"], p["xanthation_time"], p["xanthation_temp"])["gamma"])
    # 4) الإذابة: اللزوجة مقابل التركيز
    dp_spin = float(chem.ekenstam_dp(raw["dp0"], chem.aging_rate(p["aging_temp"], alk["conversion"]), p["aging_time"]))
    cs = np.linspace(4, 13, 60)
    out["dissolve"] = pd.DataFrame({
        "تركيز السليلوز (%)": cs,
        "اللزوجة η0 (Pa·s)": [zero_shear_viscosity("viscose", c, dp_spin, p["dope_temp"], p["ea_visc"] * 1000)["eta0"] for c in cs],
    })
    gs = np.linspace(0, 60, 80)
    out["solubility"] = pd.DataFrame({"قيمة γ": gs, "نسبة الذوبان": [chem.dissolution_viscose(g)["solubility"] for g in gs]})
    # 5) النضج
    t_r = np.linspace(0, max(p["ripening_time"] * 2.5, 48), 150)
    rip = chem.ripening(gamma_x, t_r, p["ripening_temp"])
    out["ripen"] = pd.DataFrame({"الزمن (ساعة)": t_r, "قيمة γ": rip["gamma"],
                                 "معامل اللزوجة النسبي (نوعي)": rip["visc_factor"], "درجة النضج": rip["ripeness"]})
    return out


def timeline(p: dict) -> pd.DataFrame:
    """مخطط زمني تقريبي للعملية (بالساعات) – زمن الغزل والحمام مهمل بالمقارنة."""
    rows = [
        ("المعالجة القلوية", 0, 1.0),
        ("العصر والتقطيع", 1.0, 1.0),
        ("التعتيق", 2.0, p["aging_time"]),
        ("الزانثاتة", 2.0 + p["aging_time"], p["xanthation_time"]),
        ("الإذابة", 2.0 + p["aging_time"] + p["xanthation_time"], 2.0),
        ("النضج والترشيح", 4.0 + p["aging_time"] + p["xanthation_time"], p["ripening_time"]),
    ]
    t_end = rows[-1][1] + rows[-1][2]
    rows += [("الغزل والترسيب", t_end, 0.5), ("الغسل والتجفيف", t_end + 0.5, 2.0)]
    return pd.DataFrame(rows, columns=["المرحلة", "البداية (ساعة)", "المدة (ساعة)"])
