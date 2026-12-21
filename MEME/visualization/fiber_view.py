"""العرض المجهري وثلاثي الأبعاد للألياف ومعدات الغزل.

* المقاطع العرضية: الأشكال نوعية (توضيحية) مأخوذة من الوصف المعروف في الأدبيات،
  أما القطر فمحسوب من المحاكاة عند توفره.
* توجيه الليفات الدقيقة في النموذج ثلاثي الأبعاد مشتق من معامل هيرمانز المحسوب:
  ⟨cos²θ⟩ = (2f + 1)/3.
"""
from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go

from .charts import style

SHAPES = {
    "viscose": "مسنن (Serrated) مع قشرة ولُب",
    "cupro": "دائري تقريباً بلا قشرة واضحة",
    "cotton": "كلوي مسطح مع تجويف مركزي (Lumen)",
    "silk": "مثلثي مستدير",
    "acetate": "مفصّص (Lobed / Clover)",
}


def _outline(kind: str, R: float, rng, n: int = 240):
    th = np.linspace(0, 2 * np.pi, n)
    if kind == "viscose":
        r = R * (1 + 0.07 * np.sin(16 * th + rng.uniform(0, 6)) + 0.04 * np.sin(5 * th + rng.uniform(0, 6))
                 + 0.03 * rng.standard_normal(n).cumsum() / np.sqrt(n))
        r = np.convolve(np.r_[r[-3:], r, r[:3]], np.ones(7) / 7, mode="valid")
    elif kind == "cupro":
        r = R * (1 + 0.015 * np.sin(3 * th))
    elif kind == "silk":
        r = R * (1 + 0.16 * np.cos(3 * th + rng.uniform(0, 2)))
    elif kind == "acetate":
        r = R * (1 + 0.2 * np.abs(np.cos(1.5 * th + rng.uniform(0, 2))) - 0.1)
    elif kind == "cotton":
        x = R * 1.35 * np.cos(th)
        y = R * 0.55 * np.sin(th) - R * 0.25 * np.cos(2 * th) * 0.6
        return x, y
    else:
        r = np.full_like(th, R)
    return r * np.cos(th), r * np.sin(th)


def cross_section(kind: str, diameter_um: float = 12.0, skin_fraction: float = 0.2, n_fibers: int = 7,
                  seed: int = 3, computed: bool = False) -> go.Figure:
    rng = np.random.default_rng(seed)
    R = diameter_um / 2
    fig = go.Figure()
    centers = [(0, 0)] + [(2.25 * R * math.cos(a), 2.25 * R * math.sin(a))
                          for a in np.linspace(0, 2 * np.pi, n_fibers, endpoint=False)[: n_fibers - 1]]
    fill = {"viscose": "#fde68a", "cupro": "#bfdbfe", "cotton": "#f5f5f4", "silk": "#fef9c3", "acetate": "#e9d5ff"}[kind]
    for k, (cx, cy) in enumerate(centers):
        x, y = _outline(kind, R * rng.uniform(0.9, 1.1), rng)
        fig.add_trace(go.Scatter(x=x + cx, y=y + cy, fill="toself", mode="lines", fillcolor=fill,
                                 line={"color": "#78350f" if kind == "viscose" else "#94a3b8", "width": 2},
                                 name="مقطع ليف" if k == 0 else None, showlegend=k == 0, hoverinfo="skip"))
        if kind == "viscose" and skin_fraction > 0:
            s = 1 - skin_fraction
            fig.add_trace(go.Scatter(x=x * s + cx, y=y * s + cy, fill="toself", mode="lines", fillcolor="#fef3c7",
                                     line={"color": "#b45309", "width": 1, "dash": "dot"},
                                     name="اللُّب (Core)" if k == 0 else None, showlegend=k == 0, hoverinfo="skip"))
        if kind == "cotton":
            fig.add_trace(go.Scatter(x=0.6 * R * np.cos(np.linspace(0, 6.3, 60)) + cx,
                                     y=0.08 * R * np.sin(np.linspace(0, 6.3, 60)) + cy, fill="toself",
                                     fillcolor="#0b1736", mode="lines", line={"color": "#a8a29e"},
                                     name="التجويف (Lumen)" if k == 0 else None, showlegend=k == 0, hoverinfo="skip"))
    fig.update_xaxes(title="µm", scaleanchor="y", showgrid=False, zeroline=False)
    fig.update_yaxes(title="µm", showgrid=False, zeroline=False)
    tag = "القطر محسوب من المحاكاة؛ الشكل توضيحي" if computed else "رسم توضيحي غير محسوب (قطر نموذجي)"
    return style(fig, f"المقطع العرضي – {SHAPES[kind]} ({tag})", 420)


def fiber_3d(orientation: float, diameter_um: float, crystallinity: float, n_fibrils: int = 70, seed: int = 0) -> go.Figure:
    """ليف أسطواني مع ليفات دقيقة زاوية ميلها مسحوبة من توزيع يطابق معامل التوجه f."""
    rng = np.random.default_rng(seed)
    R = diameter_um / 2
    Lz = diameter_um * 4
    th = np.linspace(0, 2 * np.pi, 40)
    z = np.linspace(0, Lz, 20)
    T, Z = np.meshgrid(th, z)
    fig = go.Figure(go.Surface(x=R * np.cos(T), y=R * np.sin(T), z=Z, opacity=0.18, showscale=False,
                               colorscale=[[0, "#2ee6d6"], [1, "#2ee6d6"]], hoverinfo="skip", name="سطح الليف"))
    f = float(np.clip(orientation, -0.49, 0.999))
    target = (2 * f + 1) / 3                         # ⟨cos²θ⟩ المطلوب
    # توزيع: cos²θ ~ Beta بمتوسط target
    k = 6.0
    a, b = max(target * k, 0.05), max((1 - target) * k, 0.05)
    cos2 = rng.beta(a, b, n_fibrils)
    angles = np.arccos(np.sqrt(cos2))
    xs, ys, zs = [], [], []
    seg = Lz / 3
    for ang in angles:
        r0 = R * math.sqrt(rng.uniform(0, 0.85))
        phi0 = rng.uniform(0, 2 * np.pi)
        x0, y0 = r0 * math.cos(phi0), r0 * math.sin(phi0)
        z0 = rng.uniform(0, Lz - seg * math.cos(ang))
        dphi = rng.uniform(0, 2 * np.pi)
        dx, dy = seg * math.sin(ang) * math.cos(dphi), seg * math.sin(ang) * math.sin(dphi)
        xs += [x0, x0 + dx, None]
        ys += [y0, y0 + dy, None]
        zs += [z0, z0 + seg * math.cos(ang), None]
    fig.add_trace(go.Scatter3d(x=xs, y=ys, z=zs, mode="lines", name="ليفات دقيقة (سلاسل موجّهة)",
                               line={"color": "#b45309", "width": 4}, hoverinfo="skip"))
    meas = (3 * np.mean(cos2) - 1) / 2
    fig.update_layout(scene={"aspectmode": "data", "xaxis_title": "µm", "yaxis_title": "µm", "zaxis_title": "محور الليف (µm)"})
    return style(fig, f"نموذج ثلاثي الأبعاد: f = {orientation:.2f} (المرسوم ≈ {meas:.2f})، قطر {diameter_um:.1f} µm، "
                      f"تبلور ≈ {crystallinity*100:.0f}%", 560)


def spinneret_3d(n_holes: int, hole_diameter_um: float, plate_mm: float = 20.0) -> go.Figure:
    """لوح فوهة الغزل مع الثقوب (يُعرض بحد أقصى 600 ثقب للوضوح)."""
    n_show = int(min(n_holes, 600))
    th = np.linspace(0, 2 * np.pi, 60)
    rr = np.linspace(0, plate_mm / 2, 2)
    T, Rr = np.meshgrid(th, rr)
    fig = go.Figure(go.Surface(x=Rr * np.cos(T), y=Rr * np.sin(T), z=np.zeros_like(T), showscale=False,
                               colorscale=[[0, "#64748b"], [1, "#cbd5e1"]], opacity=0.95, hoverinfo="skip"))
    fig.add_trace(go.Surface(x=plate_mm / 2 * np.cos(T), y=plate_mm / 2 * np.sin(T),
                             z=np.vstack([np.zeros(60), np.full(60, 2.0)]), showscale=False,
                             colorscale=[[0, "#64748b"], [1, "#64748b"]], opacity=0.7, hoverinfo="skip"))
    golden = math.pi * (3 - math.sqrt(5))
    i = np.arange(n_show)
    r = (plate_mm / 2 * 0.9) * np.sqrt((i + 0.5) / max(n_show, 1))
    a = i * golden
    fig.add_trace(go.Scatter3d(x=r * np.cos(a), y=r * np.sin(a), z=np.zeros(n_show), mode="markers",
                               marker={"size": max(2, min(8, hole_diameter_um / 25)), "color": "#e6f1ff"},
                               name=f"ثقوب (يُعرض {n_show} من {n_holes})"))
    fig.update_layout(scene={"aspectmode": "data", "xaxis_title": "mm", "yaxis_title": "mm", "zaxis_title": "mm"})
    return style(fig, f"فوهة الغزل: {n_holes} ثقباً بقطر {hole_diameter_um:.0f} µm (تمثيل مبسط)", 480)


def fringed_micelle(crystallinity: float, seed: int = 2) -> go.Figure:
    """نموذج المذيلات المهدبة: مناطق بلورية مرتبة ومناطق غير بلورية (توضيحي، نسبة المساحة ≈ التبلور)."""
    rng = np.random.default_rng(seed)
    fig = go.Figure()
    n_chains, L = 22, 100
    n_blocks = 4
    block_len = L / n_blocks * float(np.clip(crystallinity, 0.05, 0.95))
    starts = np.linspace(5, L - block_len - 5, n_blocks) + rng.uniform(-3, 3, n_blocks)
    for c in range(n_chains):
        x = np.linspace(0, L, 400)
        y = c + 0.0 * x
        amp = np.ones_like(x) * 0.45
        for s in starts:
            amp[(x > s) & (x < s + block_len)] = 0.03
        y = y + amp * np.sin(x * rng.uniform(0.6, 1.4) + rng.uniform(0, 6)) + amp * rng.normal(0, 0.25, len(x)).cumsum() / 20
        fig.add_trace(go.Scatter(x=x, y=y, mode="lines", line={"color": "#2ee6d6", "width": 1.4}, showlegend=False, hoverinfo="skip"))
    for s in starts:
        fig.add_shape(type="rect", x0=s, x1=s + block_len, y0=-0.8, y1=n_chains - 0.2,
                      fillcolor="rgba(234,179,8,.18)", line={"color": "#ca8a04", "dash": "dot"})
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return style(fig, f"المناطق البلورية (مظللة) وغير البلورية – نسبة التبلور ≈ {crystallinity*100:.0f}% (توضيحي)", 360, legend=False)
