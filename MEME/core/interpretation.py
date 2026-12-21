"""توليد تفسير علمي عربي لنتائج المحاكاة ولمقارنة التجارب (مبني على قواعد شفافة)."""
from __future__ import annotations

from .constants import BAR


def interpret(res: dict, ref_ranges: dict | None = None) -> list[str]:
    p, fl, fb, so, ch = res["params"], res["flow"], res["fiber"], res["solution"], res["chemistry"]
    out: list[str] = []
    out.append(
        f"درجة البلمرة عند الغزل ≈ {ch['dp_spin']:.0f} (من {ch['dp0']:.0f} في المادة الخام)، "
        f"والمحلول في النظام «{so['regime']}» (c[η] ≈ {so['overlap']:.1f})، لذا فاللزوجة عند القص الصفري "
        f"η0 ≈ {so['eta0']:.3g} Pa·s."
    )
    out.append(
        f"عند معدل قص جداري ≈ {fl['gamma_w']:.3g} s⁻¹ تنخفض اللزوجة الظاهرية إلى ≈ {fl['eta_wall']:.3g} Pa·s "
        f"بسبب ترقق القص؛ فرق الضغط عبر الفوهة ≈ {fl['dp_capillary']/BAR:.3g} bar "
        f"والضغط المطلق قبل الفوهة ≈ {fl['p_before_abs']/BAR:.3g} bar."
        if p["rheology_model"] != "newtonian" else
        f"النموذج النيوتوني يفترض لزوجة ثابتة = η0؛ لذلك فرق الضغط ({fl['dp_capillary']/BAR:.3g} bar) "
        "مبالغ فيه لمحلول بوليمري مترقق بالقص. استخدم نموذج Cross لتقدير أكثر واقعية."
    )
    out.append(
        f"سرعة خروج المحلول ≈ {fb['v0']*60:.3g} m/min وسرعة السحب {p['takeup_speed']:.0f} m/min، "
        f"أي نسبة سحب للخيط السائل ≈ {fb['spin_stretch']:.3g}؛ وبحفظ الكتلة تكون الكثافة الطولية "
        f"≈ {fb['dtex']:.3g} dtex والقطر الجاف المكافئ ≈ {fb['diameter_um']:.3g} µm."
    )
    out.append(
        f"معامل التوجه المقدّر ≈ {fb['orientation']:.2f}، ما يعطي متانة تقديرية ≈ {fb['tenacity']:.2f} cN/dtex "
        f"واستطالة ≈ {fb['elongation']:.0f}%. زيادة نسبة السحب ترفع التوجه والمتانة وتخفض الاستطالة."
    )
    if fb["coag_exit"] < 0.85:
        out.append(f"التخثر عند مخرج الحمام {fb['coag_exit']*100:.0f}% فقط: زمن الإقامة ({fb['t_bath']:.2f} s) "
                   "غير كافٍ؛ يُقترح تطويل مسار الحمام أو خفض سرعة السحب أو رفع حرارة الحمام.")
    st = res["stability"]
    out.append(f"مؤشر الاستقرار = {st['score']:.0f}/100 ({st['label']})."
               + (" العوامل المحدِّدة: " + "، ".join(st["limiting"]) + "." if st["limiting"] else ""))
    if ref_ranges:
        rr = ref_ranges.get(res["process"], {})
        for key, val, name in (("tenacity", fb["tenacity"], "المتانة"), ("elongation", fb["elongation"], "الاستطالة"),
                               ("regain", fb["regain"], "استعادة الرطوبة")):
            if key in rr:
                lo, hi = rr[key]
                pos = "ضمن" if lo <= val <= hi else ("أقل من" if val < lo else "أعلى من")
                out.append(f"{name} المحسوبة ({val:.3g}) {pos} النطاق المنشور [{lo:g} – {hi:g}].")
    return out


def compare_text(names: list[str], summaries: list[dict]) -> list[str]:
    """تفسير الفروق بين تجربتين أو أكثر (بالنسبة للتجربة الأولى)."""
    if len(summaries) < 2:
        return ["اختر تجربتين على الأقل للمقارنة."]
    base = summaries[0]
    lines = []
    keys = ["اللزوجة η0 (Pa·s)", "فرق الضغط عبر الفوهة (bar)", "الكثافة الطولية (dtex)",
            "المتانة (cN/dtex)", "الاستطالة عند القطع (%)", "مؤشر الاستقرار"]
    for n, s in zip(names[1:], summaries[1:]):
        parts = []
        for k in keys:
            a, b = base.get(k), s.get(k)
            if a is None or b is None or a == 0:
                continue
            ch = (b - a) / abs(a) * 100
            if abs(ch) >= 2:
                parts.append(f"{k}: {'+' if ch > 0 else ''}{ch:.0f}%")
        lines.append(f"«{n}» مقارنةً بـ«{names[0]}»: " + ("، ".join(parts) if parts else "فروق طفيفة (< 2%)."))
    lines.append("تذكير علمي: ارتفاع اللزوجة يرفع فرق الضغط؛ زيادة السحب ترفع المتانة وتقلل الاستطالة والقطر.")
    return lines
