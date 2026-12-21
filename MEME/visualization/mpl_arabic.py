"""دعم النص العربي في Matplotlib (تشكيل الحروف واتجاه الكتابة)."""
from __future__ import annotations

from pathlib import Path

import arabic_reshaper
import matplotlib
from bidi.algorithm import get_display
from matplotlib import font_manager, rcParams

# Matplotlib ≥ 3.11 يشكّل النص ثنائي الاتجاه بنفسه؛ الإصدارات الأقدم تحتاج إعادة التشكيل يدوياً
_v = tuple(int(x) for x in matplotlib.__version__.split(".")[:2] if x.isdigit())
NATIVE_BIDI = _v >= (3, 11)

FONT = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Tajawal-Regular.ttf"
_done = False


def setup_font() -> None:
    global _done
    if _done:
        return
    if FONT.exists():
        font_manager.fontManager.addfont(str(FONT))
        rcParams["font.family"] = [font_manager.FontProperties(fname=str(FONT)).get_name(), "DejaVu Sans"]
    rcParams["axes.unicode_minus"] = False
    _done = True


def ar(text: str) -> str:
    """تشكيل النص العربي وترتيبه للعرض في Matplotlib (عند الحاجة فقط)."""
    if NATIVE_BIDI:
        return text
    return get_display(arabic_reshaper.reshape(text))
