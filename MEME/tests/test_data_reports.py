"""اختبارات قاعدة البيانات والتصدير والتقارير العربية."""
import io

import openpyxl
import pandas as pd
import pytest

from core.simulation_engine import run_simulation, summarize
from core.validation import default_params
from database import experiments as E
from reports.data_export import experiment_sheets, params_frame, to_csv_bytes, to_excel_bytes
from reports.pdf_export import build_report


@pytest.fixture(scope="module")
def res():
    return run_simulation(default_params("viscose"))


def test_experiment_crud(res):
    eid = E.save_experiment("تجربة ١", res, summarize(res), notes="ملاحظة")
    e = E.get_experiment(eid)
    assert e["name"] == "تجربة ١" and e["process"] == "viscose"
    assert e["params"]["cellulose_conc"] == res["params"]["cellulose_conc"]
    assert e["summary"]["المتانة (cN/dtex)"] == pytest.approx(res["fiber"]["tenacity"])
    # إعادة تشغيل المحاكاة من المعاملات المحفوظة تعطي النتيجة نفسها
    assert run_simulation(e["params"])["fiber"]["tenacity"] == pytest.approx(res["fiber"]["tenacity"])
    E.rename_experiment(eid, "تجربة معدلة", "جديد")
    assert E.get_experiment(eid)["name"] == "تجربة معدلة"
    assert E.count_experiments()["viscose"] == 1
    assert E.delete_experiment(eid) and E.get_experiment(eid) is None
    assert not E.delete_experiment(eid)


def test_experiment_validation(res):
    with pytest.raises(ValueError):
        E.save_experiment("   ", res, summarize(res))
    with pytest.raises(ValueError):
        E.rename_experiment(1, "")


def test_templates():
    p = default_params("cupro")
    E.save_template("قالب", p)
    p2 = dict(p, cellulose_conc=7.0)
    E.save_template("قالب", p2)                 # تحديث بدل التكرار
    t = E.list_templates()
    assert len(t) == 1 and t[0]["params"]["cellulose_conc"] == 7.0
    E.delete_template(t[0]["id"])
    assert E.list_templates() == []


def test_csv_utf8_sig_arabic(res):
    b = to_csv_bytes(params_frame(res["params"]))
    assert b.startswith(b"\xef\xbb\xbf")
    df = pd.read_csv(io.BytesIO(b), encoding="utf-8-sig")
    assert "المتغير" in df.columns


def test_excel_rtl_sheets(res):
    sheets = experiment_sheets("تجربة", res, summarize(res))
    wb = openpyxl.load_workbook(io.BytesIO(to_excel_bytes(sheets)))
    assert {"معلومات", "المتغيرات", "النتائج", "الاستقرار", "مقطع التكوين"} <= set(wb.sheetnames)
    assert all(ws.sheet_view.rightToLeft for ws in wb.worksheets)


@pytest.mark.parametrize("process", ["viscose", "cupro"])
def test_pdf_report(process):
    r = run_simulation(default_params(process))
    pdf = build_report("تقرير اختبار", r, ai_text="تفسير تجريبي")
    assert pdf[:5] == b"%PDF-" and len(pdf) > 50_000
    assert pdf.count(b"/Type /Page\n") + pdf.count(b"/Type /Page ") + pdf.count(b"/Type /Page>") >= 1 or b"/Page" in pdf
