"""تقرير PDF عربي (من اليمين لليسار) باستخدام fpdf2 مع محرك تشكيل النص HarfBuzz."""
from __future__ import annotations

import datetime as dt
import io
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from fpdf import FPDF  # noqa: E402
from fpdf.enums import XPos, YPos  # noqa: E402

from core.constants import SYNTHETIC_DISCLAIMER  # noqa: E402
from core.interpretation import interpret  # noqa: E402
from core.model_docs import LIMITATIONS, MODELS  # noqa: E402
from core.simulation_engine import summarize  # noqa: E402
from core.validation import CHOICES, SPEC_BY_KEY  # noqa: E402
from processes.material_properties import SOURCES, fiber_ranges  # noqa: E402
from visualization.mpl_arabic import ar, setup_font  # noqa: E402

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def _cmap(path):
    from fontTools.ttLib import TTFont
    return set(TTFont(str(path)).getBestCmap())


_TAJAWAL = _cmap(FONT_DIR / "Tajawal-Regular.ttf")

try:  # محرك التشكيل HarfBuzz غير متاح في نسخة المتصفح (WebAssembly)
    import uharfbuzz  # noqa: F401
    HAS_HB = True
except ImportError:  # pragma: no cover - يُختبر عبر monkeypatch
    HAS_HB = False


def _visual(text):
    """بديل بدون HarfBuzz: تشكيل الحروف بـ arabic_reshaper ثم ترتيب العرض بخوارزمية bidi."""
    import arabic_reshaper
    from bidi.algorithm import get_display
    return get_display(arabic_reshaper.reshape(str(text)))


class ArabicPDF(FPDF):
    def __init__(self):
        super().__init__(orientation="P", unit="mm", format="A4")
        self.add_font("Tajawal", "", str(FONT_DIR / "Tajawal-Regular.ttf"))
        self.add_font("Tajawal", "B", str(FONT_DIR / "Tajawal-Bold.ttf"))
        # DejaVu Sans يغطي العربية واليونانية والأرقام السفلية؛ يُستخدم للنصوص التي تحتوي رموزاً
        # غير موجودة في Tajawal (بدلاً من الخط الاحتياطي الذي يقطع تشكيل الجملة العربية).
        self.add_font("DejaVu", "", str(FONT_DIR / "DejaVuSans.ttf"))
        self.add_font("DejaVu", "B", str(FONT_DIR / "DejaVuSans-Bold.ttf"))
        self.hb = HAS_HB
        self.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
        self.set_auto_page_break(True, margin=18)
        self.set_margins(15, 15, 15)

    def set_font(self, family=None, style="", size=0):
        self._req = (family, style, size)
        super().set_font(family, style, size)

    def set_text_shaping(self, *a, **k):
        if self.hb:
            super().set_text_shaping(*a, **k)

    def _fit(self, text):
        """يختار الخط المناسب لنص كامل."""
        fam, style, size = getattr(self, "_req", ("Tajawal", "", 10))
        if not self.hb:  # DejaVu يحوي أشكال العرض العربية (Presentation Forms) اللازمة للبديل
            super().set_font("DejaVu", style, size * 0.9)
        elif fam == "Tajawal" and any(ord(ch) not in _TAJAWAL for ch in str(text) if ord(ch) > 0x7F):
            super().set_font("DejaVu", style, size * 0.9)
        else:
            super().set_font(fam, style, size)

    def cell(self, w=None, h=None, text="", *a, **k):
        self._fit(text)
        if not self.hb:
            text = _visual(text)
        return super().cell(w, h, text, *a, **k)

    def multi_cell(self, w, h=None, text="", *a, **k):
        self._fit(text)
        if self.hb:
            return super().multi_cell(w, h, text, *a, **k)
        # بدون HarfBuzz: تقسيم الأسطر منطقياً أولاً ثم عكس كل سطر على حدة
        import arabic_reshaper
        width = (w or (self.w - self.r_margin - self.get_x())) - 2 * self.c_margin
        lines = []
        for para in str(text).split("\n"):
            cur = ""
            for word in para.split(" "):
                cand = (cur + " " + word).strip()
                if cur and self.get_string_width(arabic_reshaper.reshape(cand)) > width:
                    lines.append(cur)
                    cur = word
                else:
                    cur = cand
            lines.append(cur)
        k.setdefault("new_x", XPos.LMARGIN)
        k.setdefault("new_y", YPos.NEXT)
        align = k.pop("align", a[2] if len(a) > 2 else "R")
        x0 = self.get_x()
        for ln in lines:
            self.set_x(x0)
            super().cell(w, h, _visual(ln), align=align, new_x=XPos.LEFT, new_y=YPos.NEXT)
        self.set_x(self.l_margin)

    def header(self):
        self.set_font("Tajawal", "", 9)
        self.set_text_color(100, 116, 139)
        self.cell(0, 6, "MEME – المحاكي الذكي لتصنيع وتحليل ألياف الحرير الصناعي من السليلوز",
                  align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_draw_color(15, 118, 110)
        self.line(15, self.get_y(), 195, self.get_y())
        self.ln(3)
        self.set_text_color(20, 20, 20)

    def footer(self):
        self.set_y(-12)
        self.set_font("Tajawal", "", 8)
        self.set_text_color(120, 120, 120)
        self.cell(0, 6, f"صفحة {self.page_no()}", align="C")

    def h1(self, text):
        self.set_font("Tajawal", "B", 16)
        self.set_text_color(15, 118, 110)
        self.multi_cell(0, 9, text, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(20, 20, 20)
        self.ln(1)

    def h2(self, text):
        self.ln(2)
        self.set_font("Tajawal", "B", 12.5)
        self.set_text_color(30, 64, 120)
        self.multi_cell(0, 7, text, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        self.set_text_color(20, 20, 20)

    def para(self, text, size=10):
        self.set_font("Tajawal", "", size)
        self.multi_cell(0, 6, text, align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    def table(self, rows, widths, header=True, size=9):
        self.set_font("Tajawal", "", size)
        x0 = self.w - self.r_margin
        for i, row in enumerate(rows):
            h = 6.5
            if self.get_y() + h > self.h - 20:
                self.add_page()
            self.set_x(self.l_margin)
            x = x0
            y = self.get_y()
            for txt, w in zip(row, widths):
                x -= w
                self.set_xy(x, y)
                if header and i == 0:
                    self.set_fill_color(224, 242, 241)
                    self.set_font("Tajawal", "B", size)
                    self.cell(w, h, str(txt), border=1, align="C", fill=True)
                    self.set_font("Tajawal", "", size)
                else:
                    self.cell(w, h, str(txt), border=1, align="R")
            self.set_xy(self.l_margin, y + h)


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def _charts(res: dict) -> list[bytes]:
    setup_font()
    imgs = []
    pr = res.get("profiles")
    if pr:
        f = pr["formation"]
        fig, ax = plt.subplots(figsize=(7.5, 3.2), dpi=150)
        ax.plot(f["x"], f["diameter"] * 1e6, color="#0f766e", lw=2, label=ar("القطر (µm)"))
        ax2 = ax.twinx()
        ax2.plot(f["x"], f["coagulation"], color="#b45309", lw=1.6, ls="--", label=ar("التخثر"))
        ax2.plot(f["x"], f["regeneration"], color="#7c3aed", lw=1.6, ls=":", label=ar("إعادة التكوين"))
        ax.set_yscale("log")
        ax.set_xlabel(ar("المسافة على خط الغزل (m)"))
        ax.set_ylabel(ar("القطر (µm)"))
        ax2.set_ylabel(ar("النسبة (0–1)"))
        ax.set_title(ar("مقطع تكوين الألياف (نتيجة محاكاة)"))
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=8, loc="center right")
        ax.grid(alpha=0.3)
        fig.tight_layout()
        b = io.BytesIO()
        fig.savefig(b, format="png")
        plt.close(fig)
        imgs.append(b.getvalue())
        fc = pr["flow_curve"]
        fig, ax = plt.subplots(figsize=(7.5, 3.0), dpi=150)
        ax.loglog(fc["gamma"], fc["eta"], color="#1d4ed8", lw=2)
        ax.axvline(res["flow"]["gamma_w"], color="#dc2626", ls="--", lw=1.2)
        ax.text(res["flow"]["gamma_w"], fc["eta"].max(), ar(" معدل القص في الفوهة"), color="#dc2626", fontsize=8, va="top")
        ax.set_xlabel(ar("معدل القص (1/s)"))
        ax.set_ylabel(ar("اللزوجة (Pa·s)"))
        ax.set_title(ar("منحنى اللزوجة – ترقق القص"))
        ax.grid(alpha=0.3, which="both")
        fig.tight_layout()
        b = io.BytesIO()
        fig.savefig(b, format="png")
        plt.close(fig)
        imgs.append(b.getvalue())
    fac = res["stability"]["factors"]
    fig, ax = plt.subplots(figsize=(7.5, 2.8), dpi=150)
    ax.barh([ar(x["name"]) for x in fac], [x["score"] for x in fac], color="#0d9488")
    ax.set_xlim(0, 1.05)
    ax.set_title(ar("درجات عوامل الاستقرار (1 = ممتاز)"))
    fig.tight_layout()
    b = io.BytesIO()
    fig.savefig(b, format="png")
    plt.close(fig)
    imgs.append(b.getvalue())
    return imgs


def build_report(exp_name: str, res: dict, *, ai_text: str | None = None, ai_pred: dict | None = None,
                 created: str | None = None) -> bytes:
    pdf = ArabicPDF()
    pdf.add_page()
    pdf.h1("تقرير محاكاة MEME")
    pdf.para("اسم المشروع: MEME – المحاكي الذكي لتصنيع وتحليل ألياف الحرير الصناعي من السليلوز")
    pdf.para(f"اسم التجربة: {exp_name}")
    pdf.para(f"تاريخ المحاكاة: {created or dt.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    pdf.para(f"نوع التصنيع: {CHOICES['process'][res['process']]}")
    pdf.para(f"المادة الخام: {CHOICES['raw_material'][res['params']['raw_material']]}")
    pdf.para(f"النموذج الريولوجي: {CHOICES['rheology_model'][res['params']['rheology_model']]} – "
             f"نمط التحكم: {CHOICES['pressure_mode'][res['params']['pressure_mode']]}")
    pdf.set_text_color(180, 83, 9)
    pdf.para("تنبيه: جميع القيم نتائج حسابية من نماذج مبسطة ذات ثوابت معايرة تعليمياً، وليست قياسات مخبرية.", 9)
    pdf.set_text_color(20, 20, 20)

    pdf.h2("1. المتغيرات المستخدمة")
    rows = [["المتغير", "القيمة", "الوحدة"]]
    for k, v in res["params"].items():
        if k in SPEC_BY_KEY and res["process"] in SPEC_BY_KEY[k].processes:
            s = SPEC_BY_KEY[k]
            rows.append([s.label, _fmt(v), s.unit])
    pdf.table(rows, [120, 30, 30])

    pdf.h2("2. المعادلات المستخدمة")
    for m in MODELS:
        pdf.set_font("Tajawal", "B", 10)
        pdf.multi_cell(0, 6, f"• {m['name']}", align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_font("Tajawal", "", 9)
        pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")
        pdf.multi_cell(0, 5.5, m["text"], align="C", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
        pdf.multi_cell(0, 5.5, f"الرموز: {m['symbols']} | الحدود: {m['limits']} | المصدر: {m['source']}",
                       align="R", new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    pdf.add_page()
    pdf.h2("3. النتائج")
    summ = summarize(res)
    rows = [["النتيجة", "القيمة"]] + [[k, _fmt(v)] for k, v in summ.items()]
    pdf.table(rows, [120, 50])
    pdf.para(f"تصنيف الاستقرار: {res['stability']['label']}")

    if pdf.get_y() > 150:
        pdf.add_page()
    pdf.h2("4. الرسوم البيانية")
    for img in _charts(res):
        if pdf.get_y() > 200:
            pdf.add_page()
        pdf.image(io.BytesIO(img), x=15, w=180)
        pdf.ln(2)

    pdf.add_page()
    pdf.h2("5. تحليل الذكاء الاصطناعي")
    if ai_pred:
        rows = [["الخاصية", "توقع النموذج", "نطاق 5–95%"]]
        from ai.model_training import TARGET_LABELS
        for t, v in ai_pred["targets"].items():
            rows.append([TARGET_LABELS[t], f"{v['mean']:.3g}", f"{v['p5']:.3g} – {v['p95']:.3g}"])
        pdf.table(rows, [80, 45, 45])
        if ai_pred.get("out_of_range"):
            pdf.para("تحذير: بعض المدخلات خارج نطاق بيانات التدريب: " + "؛ ".join(ai_pred["out_of_range"]), 9)
    if ai_text:
        pdf.para(ai_text, 9.5)
    if not ai_pred and not ai_text:
        pdf.para("لم يُرفق تحليل ذكاء اصطناعي بهذه التجربة.")
    pdf.para(SYNTHETIC_DISCLAIMER + " توقعات النموذج ليست نتائج علمية مؤكدة.", 9)

    pdf.h2("6. التفسير العلمي")
    for line in interpret(res, fiber_ranges()):
        pdf.para("• " + line, 9.5)

    pdf.h2("7. حدود النموذج")
    for line in LIMITATIONS + res.get("warnings", []):
        pdf.para("• " + line, 9)

    pdf.h2("8. المصادر")
    pdf.set_text_shaping(use_shaping_engine=True, direction="ltr")
    pdf.set_font("Tajawal", "", 8.5)
    for k, v in SOURCES.items():
        pdf.multi_cell(0, 5, f"[{k}] {v}", align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
    pdf.set_text_shaping(use_shaping_engine=True, direction="rtl", script="arab", language="ara")
    return bytes(pdf.output())


