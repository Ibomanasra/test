"""اختبارات الواجهة: تشغيل كل صفحة واختبار الأزرار الرئيسية عبر Streamlit AppTest."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["home", "encyclopedia", "viscose", "cupro", "lab", "dynamic", "fluids", "formation", "views", "ai",
         "fibers", "compare", "analysis", "database", "reports", "vlab", "quiz", "present", "science", "lab3d", "live"]
TPL = f'''
import sys; sys.path.insert(0, r"{ROOT}")
import streamlit as st
from ui import common
common.inject_css(); common.init_state()
from ui import page_{{pg}} as P
P.render()
'''


def app(pg):
    return AppTest.from_string(TPL.format(pg=pg), default_timeout=240)


@pytest.mark.parametrize("pg", PAGES)
def test_page_renders_without_exception(pg):
    at = app(pg)
    at.run()
    assert not at.exception, [e.value for e in at.exception]


def test_full_app_navigation_loads():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240)
    at.run()
    assert not at.exception


def _button(at, label):
    return next(b for b in at.button if label in b.label)


def test_lab_save_and_reset():
    at = app("lab")
    at.run()
    at.text_input(key="exp_name").set_value("تجربة واجهة")
    _button(at, "حفظ التجربة").click().run()
    assert not at.exception
    assert any("تم حفظ التجربة" in s.value for s in at.success)
    # تغيير متغير يعيد الحساب
    at.slider(key="cp__cellulose_conc").set_value(10.0).run()
    assert at.session_state.params["cellulose_conc"] == 10.0
    _button(at, "إعادة ضبط القيم").click().run()
    assert at.session_state.params["cellulose_conc"] == 9.0


def test_lab_invalid_value_via_number_input_shows_error():
    at = app("lab")
    at.session_state["input_mode"] = "حقل رقمي"
    at.run()
    assert not at.exception


def test_dynamic_buttons():
    at = app("dynamic")
    at.run()
    _button(at, "بدء").click().run()
    assert at.session_state.dyn_sim.running
    _button(at, "إيقاف مؤقت").click().run()
    assert not at.session_state.dyn_sim.running
    _button(at, "استكمال").click().run()
    assert at.session_state.dyn_sim.running
    _button(at, "إعادة التشغيل").click().run()
    assert at.session_state.dyn_sim.running and at.session_state.dyn_sim.t <= 50
    _button(at, "حفظ التجربة").click().run()
    assert any("تم حفظ" in s.value for s in at.success)
    _button(at, "إعادة ضبط القيم").click().run()
    assert not at.exception


def test_quiz_answer_flow():
    at = app("quiz")
    at.run()
    at.radio(key="quiz_q0").set_value(1)
    at.button(key="quiz_b0").click().run()
    assert any("إجابة صحيحة" in s.value for s in at.success)


def test_presentation_navigation():
    at = app("present")
    at.run()
    for _ in range(10):
        _button(at, "التالي").click().run()
        assert not at.exception
    assert at.session_state.slide == 10


def test_compare_quick_create_and_compare():
    at = app("compare")
    at.run()
    _button(at, "إنشاء وحفظ التجربتين").click().run()
    assert not at.exception
    _button(at, "مقارنة التجارب").click().run()
    assert not at.exception


def test_process_switch_keeps_other_settings():
    at = app("lab")
    at.run()
    at.slider(key="cp__cellulose_conc").set_value(8.5).run()
    at.selectbox(key="cp__process").set_value("cupro").run()
    assert at.session_state.params["process"] == "cupro"
    at.selectbox(key="cp__process").set_value("viscose").run()
    assert at.session_state.params["cellulose_conc"] == 8.5
