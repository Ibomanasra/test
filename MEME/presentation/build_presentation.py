"""يبني عرض مريم التقديمي (صفحة HTML واحدة) مع بيانات التجربة ثلاثية الأبعاد المحسوبة مسبقاً.

الاستخدام:  python presentation/build_presentation.py
الناتج:     presentation/meme_presentation.html  (يعمل في أي متصفح، بلا Python)

كل قيمة في التجربة محسوبة بمحرك MEME لشبكة ثابتة: 5 درجات حرارة للمحلول × 5 سرعات سحب لكل طريقة.
المنزلقات في العرض تقفز إلى نقاط الشبكة نفسها، فلا يوجد استيفاء ولا قيم مخترعة.
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

from core.simulation_engine import run_simulation  # noqa: E402
from core.validation import default_params  # noqa: E402
from processes.material_properties import SOURCES  # noqa: E402
from ui import brand  # noqa: E402

TEMPS = [15.0, 20.0, 25.0, 30.0, 35.0]
SPEEDS = [30.0, 50.0, 70.0, 90.0, 110.0]


def _profile(res, n=30):
    pr = res["profiles"]["formation"]
    stg = np.asarray(pr["stage"]).astype(str)
    idx = np.where(np.isin(stg, ["ترقق الخيط السائل", "التخثر في الحمام"]))[0]
    x = np.asarray(pr["x"], float)[idx]
    xi = np.linspace(x[0], x[-1], n)
    coag = np.interp(xi, x, np.asarray(pr["coagulation"], float)[idx])
    dia = np.interp(xi, x, np.asarray(pr["diameter"], float)[idx] * 1e6)
    return [round(float(v), 3) for v in coag], [round(float(v), 2) for v in dia]


def grid(proc: str) -> list[list[dict]]:
    out = []
    for T in TEMPS:
        row = []
        for v in SPEEDS:
            p = default_params(proc)
            p["dope_temp"], p["takeup_speed"] = T, v
            r = run_simulation(p)
            fl, fb = r["flow"], r["fiber"]
            coag, dia = _profile(r)
            row.append({"eta": round(r["solution"]["eta0"], 3), "dP": round(fl["dp_capillary"] / 1e5, 4),
                        "Pb": round(fl["p_before_abs"] / 1e5, 4), "Q": round(fl["Q_hole"] * 6e7, 5),
                        "v0": round(fb["v0"] * 60, 2), "ss": round(fb["spin_stretch"], 2), "dia": round(fb["diameter_um"], 2),
                        "dtex": round(fb["dtex"], 3), "ten": round(fb["tenacity"], 2), "elo": round(fb["elongation"], 1),
                        "score": round(r["stability"]["score"], 0), "label": r["stability"]["label"], "coag": coag, "diaP": dia})
        out.append(row)
    return out


LAB_TEMPS = [10.0, 15.0, 20.0, 25.0, 30.0]
NEEDLE_R = 0.25e-3   # نصف قطر خيط الحقنة (افتراض: إبرة قطرها الداخلي ≈ 0.5 mm)


def lab_demo() -> dict:
    """تجربة الكأس (طريقة النحاس والأمونيا) كما في ورقة المختبر – قيم من نماذج MEME."""
    from core import chemical_models as chem
    from core.fiber_formation import coagulation_diffusivity
    from core.physical_models import zero_shear_viscosity
    p = default_params("cupro")
    dp0 = chem.RAW_MATERIALS["cotton_linters"]["dp0"]
    cs = np.linspace(0.2, 5.0, 30)
    out = {"temps": LAB_TEMPS, "needle_mm": NEEDLE_R * 2e3, "c": [round(float(c), 2) for c in cs], "rows": []}
    for T in LAB_TEMPS:
        D = coagulation_diffusivity("cupro", T, 0.0, p["bath_acid"])
        t_full = NEEDLE_R ** 2 / D
        t = np.linspace(0, 1.15 * t_full, 40)
        coag = 1.0 - np.clip(1.0 - np.sqrt(D * t) / NEEDLE_R, 0.0, 1.0) ** 2
        t90 = float(np.interp(0.9, coag, t))
        eta = [zero_shear_viscosity("cupro", float(c), dp0, T, p["ea_visc"] * 1000)["eta0"] for c in cs]
        out["rows"].append({"T": T, "sol": round(chem.dissolution_cupro(p["cu_ratio"], T)["solubility"], 3),
                            "eta": [round(float(e), 3) for e in eta], "t": [round(float(x), 1) for x in t],
                            "coag": [round(float(x), 3) for x in coag], "t90": round(t90, 0), "D": D})
    return out


def literature() -> dict:
    lit = {}
    with open(ROOT / "data" / "literature_data.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["property_key"] in ("tenacity", "elongation", "regain"):
                lit.setdefault(r["fiber_key"], {"name": r["fiber_ar"]})[r["property_key"]] = [float(r["min"]), float(r["max"])]
    return lit


def main():
    data = {"temps": TEMPS, "speeds": SPEEDS, "viscose": grid("viscose"), "cupro": grid("cupro"),
            "lit": literature(), "lab": lab_demo(), "sources": {k: SOURCES[k] for k in ("S2", "S3", "S4")}}
    html = (HERE / "template.html").read_text(encoding="utf-8")
    html = (html.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
            .replace("<!--LOGO-->", brand.logo_svg(130, p="t"))
            .replace("<!--EMBLEM-->", brand.emblem_svg(64, p="s")))
    out = HERE / "meme_presentation.html"
    out.write_text(html, encoding="utf-8")
    print("written", out, len(html) // 1024, "KB")


if __name__ == "__main__":
    main()
