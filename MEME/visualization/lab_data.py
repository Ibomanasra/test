"""واجهة البيانات بين محرك الحسابات (Python) والمختبر ثلاثي الأبعاد (Three.js).

المحرك العلمي هو المصدر الوحيد للقيم: هذه الوحدة تجمع نتائجه في «حزمة مختبر» JSON:
- مراحل الطريقة (الفسكوز 11 مرحلة، الكوبرو 8 مراحل) مع سلاسل القيم المحسوبة لكل مؤشر.
- مسوحات (sweeps) محسوبة مسبقاً لعناصر التحكم داخل المشهد (حرارة التفاعل، التدفق، الضغط، حرارة الحمام)
  يستخدمها العارض بالاستيفاء الخطي بين نقاط محسوبة فعلاً، ولا يحسب أي قيمة علمية بنفسه.
- ميزان الكتلة، وبيانات المجهر، وكتالوج المواد الافتراضية مع تحذيرات السلامة (بلا كميات أو وصفات).
"""
from __future__ import annotations

import numpy as np

from core import chemical_models as chem
from core.physical_models import zero_shear_viscosity
from core.simulation_engine import run_simulation
from core.validation import SPEC_BY_KEY, ValidationError, default_params

N = 48
ATM = 1.01325


def _r(a, nd=4):
    return [None if (x is None or not np.isfinite(x)) else round(float(x), nd) for x in np.asarray(a, dtype=float)]


def _grid(key: str, proc: str, cur: float, n: int = 5) -> list[float]:
    lo, hi = SPEC_BY_KEY[key].typ_range(proc)
    g = np.unique(np.r_[np.linspace(lo, hi, n), cur])
    return [round(float(x), 4) for x in g]


def _resample(x, y, n=N):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 2 or x[-1] == x[0]:
        return np.full(n, y[-1] if len(y) else 0.0)
    return np.interp(np.linspace(x[0], x[-1], n), x, y)


# ---------------------------------------------------------------- المواد الافتراضية (بلا كميات)
HAZ = {
    "naoh": "قلوي كاوٍ: حروق شديدة للجلد والعين، ويطلق حرارة عند الذوبان.",
    "cs2": "شديد الاشتعال والتطاير وسام للجهاز العصبي؛ يُستخدم صناعياً في أنظمة مغلقة فقط.",
    "acid": "حمض أكّال قوي؛ في حمام الفسكوز يتحرر H₂S السام و CS₂.",
    "nh3": "مهيّج للعين والجهاز التنفسي، أكّال بتركيز عالٍ.",
    "cu": "مركبات النحاس ضارة وسامة للأحياء المائية؛ تُسترجع ولا تُصرف.",
}
MATERIALS = {
    "viscose": {
        "pulp": {"name": "لب السليلوز (صفائح)", "color": "#efe9dc", "haz": None, "kind": "solid"},
        "naoh": {"name": "محلول هيدروكسيد الصوديوم (للقلونة)", "color": "#dbeafe", "haz": "naoh", "kind": "liquid"},
        "cs2": {"name": "ثاني كبريتيد الكربون CS₂", "color": "#fef9c3", "haz": "cs2", "kind": "liquid"},
        "naoh_dil": {"name": "هيدروكسيد الصوديوم المخفف (للإذابة)", "color": "#e0f2fe", "haz": "naoh", "kind": "liquid"},
        "bath": {"name": "حمام H₂SO₄ + Na₂SO₄ + ZnSO₄", "color": "#bae6fd", "haz": "acid", "kind": "liquid"},
        "water": {"name": "ماء الغسل", "color": "#e0f2fe", "haz": None, "kind": "liquid"},
    },
    "cupro": {
        "linters": {"name": "زغب القطن (Cotton Linters)", "color": "#f8fafc", "haz": None, "kind": "solid"},
        "cuoh2": {"name": "هيدروكسيد النحاس(II) Cu(OH)₂", "color": "#7dd3fc", "haz": "cu", "kind": "solid"},
        "nh3": {"name": "محلول الأمونيا NH₃", "color": "#e0f2fe", "haz": "nh3", "kind": "liquid"},
        "water_warm": {"name": "ماء دافئ (قمع الغزل)", "color": "#cffafe", "haz": None, "kind": "liquid"},
        "acid_dil": {"name": "حمض مخفف (إزالة النحاس)", "color": "#e0f2fe", "haz": "acid", "kind": "liquid"},
        "water": {"name": "ماء الغسل", "color": "#e0f2fe", "haz": None, "kind": "liquid"},
    },
}


def _hazards(proc: str, stages: list) -> dict:
    """تحذيرات المواد المستخدمة في هذه الطريقة فقط (لا خلط بين الفسكوز والكوبرو)."""
    used = {m["haz"] for m in MATERIALS[proc].values() if m["haz"]} | {h for s in stages for h in s["haz"]}
    out = {k: HAZ[k] for k in used}
    if proc == "cupro" and "acid" in out:
        out["acid"] = "حمض مخفف أكّال للجلد والعين؛ يُتعامل معه بنظارات وقفازات واقية."
    return out


def _stage(id_, title, sub, eq, cam, actions, before, change, after, why, mol, micro, **kw):
    d = {"id": id_, "title": title, "sub": sub, "eq": eq, "cam": cam, "actions": actions, "before": before,
         "change": change, "after": after, "why": why, "mol": mol, "micro": micro, "eqs": [], "events": [],
         "T": None, "P": None, "V": None, "X": None, "chart": None, "sweep": None, "haz": []}
    d.update(kw)
    return d


def _ser(label, unit, lo, hi, s):
    return {"label": label, "unit": unit, "min": lo, "max": hi, "s": _r(s)}


def _flow_sweep(p: dict, key: str, values: list[float]) -> dict:
    rows = []
    for v in values:
        q = dict(p)
        q[key] = float(v)
        if key == "supply_pressure":
            q["pressure_mode"] = "pressure"
        try:
            r = run_simulation(q, with_profiles=False)
        except (ValidationError, ValueError):
            continue
        fl, fb = r["flow"], r["fiber"]
        rows.append({"x": float(v), "Q": fl["Q_hole"] * 6e7, "Pb": fl["p_before_abs"] / 1e5, "Pa": fl["p_after_abs"] / 1e5,
                     "Pg": fl["p_before_gauge"] / 1e5, "dP": fl["dp_capillary"] / 1e5, "v0": fb["v0"] * 60,
                     "eta": r["solution"]["eta0"], "tau": fl["tau_w"] / 1000, "Re": fl["reynolds"], "dtex": fb["dtex"],
                     "dia": fb["diameter_um"], "ss": fb["spin_stretch"], "score": r["stability"]["score"]})
    return {"key": key, "rows": rows}


def build_lab(res: dict) -> dict:
    p, proc = res["params"], res["process"]
    ch, sol, fl, fb = res["chemistry"], res["solution"], res["flow"], res["fiber"]
    raw = chem.RAW_MATERIALS[p["raw_material"]]
    eta0 = sol["eta0"]
    st = []
    u = np.linspace(0, 1, N)
    ramp = lambda a, b, k=5.0: a + (b - a) * (1 - np.exp(-k * u)) / (1 - np.exp(-k))

    if proc == "viscose":
        st.append(_stage("raw", "السليلوز الأولي", "Dissolving pulp", "pulp", "chem", [{"a": "inspect", "eq": "pulp"}],
                         "صفائح لب سليلوز جافة (ألفا-سليلوز عالٍ).", "لا تفاعل – فحص المادة الخام.", f"DP₀ ≈ {raw['dp0']:.0f}",
                         "درجة البلمرة الابتدائية تحدد لاحقاً لزوجة المحلول ومتانة الليف.", "cellulose", "fibrils",
                         X=_ser("درجة البلمرة DP₀", "DP", 0, 2000, ramp(0, raw["dp0"])), T=None, P=None,
                         chart={"label": "نقاوة ألفا-سليلوز (%) – قيمة مرجعية", "x": _r(u, 3), "xl": "—", "y": _r(ramp(0, raw["alpha"] * 100), 2)},
                         eqs=["(C₆H₁₀O₅)ₙ – سلسلة β-1,4-غلوكان"],
                         events=[[0.05, f"فحص اللب: DP₀ ≈ {raw['dp0']:.0f}، ألفا-سليلوز {raw['alpha'] * 100:.1f}%"]]))
        grid = _grid("steep_temp", proc, p["steep_temp"])
        t1 = np.linspace(0, 1.0, N)
        conv_g = [chem.alkalization(p["naoh_conc"], T)["conversion"] * (1 - np.exp(-t1 / 0.2)) * 100 for T in grid]
        alk = chem.alkalization(p["naoh_conc"], p["steep_temp"])
        conv = alk["conversion"] * (1 - np.exp(-t1 / 0.2)) * 100
        st.append(_stage("alkali", "المعالجة القلوية", "Alkalization / Steeping", "steep", "chem",
                         [{"a": "add", "eq": "steep", "mat": "naoh"}, {"a": "add", "eq": "steep", "mat": "pulp"},
                          {"a": "heat", "eq": "steep"}, {"a": "measure", "eq": "steep"}],
                         "صفائح سليلوز بيضاء + محلول NaOH شفاف.", "نفاذ القلوي إلى المناطق غير المتبلورة وانتفاخ الألياف.",
                         "كتلة منتفخة رطبة.", "NaOH يفكك جزءاً من الروابط الهيدروجينية ويحوّل السليلوز I إلى سليلوز قلوي.",
                         "alkali", "swelling",
                         T={"base": p["steep_temp"], "key": "steep_temp"}, P=ATM,
                         X=_ser("التحويل إلى سليلوز قلوي", "%", 0, 100, conv),
                         chart={"label": "نسبة التحويل (%) مع الزمن", "x": _r(t1, 3), "xl": "ساعة", "y": _r(conv, 2)},
                         sweep={"key": "steep_temp", "grid": grid, "X": [_r(c) for c in conv_g], "chart": [_r(c, 2) for c in conv_g]},
                         eqs=["Cell–OH + NaOH ⇌ Cell–O⁻Na⁺·H₂O (وصف مبسط لتكوين السليلوز القلوي)"], haz=["naoh"],
                         events=[[0.05, f"غمر اللب في NaOH {p['naoh_conc']:.0f}%"], [0.95, f"التحويل {alk['conversion'] * 100:.0f}%، انتفاخ ×{alk['swelling']:.2f}"]]))
        st.append(_stage("press", "تكوين السليلوز القلوي (العصر والتفتيت)", "Pressing & shredding", "press", "chem",
                         [{"a": "run", "eq": "press"}],
                         "كتلة منتفخة مشبعة بالقلوي.", "عصر القلوي الزائد ثم تفتيت الكتلة إلى فتات.", "فتات سليلوز قلوي.",
                         "إزالة القلوي الزائد وزيادة سطح التلامس للتفاعلات التالية.", "alkali", "crumbs",
                         T=None, P=ATM, X=_ser("درجة الانتفاخ النسبية", "×", 0, 4, ramp(1, alk["swelling"])),
                         chart={"label": "نسبة التحويل النهائية (%)", "x": _r(u, 3), "xl": "—", "y": _r(np.full(N, alk["conversion"] * 100), 2)},
                         eqs=["لا تفاعل جديد – عملية ميكانيكية"], haz=["naoh"],
                         events=[[0.5, "عصر وتفتيت – فتات سليلوز قلوي"]]))
        grid = _grid("aging_temp", proc, p["aging_temp"])
        ta = np.linspace(0, p["aging_time"], N)
        dp_g = [chem.ekenstam_dp(raw["dp0"], chem.aging_rate(T, alk["conversion"]), ta) for T in grid]
        dp_a = chem.ekenstam_dp(raw["dp0"], chem.aging_rate(p["aging_temp"], alk["conversion"]), ta)
        st.append(_stage("aging", "التعتيق", "Ageing (oxidative depolymerization)", "aging", "chem",
                         [{"a": "heat", "eq": "aging"}, {"a": "run", "eq": "aging"}],
                         f"سليلوز قلوي بدرجة بلمرة ≈ {raw['dp0']:.0f}.", "تكسير تأكسدي عشوائي للسلاسل بالأكسجين.",
                         f"DP ≈ {dp_a[-1]:.0f}.", "خفض DP يضبط لزوجة محلول الغزل لاحقاً (نموذج Ekenstam: 1/DP = 1/DP₀ + k·t).",
                         "scission", "scission", T={"base": p["aging_temp"], "key": "aging_temp"}, P=ATM,
                         X=_ser("درجة البلمرة DP", "DP", 0, max(1000.0, raw["dp0"]), dp_a),
                         chart={"label": "DP مع الزمن", "x": _r(ta, 3), "xl": "ساعة", "y": _r(dp_a, 1)},
                         sweep={"key": "aging_temp", "grid": grid, "X": [_r(c) for c in dp_g], "chart": [_r(c, 1) for c in dp_g]},
                         eqs=["1/DP = 1/DP₀ + k(T)·t   ،   k(T) = k_ref·exp[−Eₐ/R (1/T − 1/T_ref)]"],
                         events=[[0.05, f"التعتيق عند {p['aging_temp']:.0f}°C"], [0.95, f"DP ≈ {dp_a[-1]:.0f}"]]))
        grid = _grid("xanthation_temp", proc, p["xanthation_temp"])
        tx = np.linspace(0, p["xanthation_time"], N)
        g_g = [np.asarray(chem.xanthation(p["cs2_charge"], tx, T)["gamma"], float) for T in grid]
        xa = chem.xanthation(p["cs2_charge"], tx, p["xanthation_temp"])
        gam = np.asarray(xa["gamma"], float)
        st.append(_stage("xanth", "الزانثنة", "Xanthation with CS₂", "churn", "chem",
                         [{"a": "add", "eq": "churn", "mat": "cs2"}, {"a": "stir", "eq": "churn"}, {"a": "heat", "eq": "churn"}],
                         "فتات سليلوز قلوي أبيض.", "تفاعل CS₂ مع مجموعات Cell–O⁻ في وعاء مغلق دوّار.",
                         "فتات برتقالية من زانثات السليلوز.", "مجموعات الزانثات المشحونة تجعل السليلوز قابلاً للذوبان في القلوي المخفف. (CS₂ خاص بالفسكوز فقط)",
                         "xanthate", "xanthate", T={"base": p["xanthation_temp"], "key": "xanthation_temp"}, P=ATM,
                         X=_ser("قيمة γ (زانثات / 100 AGU)", "γ", 0, 60, gam),
                         chart={"label": "قيمة γ مع الزمن", "x": _r(tx, 3), "xl": "ساعة", "y": _r(gam, 2)},
                         sweep={"key": "xanthation_temp", "grid": grid, "X": [_r(c) for c in g_g], "chart": [_r(c, 2) for c in g_g]},
                         eqs=["Cell–O⁻Na⁺ + CS₂ → Cell–O–C(=S)–S⁻Na⁺", "3 CS₂ + 6 NaOH → 2 Na₂CS₃ + Na₂CO₃ + 3 H₂O  (تفاعل جانبي، يلوّن بالبرتقالي)"],
                         haz=["cs2", "naoh"], gmax=float(xa["gamma_max"]),
                         events=[[0.05, f"إضافة CS₂ ({p['cs2_charge']:.0f}% نسبة إلى السليلوز – قيمة نموذجية للمحاكاة)"],
                                 [0.95, f"γ ≈ {gam[-1]:.1f} – كفاءة استهلاك CS₂ ≈ {ch['cs2_efficiency'] * 100:.0f}%"]]))
        gs = np.linspace(0, gam[-1], N)
        sol_pot = np.array([chem.dissolution_viscose(float(g))["solubility"] for g in gs]) * 100
        st.append(_stage("xcell", "تكوين سليلوز الزانثات", "Cellulose xanthate", "churn", "chem",
                         [{"a": "measure", "eq": "churn"}],
                         "فتات سليلوز قلوي تتفاعل مع CS₂.", "تراكم مجموعات الزانثات على السلاسل وتلون الفتات بالبرتقالي (النواتج الجانبية).",
                         f"زانثات السليلوز: γ ≈ {gam[-1]:.1f} لكل 100 وحدة غلوكوز.",
                         "كلما زادت γ زادت قابلية الذوبان في القلوي المخفف (منحنى الذوبان من النموذج).", "xanthate", "xanthate",
                         T={"base": p["xanthation_temp"], "key": None}, P=ATM,
                         X=_ser("قابلية الذوبان المتوقعة", "%", 0, 100, sol_pot),
                         chart={"label": "قابلية الذوبان (%) مقابل γ", "x": _r(gs, 2), "xl": "γ", "y": _r(sol_pot, 2)},
                         eqs=["Cell–O–C(=S)–S⁻Na⁺  (زانثات السليلوز)", "Na₂CS₃ (ناتج جانبي برتقالي)"], haz=["cs2"],
                         events=[[0.5, f"γ النهائية ≈ {gam[-1]:.1f}"], [0.95, f"قابلية ذوبان متوقعة {sol_pot[-1]:.1f}%"]]))
        conc = p["cellulose_conc"]
        dp_spin = float(ch["dp_spin"])
        grid = _grid("dope_temp", proc, p["dope_temp"])
        eta_g = [zero_shear_viscosity("viscose", conc, dp_spin, T, p["ea_visc"] * 1000, ch["visc_factor"])["eta0"] for T in grid]
        solb = np.array([chem.dissolution_viscose(float(g))["solubility"] for g in np.linspace(0, gam[-1], N)])
        st.append(_stage("dope", "تحضير محلول الفسكوز", "Dissolution in dilute NaOH", "dissolver", "dope",
                         [{"a": "add", "eq": "dissolver", "mat": "naoh_dil"}, {"a": "stir", "eq": "dissolver"}, {"a": "measure", "eq": "visco"}],
                         "فتات زانثات برتقالية.", "ذوبان الزانثات في NaOH المخفف مع التحريك.", f"محلول برتقالي لزج (η₀ ≈ {eta0:.3g} Pa·s).",
                         "اللزوجة تعتمد على التركيز و DP ودرجة الحرارة (Huggins + التشابك + Arrhenius).", "solution", "coils",
                         T={"base": p["dope_temp"], "key": "dope_temp"}, P=ATM, V={"base": eta0, "grid": grid, "vals": _r(eta_g)},
                         X=_ser("نسبة الذوبان", "%", 0, 100, ramp(0, solb[-1] * 100)),
                         chart={"label": "اللزوجة η₀ (Pa·s) مقابل درجة حرارة المحلول", "x": _r(grid, 2), "xl": "°C", "y": _r(eta_g)},
                         eqs=["η₀ = η_s[1 + X + 0.4X² + B·X⁴]   ،   X = c·[η]"], haz=["naoh"],
                         events=[[0.05, f"تركيز السليلوز {conc:.1f}%"], [0.95, f"محلول جاهز: η₀ = {eta0:.3g} Pa·s ({sol['regime']})"]]))
        tr = np.linspace(0, p["ripening_time"], N)
        rip = chem.ripening(float(gam[-1]), tr, p["ripening_temp"])
        st.append(_stage("filter", "الترشيح وإزالة الفقاعات والنضج", "Filtration, deaeration, ripening", "deaer", "dope",
                         [{"a": "valve", "eq": "v_filter"}, {"a": "measure", "eq": "deaer"}],
                         "محلول به فقاعات هواء وجسيمات هلامية.", "ترشيح وإزالة الهواء؛ النضج يخفض γ تدريجياً.",
                         f"محلول صافٍ؛ جسيمات هلامية ≈ {ch['gel_particles'] * 100:.2f}%.",
                         "الفقاعات والجسيمات تسد الفوهات وتقطع الخيوط؛ النضج يضبط قابلية التخثر.", "ripening", "filter",
                         T={"base": p["ripening_temp"], "key": None}, P=ATM,
                         X=_ser("درجة النضج", "%", 0, 100, np.asarray(rip["ripeness"], float) * 100),
                         chart={"label": "قيمة γ أثناء النضج", "x": _r(tr, 2), "xl": "ساعة", "y": _r(rip["gamma"], 2)},
                         eqs=["النضج: انخفاض γ بحركية من الدرجة الأولى", f"فقد الضغط في المرشح ΔP_f = {fl['dp_filter'] / 1e5:.3f} bar (Darcy)"],
                         haz=["naoh"], events=[[0.05, "فتح الصمام نحو المرشح"], [0.5, "إزالة الفقاعات (تمثيل توضيحي)"],
                                               [0.95, f"γ عند الغزل ≈ {ch['gamma_spin']:.1f}"]]))
    else:
        st.append(_stage("raw", "تحضير السليلوز", "Cotton linters", "pulp", "chem", [{"a": "inspect", "eq": "pulp"}],
                         "زغب قطن عالي النقاوة.", "فحص المادة الخام.", f"DP₀ ≈ {raw['dp0']:.0f}", "DP العالي للزغب مناسب لطريقة الكوبرو.",
                         "cellulose", "fibrils", X=_ser("درجة البلمرة DP₀", "DP", 0, 2000, ramp(0, raw["dp0"])),
                         chart={"label": "نقاوة ألفا-سليلوز (%) – قيمة مرجعية", "x": _r(u, 3), "xl": "—", "y": _r(ramp(0, raw["alpha"] * 100), 2)},
                         eqs=["(C₆H₁₀O₅)ₙ"], events=[[0.05, f"DP₀ ≈ {raw['dp0']:.0f}"]]))
        st.append(_stage("reagent", "نظام الإذابة: معقد النحاس والأمونيا", "Schweizer's reagent", "reagent", "chem",
                         [{"a": "add", "eq": "reagent", "mat": "cuoh2"}, {"a": "add", "eq": "reagent", "mat": "nh3"}, {"a": "stir", "eq": "reagent"}],
                         "هيدروكسيد نحاس أزرق فاتح + محلول أمونيا.", "تكوّن معقد رباعي أمين النحاس.", "كاشف شفايتزر أزرق داكن.",
                         "المعقد قادر على الارتباط بمجموعتي OH المتجاورتين في السليلوز.", "complex", "complex",
                         T=None, P=ATM, X=_ser("تقدم تكوّن المعقد (تمثيل)", "%", 0, 100, ramp(0, 100)),
                         chart=None, eqs=["Cu(OH)₂ + 4 NH₃ → [Cu(NH₃)₄](OH)₂  (موزونة)"], haz=["cu", "nh3"],
                         kinds={"X": "illustrative"}, events=[[0.5, "تكوّن معقد أزرق داكن"]]))
        grid = _grid("dissolution_temp", proc, p["dissolution_temp"])
        ratio = np.linspace(0, p["cu_ratio"], N)
        sg = [np.array([chem.dissolution_cupro(float(x), T)["solubility"] for x in ratio]) * 100 for T in grid]
        sc = np.array([chem.dissolution_cupro(float(x), p["dissolution_temp"])["solubility"] for x in ratio]) * 100
        st.append(_stage("dissolve", "تكوين محلول السليلوز", "Dissolution in cuprammonium", "dissolver", "dope",
                         [{"a": "add", "eq": "dissolver", "mat": "linters"}, {"a": "stir", "eq": "dissolver"}, {"a": "heat", "eq": "dissolver"},
                          {"a": "measure", "eq": "visco"}],
                         "ألياف قطن في الكاشف الأزرق.", "ارتباط النحاس بمجموعتي OH عند C2/C3 (تمثيل تعليمي) وكسر الروابط الهيدروجينية.",
                         f"محلول أزرق لزج (η₀ ≈ {eta0:.3g} Pa·s).", "الأكسجين يكسّر السلاسل في هذا المحلول؛ لذا يُحمى من الهواء.",
                         "cu_cell", "dissolving", T={"base": p["dissolution_temp"], "key": "dissolution_temp"}, P=ATM,
                         V={"base": eta0, "grid": [p["dope_temp"]], "vals": [round(eta0, 4)]},
                         X=_ser("نسبة الإذابة", "%", 0, 100, sc),
                         chart={"label": "الإذابة (%) مقابل Cu:AGU", "x": _r(ratio, 3), "xl": "Cu:AGU", "y": _r(sc, 2)},
                         sweep={"key": "dissolution_temp", "grid": grid, "X": [_r(c) for c in sg], "chart": [_r(c, 2) for c in sg]},
                         eqs=["ارتباط Cu²⁺ بـ O2/O3 لوحدة الغلوكوز – تمثيل تعليمي مبسط وليس معادلة موزونة"], haz=["cu", "nh3"],
                         events=[[0.05, f"Cu:AGU = {p['cu_ratio']:.2f}"], [0.95, f"ذوبان {sc[-1]:.1f}%، η₀ = {eta0:.3g} Pa·s"]]))
        td = np.linspace(0, p["dissolution_time"], N)
        dp_t = chem.ekenstam_dp(raw["dp0"], chem.cupro_degradation_rate(p["oxygen_exposure"], p["dissolution_temp"]), td)
        st.append(_stage("filter", "الترشيح وإزالة الفقاعات", "Filtration & deaeration", "deaer", "dope",
                         [{"a": "valve", "eq": "v_filter"}, {"a": "measure", "eq": "deaer"}],
                         "محلول أزرق به فقاعات.", "ترشيح وإزالة الهواء مع الحماية من الأكسجين.", f"DP عند الغزل ≈ {dp_t[-1]:.0f}.",
                         "التعرض للأكسجين يخفض DP (نموذج Ekenstam).", "cu_cell", "filter", T=None, P=ATM,
                         X=_ser("درجة البلمرة DP", "DP", 0, 2000, dp_t),
                         chart={"label": "DP مع الزمن (تكسّر بالأكسجين)", "x": _r(td, 3), "xl": "ساعة", "y": _r(dp_t, 1)},
                         eqs=[f"فقد الضغط في المرشح ΔP_f = {fl['dp_filter'] / 1e5:.3f} bar (Darcy)"], haz=["cu", "nh3"],
                         events=[[0.05, f"تعرض أكسجيني نسبي {p['oxygen_exposure']:.2f}"], [0.95, f"DP ≈ {dp_t[-1]:.0f}"]]))

    # ---------------------------------------------------------------- الغزل (مشترك؛ القيم من المحرك)
    flows = _flow_sweep(p, "flow_rate", _grid("flow_rate", proc, p["flow_rate"], 6))
    temps = _flow_sweep(p, "dope_temp", _grid("dope_temp", proc, p["dope_temp"], 5))
    press = _flow_sweep(p, "supply_pressure", sorted({round(x, 3) for x in np.r_[np.linspace(0.5, 12, 6), fl["p_supply_gauge"] / 1e5]}))
    st.append(_stage("spin", "الغزل عبر الفوهات", "Wet spinning" if proc == "viscose" else "Stretch spinning", "spinneret", "spin",
                     [{"a": "valve", "eq": "v_spin"}, {"a": "pump", "eq": "pump"}, {"a": "measure", "eq": "gauge"}],
                     "محلول غزل مرشح في خزان التغذية.", "مضخة قياس تدفع المحلول عبر ثقوب دقيقة.",
                     f"خيوط سائلة بسرعة v₀ = {fb['v0'] * 60:.1f} m/min.",
                     "التدفق مرتبط بفرق الضغط واللزوجة: محلول غير نيوتوني (ترقق بالقص) – Weissenberg–Rabinowitsch.",
                     "solution", "nozzle", T={"base": p["dope_temp"], "key": "dope_temp"},
                     P=fl["p_before_abs"] / 1e5, V={"base": eta0},
                     X=_ser("سرعة الخروج v₀", "m/min", 0, max(10.0, float(np.ceil(fb["v0"] * 60 * 1.5))), ramp(0, fb["v0"] * 60)),
                     chart={"label": "منحنى الضغط–التدفق (محسوب)", "x": _r([r["Q"] for r in flows["rows"]], 4), "xl": "mL/min لكل ثقب",
                            "y": _r([r["Pb"] for r in flows["rows"]], 4)},
                     flow={"flow": flows, "temp": temps, "press": press,
                           "base": {"Q": fl["Q_hole"] * 6e7, "Pb": fl["p_before_abs"] / 1e5, "Pa": fl["p_after_abs"] / 1e5,
                                    "Pg": fl["p_before_gauge"] / 1e5, "dP": fl["dp_capillary"] / 1e5, "v0": fb["v0"] * 60,
                                    "eta": eta0, "tau": fl["tau_w"] / 1000, "Re": fl["reynolds"], "laminar": bool(fl["laminar"]),
                                    "holes": int(p["n_holes"]), "dia": p["hole_diameter"], "ld": p["ld_ratio"], "mode": p["pressure_mode"]}},
                     eqs=["Q = (πR³/τ_w³)∫₀^τw τ²·γ̇(τ) dτ", "ΔP = 2Lτ_w/R   ،   P_مطلق = P_مقاس + 1.013 bar",
                          "Hagen–Poiseuille صالحة فقط لسائل نيوتوني وجريان صفحي (Re ≪ 2100)"],
                     events=[[0.05, "فتح صمام التغذية وتشغيل مضخة القياس"],
                             [0.6, f"τ_w = {fl['tau_w'] / 1000:.1f} kPa، Re = {fl['reynolds']:.1e} ({'صفحي' if fl['laminar'] else 'غير صفحي'})"],
                             [0.95, f"P قبل الفوهة {fl['p_before_abs'] / 1e5:.3f} bar(a) – ΔP {fl['dp_capillary'] / 1e5:.3f} bar"]]))

    # ---------------------------------------------------------------- التجديد في الحمام (ملف المحرك + مسح حرارة الحمام)
    prof = res["profiles"]["formation"]
    stg = np.asarray(prof["stage"]).astype(str)
    x, d_um = np.asarray(prof["x"], float), np.asarray(prof["diameter"], float) * 1e6
    coag, reg = np.asarray(prof["coagulation"], float), np.asarray(prof["regeneration"], float)
    form = np.isin(stg, ["ترقق الخيط السائل", "التخثر في الحمام"])
    i_f, i_d = np.where(form)[0], np.where(~form)[0]
    if len(i_f) < 2:
        i_f = np.arange(len(x) // 2)
    if len(i_d) < 2:
        i_d = np.arange(len(x) // 2, len(x))
    bgrid = _grid("bath_temp", proc, p["bath_temp"], 4)
    bsw = {"key": "bath_temp", "grid": [], "X": [], "chart": [], "reg": []}
    for T in bgrid:
        q = dict(p)
        q["bath_temp"] = T
        try:
            rb = run_simulation(q)
        except (ValidationError, ValueError):
            continue
        pb = rb["profiles"]["formation"]
        sb = np.asarray(pb["stage"]).astype(str)
        fi = np.where(np.isin(sb, ["ترقق الخيط السائل", "التخثر في الحمام"]))[0]
        if len(fi) < 2:
            continue
        xb = np.asarray(pb["x"], float)[fi]
        bsw["grid"].append(T)
        bsw["X"].append(_r(_resample(xb, np.asarray(pb["coagulation"], float)[fi] * 100)))
        bsw["chart"].append(_r(_resample(xb, np.asarray(pb["diameter"], float)[fi] * 1e6), 2))
        bsw["reg"].append(_r(_resample(xb, np.asarray(pb["regeneration"], float)[fi] * 100)))
    xf = x[i_f]
    regen_eq = (["2 Cell–O–CS₂Na + H₂SO₄ → 2 Cell–OH + 2 CS₂ + Na₂SO₄", "2 NaOH + H₂SO₄ → Na₂SO₄ + 2 H₂O",
                 "Na₂CS₃ + H₂SO₄ → Na₂SO₄ + H₂S + CS₂"] if proc == "viscose"
                else ["تخثر بطيء في ماء دافئ يسمح بشد كبير (وصف نوعي)", "δ ∝ √(D·t)  (تقدم جبهة التخثر بالانتشار)"])
    st.append(_stage("regen", "التجديد في حمام التخثير" if proc == "viscose" else "التخثير والشد في قمع الغزل",
                     "Coagulation & regeneration" if proc == "viscose" else "Coagulation in warm water", "bath", "bath",
                     [{"a": "add", "eq": "bath", "mat": "bath" if proc == "viscose" else "water_warm"}, {"a": "heat", "eq": "bath"}, {"a": "run", "eq": "bath"}],
                     "خيوط سائلة ملونة (برتقالية/زرقاء).", "انتشار مكونات الحمام إلى الخيط: تخثر ثم إعادة تكوين السليلوز II.",
                     f"خيط متماسك؛ تخثر {fb['coag_exit'] * 100:.0f}% عند المخرج.",
                     "تتكون قشرة خارجية أولاً ثم تتقدم الجبهة نحو المركز (نموذج انتشار √t).", "regen", "coag",
                     T={"base": p["bath_temp"], "key": "bath_temp"}, P=fl["p_after_abs"] / 1e5,
                     X=_ser("التخثر", "%", 0, 100, _resample(xf, coag[i_f] * 100)),
                     chart={"label": "قطر الخيط (µm) على طول المسار", "x": _r(_resample(xf, xf), 4), "xl": "m", "y": _r(_resample(xf, d_um[i_f]), 2)},
                     sweep=bsw if len(bsw["grid"]) >= 2 else None, eqs=regen_eq, haz=["acid"] if proc == "viscose" else [],
                     reg=_r(_resample(xf, reg[i_f] * 100)),
                     events=[[0.05, "الخيوط تدخل الحمام"], [0.5, "تكوّن القشرة"], [0.95, f"نسبة سحب الخيط {fb['spin_stretch']:.2f}"]]))
    if proc == "cupro":
        st.append(_stage("decopper", "إزالة النحاس والأمونيا", "Acid decoppering", "wash", "fiber",
                         [{"a": "add", "eq": "wash", "mat": "acid_dil"}, {"a": "run", "eq": "wash"}],
                         "خيوط زرقاء تحتوي النحاس.", "تفكك المعقد في الحمض المخفف وخروج النحاس والأمونيا.",
                         "خيوط سليلوز II بيضاء.", "يُسترجع النحاس والأمونيا صناعياً لأسباب اقتصادية وبيئية.", "regen_cu", "decopper",
                         T=None, P=ATM, X=_ser("تقدم إزالة النحاس (تمثيل)", "%", 0, 100, ramp(0, 100)), chart=None,
                         eqs=["تفكك معقد النحاس في الوسط الحمضي – وصف نوعي (لا معادلة موزونة كاملة هنا)"], haz=["acid", "cu"],
                         kinds={"X": "illustrative"}, events=[[0.5, "اختفاء اللون الأزرق تدريجياً"]]))
    xd = x[i_d]
    st.append(_stage("finish", "الغسل والسحب والتجفيف" if proc == "viscose" else "الغسل والتجفيف", "Washing, drawing, drying, winding",
                     "winder", "fiber", [{"a": "add", "eq": "wash", "mat": "water"}, {"a": "run", "eq": "winder"}, {"a": "measure", "eq": "scope"}],
                     "خيوط رطبة تحتوي بقايا الحمام.", "سحب لدن ثم غسل وتجفيف ولف.",
                     f"ليف نهائي {fb['dtex']:.2f} dtex، Ø {fb['diameter_um']:.1f} µm، متانة {fb['tenacity']:.2f} cN/dtex.",
                     "السحب يزيد توجه السلاسل (f) فترتفع المتانة وتقل الاستطالة.", "final", "drawn",
                     T=None, P=ATM, X=_ser("المتانة النهائية", "cN/dtex", 0, 4, ramp(0, fb["tenacity"], 3)),
                     chart={"label": "قطر الليف (µm) أثناء السحب والتجفيف", "x": _r(_resample(xd, xd), 4), "xl": "m", "y": _r(_resample(xd, d_um[i_d]), 2)},
                     eqs=["⟨cos²θ⟩ = (2f + 1)/3   ،   dtex = ṁ / v × 10⁷"],
                     events=[[0.05, f"السحب ×{p['draw_ratio']:.2f}"], [0.95, f"ليف نهائي {fb['dtex']:.2f} dtex"]]))

    # ---------------------------------------------------------------- ميزان الكتلة والمجهر
    n_h = int(p["n_holes"])
    q_dope = fl["Q_hole"] * n_h               # m³/s
    m_dope = q_dope * 1100 * 3600              # kg/h (كثافة المحلول التقريبية المستخدمة في المحرك)
    mass = {"dope_kg_h": m_dope, "cell_kg_h": fb["throughput_kg_h"], "conc": p["cellulose_conc"],
            "fiber_g_km": fb["dtex"] / 10 * n_h, "v_final": fb["v_final"] * 60, "holes": n_h}
    other = "cupro" if proc == "viscose" else "viscose"
    try:
        ro = run_simulation(default_params(other), with_profiles=False)
    except (ValidationError, ValueError):
        ro = None

    def scope(r, label, user):
        f = r["fiber"]
        return {"proc": r["process"], "label": label, "user": user, "dia": f["diameter_um"], "skin": f["skin_fraction"],
                "cryst": f["crystallinity"], "orient": f["orientation"], "gel": r["chemistry"].get("gel_particles", 0.0),
                "tenacity": f["tenacity"], "dtex": f["dtex"]}

    micro = [scope(res, "تجربتك", True)] + ([scope(ro, "مرجع افتراضي للطريقة الأخرى", False)] if ro else [])
    return {"process": proc, "proc_label": "الفسكوز (Viscose)" if proc == "viscose" else "الكوبرو (Cupro)",
            "stages": st, "materials": MATERIALS[proc], "hazards": _hazards(proc, st), "mass": mass, "scope": micro,
            "final": {"tenacity": fb["tenacity"], "elongation": fb["elongation"], "dtex": fb["dtex"], "dia": fb["diameter_um"],
                      "regain": fb["regain"], "score": res["stability"]["score"], "label": res["stability"]["label"]},
            "dope_rgb": [217, 119, 6] if proc == "viscose" else [37, 99, 235],
            "ranges": {"T": [0, 100], "P": [0, max(5.0, float(np.ceil(fl["p_before_abs"] / 1e5 * 1.4)))],
                       "V": [0, float(10 ** np.ceil(np.log10(max(eta0 * 1.5, 1.0))))]}}
