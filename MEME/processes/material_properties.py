"""خصائص المواد الخام والألياف، تُقرأ من ملفات CSV الموثقة في data/."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

SOURCES = {
    "S1": "Klemm D., Heublein B., Fink H.-P., Bohn A. (2005). Cellulose: Fascinating Biopolymer and Sustainable Raw Material. Angew. Chem. Int. Ed. 44, 3358–3393.",
    "S2": "Woodings C. (ed.) (2001). Regenerated Cellulose Fibres. Woodhead Publishing, Cambridge.",
    "S3": "Morton W.E., Hearle J.W.S. (2008). Physical Properties of Textile Fibres, 4th ed. Woodhead Publishing.",
    "S4": "BISFA – Terminology of Man-Made Fibres; BISFA Testing Methods for Viscose, Modal, Lyocell, Cupro fibres.",
    "S5": "Immergut E.H., Schurz J., Mark H. (1953). Monatsh. Chem. 84, 219–249; SCAN-CM 15:88 / ISO 5351 (DP–[η] in CED).",
    "S6": "Ekenstam A. (1936). Ber. Dtsch. Chem. Ges. 69, 553–559 (kinetics of chain scission).",
    "S7": "Macosko C.W. (1994). Rheology: Principles, Measurements, and Applications. Wiley-VCH.",
    "S8": "Bird R.B., Stewart W.E., Lightfoot E.N. (2002). Transport Phenomena, 2nd ed. Wiley.",
    "S9": "Cross M.M. (1965). Rheology of non-Newtonian fluids. J. Colloid Sci. 20, 417–437.",
    "S10": "Paul D.R. (1968). Diffusion during the coagulation step of wet-spinning. J. Appl. Polym. Sci. 12, 383–402.",
    "S11": "Ziabicki A. (1976). Fundamentals of Fibre Formation. Wiley; Matovich M.A., Pearson J.R.A. (1969). Ind. Eng. Chem. Fundam. 8, 512–520.",
    "S12": "Metzner A.B., Reed J.C. (1955). AIChE J. 1, 434–440.",
    "S13": "Hermans P.H. (1946). Physics and Chemistry of Cellulose Fibres. Elsevier.",
    "S14": "Schweizer E. (1857). J. Prakt. Chem. 72, 109–111.",
    "S15": "Huggins M.L. (1942). J. Am. Chem. Soc. 64, 2716–2718; Graessley W.W. (1980). Polymer 21, 258–262; de Gennes P.-G. (1979). Scaling Concepts in Polymer Physics. Cornell Univ. Press.",
    "S16": "Fink H.-P., Weigel P., Purz H.J., Ganster J. (2001). Structure formation of regenerated cellulose materials. Prog. Polym. Sci. 26, 1473–1524.",
}


def load_fibers() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "literature_data.csv")


def load_materials() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "material_data.csv")


def fiber_ranges() -> dict:
    """{fiber: {property: (min, max)}} من جدول الأدبيات."""
    df = load_fibers()
    out: dict = {}
    for _, r in df.iterrows():
        out.setdefault(r["fiber_key"], {})[r["property_key"]] = (float(r["min"]), float(r["max"]))
    return out
