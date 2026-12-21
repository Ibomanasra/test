"""هوية MEME البصرية: الشعار (SVG)، الألوان، والعبارة التعريفية.

الشعار: سداسي مستوحى من حلقة الغلوكوز في السليلوز (رمز توضيحي وليس نموذجاً جزيئياً)،
تخترقه ثلاثة خيوط ألياف متشابكة، مع حروف MEME هندسية مرسومة بخطوط (لا تعتمد على خط معين).
"""
from __future__ import annotations

import base64

NAME = "MEME"
TAGLINE = "MEME – مستقبل محاكاة علوم الألياف والبوليمرات"
SUBTITLE = "المحاكي الذكي لتصنيع وتحليل ألياف الحرير الصناعي من السليلوز"
COLORS = {
    "navy": "#050b1f", "navy2": "#0b1736", "turquoise": "#2ee6d6", "blue": "#3b82f6",
    "blue2": "#1d4ed8", "gold": "#e8c26a", "text": "#e6f1ff", "muted": "#8aa4c8",
}

_DEFS = """
<defs>
  <linearGradient id="{p}gT" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#5ff5e8"/><stop offset=".55" stop-color="#2ee6d6"/><stop offset="1" stop-color="#3b82f6"/>
  </linearGradient>
  <linearGradient id="{p}gB" x1="0" y1="1" x2="1" y2="0">
    <stop offset="0" stop-color="#1d4ed8"/><stop offset="1" stop-color="#60a5fa"/>
  </linearGradient>
  <linearGradient id="{p}gG" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#f6dc9a"/><stop offset="1" stop-color="#c99a3b"/>
  </linearGradient>
  <filter id="{p}glow" x="-40%" y="-40%" width="180%" height="180%">
    <feGaussianBlur stdDeviation="2.2" result="b"/>
    <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
</defs>"""


def _hex(cx, cy, r, rot=0.0):
    import math
    pts = []
    for i in range(6):
        a = math.radians(60 * i + rot)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def emblem_group(p: str = "m") -> str:
    """مجموعة SVG للرمز داخل مربع 120×120."""
    outer = " ".join(f"{x:.1f},{y:.1f}" for x, y in _hex(60, 60, 54, 30))
    ring = _hex(60, 60, 30, 30)
    inner = " ".join(f"{x:.1f},{y:.1f}" for x, y in ring)
    nodes = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{4.2 if i % 2 == 0 else 3.2}" '
        f'fill="{"url(#" + p + "gG)" if i == 4 else "#0b1736"}" stroke="url(#{p}gT)" stroke-width="1.6"/>'
        for i, (x, y) in enumerate(ring))
    fibers = (
        f'<path d="M8 78 C 30 40, 52 96, 74 54 S 104 28, 114 44" fill="none" stroke="url(#{p}gT)" stroke-width="3.2" stroke-linecap="round"/>'
        f'<path d="M6 50 C 28 84, 50 20, 72 66 S 102 92, 116 70" fill="none" stroke="url(#{p}gB)" stroke-width="2.6" stroke-linecap="round" opacity=".95"/>'
        f'<path d="M14 92 C 40 70, 46 44, 64 40 S 96 50, 108 22" fill="none" stroke="#5ff5e8" stroke-width="1.4" stroke-linecap="round" opacity=".75"/>'
    )
    return (f'<polygon points="{outer}" fill="#081230" fill-opacity=".55" stroke="url(#{p}gG)" stroke-width="1.6"/>'
            f'<g filter="url(#{p}glow)">{fibers}'
            f'<polygon points="{inner}" fill="none" stroke="url(#{p}gT)" stroke-width="2.4" stroke-linejoin="round"/>'
            f'{nodes}</g>')


def wordmark_group(p: str = "m") -> str:
    """حروف MEME هندسية: ارتفاع 60، عرض كل حرف 50، تباعد 16 (المجموع ≈ 248)."""
    m = "M{x} 60 V0 L{c} 34 L{r} 0 V60"
    e = "M{r} 0 H{x} V60 H{r} M{x} 30 H{m}"
    parts, x = [], 0
    for ch in "MEME":
        if ch == "M":
            parts.append(m.format(x=x, c=x + 25, r=x + 50))
        else:
            parts.append(e.format(x=x, r=x + 46, m=x + 34))
        x += 66
    letters = f'<path d="{" ".join(parts)}" fill="none" stroke="url(#{p}gT)" stroke-width="8.5" stroke-linejoin="miter" stroke-linecap="square"/>'
    # عقد ذهبية صغيرة عند نهاية الشريط الأوسط لكل E (لمسة جزيئية)
    golds = "".join(f'<circle cx="{xx + 40}" cy="30" r="5" fill="url(#{p}gG)"/>' for xx in (66, 198))
    return f'<g filter="url(#{p}glow)">{letters}{golds}</g>'


def emblem_svg(size: int = 120, p: str = "e") -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 120 120" '
            f'role="img" aria-label="MEME">{_DEFS.format(p=p)}{emblem_group(p)}</svg>')


def logo_svg(height: int = 64, p: str = "l", tagline: bool = False) -> str:
    """الشعار الأفقي: الرمز + الكلمة (+ العبارة اختيارياً)."""
    vb_h = 150 if tagline else 120
    w = int(height * 420 / vb_h)
    tag = ('<text x="410" y="146" text-anchor="end" font-family="Cairo,Tajawal,sans-serif" font-size="17" '
           'fill="#8aa4c8">مستقبل محاكاة علوم الألياف والبوليمرات</text>') if tagline else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{height}" viewBox="0 0 420 {vb_h}" '
            f'role="img" aria-label="MEME">{_DEFS.format(p=p)}{emblem_group(p)}'
            f'<g transform="translate(150 30)">{wordmark_group(p)}</g>{tag}</svg>')


def data_uri(svg: str) -> str:
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def write_assets(folder) -> None:
    """يكتب ملفات الشعار (SVG) إلى مجلد الأصول."""
    from pathlib import Path
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "meme_logo.svg").write_text(logo_svg(120), encoding="utf-8")
    (folder / "meme_logo_tagline.svg").write_text(logo_svg(150, tagline=True), encoding="utf-8")
    (folder / "meme_icon.svg").write_text(emblem_svg(256), encoding="utf-8")


if __name__ == "__main__":
    from pathlib import Path
    write_assets(Path(__file__).resolve().parent.parent / "assets" / "brand")
