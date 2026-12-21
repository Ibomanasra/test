"""تصدير البيانات إلى CSV و Excel (مع اتجاه ورقة من اليمين لليسار)."""
from __future__ import annotations

import io

import pandas as pd

from core.validation import CHOICES, SPEC_BY_KEY


def params_frame(params: dict) -> pd.DataFrame:
    rows = []
    for k, v in params.items():
        if k in SPEC_BY_KEY:
            s = SPEC_BY_KEY[k]
            rows.append({"المتغير": s.label, "القيمة": v, "الوحدة": s.unit, "المجموعة": s.group})
        elif k in CHOICES:
            rows.append({"المتغير": k, "القيمة": CHOICES[k].get(v, v), "الوحدة": "", "المجموعة": "خيارات"})
    df = pd.DataFrame(rows)
    if len(df):
        df["القيمة"] = df["القيمة"].map(lambda v: f"{v:.6g}" if isinstance(v, float) else str(v))
    return df


def summary_frame(summary: dict) -> pd.DataFrame:
    return pd.DataFrame({"النتيجة": list(summary.keys()), "القيمة": list(summary.values())})


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    # utf-8-sig ليقرأ Excel النص العربي بشكل صحيح
    return df.to_csv(index=False).encode("utf-8-sig")


def to_excel_bytes(sheets: dict[str, pd.DataFrame]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in sheets.items():
            sheet = name[:31]
            df.to_excel(xw, sheet_name=sheet, index=False)
            ws = xw.sheets[sheet]
            ws.sheet_view.rightToLeft = True
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col)
                ws.column_dimensions[col[0].column_letter].width = min(max(12, width + 2), 60)
    return buf.getvalue()


def experiment_sheets(exp_name: str, result: dict, summary: dict, extra: dict[str, pd.DataFrame] | None = None) -> dict:
    sheets = {
        "معلومات": pd.DataFrame({"البند": ["المشروع", "التجربة", "الطريقة", "تنبيه"],
                                  "القيمة": ["FiberAI", exp_name, CHOICES["process"][result["process"]],
                                             "نتائج محاكاة حسابية من نماذج مبسطة وليست قياسات مخبرية"]}),
        "المتغيرات": params_frame(result["params"]),
        "النتائج": summary_frame(summary),
    }
    stab = pd.DataFrame(result["stability"]["factors"]).rename(
        columns={"name": "العامل", "score": "الدرجة", "detail": "التفاصيل"})
    sheets["الاستقرار"] = stab
    if "profiles" in result:
        pr = result["profiles"]["formation"]
        sheets["مقطع التكوين"] = pd.DataFrame({
            "المسافة (m)": pr["x"], "الزمن (s)": pr["t"], "السرعة (m/s)": pr["v"],
            "القطر (µm)": pr["diameter"] * 1e6, "التخثر": pr["coagulation"], "إعادة التكوين": pr["regeneration"],
            "المرحلة": pr["stage"]})
    if extra:
        sheets.update(extra)
    return sheets
