"""العرض الجزيئي: نموذج ثلاثي الأبعاد تخطيطي لسلاسل السليلوز، وإسقاط هاورث لوحدة السيلوبيوز.

⚠ الإحداثيات تخطيطية (حلقات سداسية مع تجعيد بسيط وتكرار 0.515 nm لكل وحدة
وتدوير 180° بين الوحدات المتتالية – محور لولبي ثنائي)، وليست إحداثيات بلورية
من قياسات حيود الأشعة السينية.
"""
from __future__ import annotations

import math

import numpy as np
import plotly.graph_objects as go

from .charts import style

UNIT = 5.15      # Å طول وحدة الغلوكوز على محور السلسلة
RING = 1.45      # Å نصف قطر الحلقة التخطيطي
SHEET_DY = 8.2   # Å المسافة بين السلاسل في الطبقة (تقريبية)
SHEET_DZ = 3.9   # Å المسافة بين الطبقات (تقريبية)


def _unit_atoms(i: int, dy: float, dz: float, disorder: float, rng) -> dict:
    x0 = i * UNIT
    ang = [0, 60, 120, 180, 240, 300]
    names = ["C1", "O5", "C5", "C4", "C3", "C2"]
    pucker = [0.25, -0.25, 0.25, -0.25, 0.25, -0.25]
    pts = {}
    flip = -1 if i % 2 else 1
    for n, a, z in zip(names, ang, pucker):
        pts[n] = np.array([x0 + RING * math.cos(math.radians(a)), flip * RING * math.sin(math.radians(a)), flip * z])
    out = lambda base, d: base + np.array([d[0], flip * d[1], flip * d[2]])
    pts["O2"] = out(pts["C2"], (0.3, -1.3, 0.2))
    pts["O3"] = out(pts["C3"], (-0.3, -1.3, -0.2))
    pts["C6"] = out(pts["C5"], (-0.4, 1.3, 0.3))
    pts["O6"] = out(pts["C6"], (0.6, 1.1, 0.2))
    pts["O4"] = np.array([x0 + UNIT / 2, 0.0, 0.45 * flip])   # الأكسجين الغليكوسيدي بين C1(i) و C4(i+1)
    if disorder > 0:
        rot = rng.normal(0, disorder * 0.6)
        shift = rng.normal(0, disorder * 1.2, 3)
        c, s = math.cos(rot), math.sin(rot)
        for k in pts:
            v = pts[k] - np.array([x0, 0, 0])
            v = np.array([v[0], c * v[1] - s * v[2], s * v[1] + c * v[2]])
            pts[k] = v + np.array([x0, 0, 0]) + shift
    for k in pts:
        pts[k] = pts[k] + np.array([0.0, dy, dz])
    return pts


def cellulose_3d(n_units: int = 6, n_chains: int = 3, n_sheets: int = 2, amorphous: float = 0.0,
                 show_hbonds: bool = True, seed: int = 1) -> go.Figure:
    rng = np.random.default_rng(seed)
    atoms_c, atoms_o, bonds, hb = [], [], [], []
    for s in range(n_sheets):
        for c in range(n_chains):
            dy, dz = c * SHEET_DY + (s % 2) * SHEET_DY / 2, s * SHEET_DZ
            units = []
            for i in range(n_units):
                dis = amorphous if (i >= n_units // 2) else 0.0
                units.append(_unit_atoms(i, dy, dz, dis, rng))
            for i, u in enumerate(units):
                for n, v in u.items():
                    (atoms_o if n.startswith("O") else atoms_c).append((v, n))
                ring = ["C1", "O5", "C5", "C4", "C3", "C2", "C1"]
                for a, b in zip(ring[:-1], ring[1:]):
                    bonds.append((u[a], u[b]))
                for a, b in (("C2", "O2"), ("C3", "O3"), ("C5", "C6"), ("C6", "O6"), ("C1", "O4")):
                    bonds.append((u[a], u[b]))
                if i + 1 < len(units):
                    bonds.append((u["O4"], units[i + 1]["C4"]))
                    if show_hbonds:   # O3(i+1)–H···O5(i) رابطة هيدروجينية داخل السلسلة
                        hb.append((units[i + 1]["O3"], u["O5"], "intra"))
    # روابط هيدروجينية بين السلاسل: O6 من سلسلة مع O3/O2 الأقرب في السلسلة المجاورة
    if show_hbonds:
        O = [(v, n) for v, n in atoms_o if n in ("O6", "O2", "O3")]
        arr = np.array([v for v, _ in O])
        for k, (v, n) in enumerate(O):
            if n != "O6":
                continue
            d = np.linalg.norm(arr - v, axis=1)
            for j in np.argsort(d)[1:4]:
                if O[j][1] in ("O2", "O3") and 1.5 < d[j] < 4.2 and abs(arr[j][1] - v[1]) > 1.5:
                    hb.append((v, arr[j], "inter"))
                    break
    fig = go.Figure()
    bx, by, bz = [], [], []
    for a, b in bonds:
        bx += [a[0], b[0], None]
        by += [a[1], b[1], None]
        bz += [a[2], b[2], None]
    fig.add_trace(go.Scatter3d(x=bx, y=by, z=bz, mode="lines", line={"color": "#64748b", "width": 5},
                               name="روابط تساهمية", hoverinfo="skip"))
    for kind, color, name in (("intra", "#60a5fa", "رابطة هيدروجينية داخل السلسلة O3–H···O5"),
                              ("inter", "#f472b6", "رابطة هيدروجينية بين السلاسل")):
        hx, hy, hz = [], [], []
        for a, b, k in hb:
            if k == kind:
                hx += [a[0], b[0], None]
                hy += [a[1], b[1], None]
                hz += [a[2], b[2], None]
        if hx:
            fig.add_trace(go.Scatter3d(x=hx, y=hy, z=hz, mode="lines", name=name, hoverinfo="skip",
                                       line={"color": color, "width": 3, "dash": "dash"}))
    for arr, color, name, size in ((atoms_c, "#94a3b8", "كربون C", 5), (atoms_o, "#f87171", "أكسجين O", 6)):
        xyz = np.array([v for v, _ in arr])
        fig.add_trace(go.Scatter3d(x=xyz[:, 0], y=xyz[:, 1], z=xyz[:, 2], mode="markers", name=name,
                                   text=[n for _, n in arr], hovertemplate="%{text}<extra></extra>",
                                   marker={"size": size, "color": color, "line": {"width": 0}}))
    fig.update_layout(scene={"xaxis_title": "محور السلسلة (Å)", "yaxis_title": "Å", "zaxis_title": "Å",
                             "aspectmode": "data", "camera": {"eye": {"x": 0.3, "y": -1.6, "z": 1.0}}})
    title = "سلاسل السليلوز (β-1,4) – نموذج تخطيطي"
    if amorphous > 0:
        title += " – نصف بلوري / نصف غير بلوري"
    return style(fig, title, 560)


def haworth_svg() -> str:
    """إسقاط هاورث مبسط لوحدة السيلوبيوز مع الرابطة β-1,4 (رسم بنيوي ثابت)."""
    def ring(cx, cy, flip=False):
        pts = [(cx - 60, cy), (cx - 30, cy + 30), (cx + 30, cy + 30), (cx + 60, cy), (cx + 30, cy - 20), (cx - 30, cy - 20)]
        poly = " ".join(f"{x},{y}" for x, y in pts)
        return pts, f'<polygon points="{poly}" fill="rgba(46,230,214,.08)" stroke="#2ee6d6" stroke-width="3"/>' \
                    f'<line x1="{pts[1][0]}" y1="{pts[1][1]}" x2="{pts[2][0]}" y2="{pts[2][1]}" stroke="#2ee6d6" stroke-width="7"/>'

    p1, r1 = ring(170, 140)
    p2, r2 = ring(420, 140)
    t = lambda x, y, s, c="#e6f1ff", sz=15: f'<text x="{x}" y="{y}" font-size="{sz}" fill="{c}" text-anchor="middle" font-family="Tajawal, sans-serif">{s}</text>'
    svg = ['<svg viewBox="0 0 600 270" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-width:720px;background:transparent">', r1, r2]
    # أكسجين الحلقة
    svg += [t(p1[4][0] + 8, p1[4][1] - 6, "O", "#f87171"), t(p2[4][0] + 8, p2[4][1] - 6, "O", "#f87171")]
    # ترقيم الكربون
    for pts in (p1, p2):
        for (x, y), lab in zip([pts[3], pts[2], pts[1], pts[0], pts[5]], ["C1", "C2", "C3", "C4", "C5"]):
            svg.append(t(x + (14 if lab == "C1" else -14 if lab == "C4" else 0), y + (18 if lab in ("C2", "C3") else -4), lab, "#a5b4cf", 11))
    # المجموعات
    for pts in (p1, p2):
        svg += [f'<line x1="{pts[2][0]}" y1="{pts[2][1]}" x2="{pts[2][0]}" y2="{pts[2][1] + 30}" stroke="#94a3b8" stroke-width="2"/>',
                t(pts[2][0], pts[2][1] + 46, "OH", "#f87171", 13),
                f'<line x1="{pts[1][0]}" y1="{pts[1][1]}" x2="{pts[1][0]}" y2="{pts[1][1] - 34}" stroke="#94a3b8" stroke-width="2"/>',
                t(pts[1][0], pts[1][1] - 40, "OH", "#f87171", 13),
                f'<line x1="{pts[5][0]}" y1="{pts[5][1]}" x2="{pts[5][0]}" y2="{pts[5][1] - 34}" stroke="#94a3b8" stroke-width="2"/>',
                t(pts[5][0], pts[5][1] - 40, "CH₂OH (C6)", "#f87171", 12)]
    # الرابطة الغليكوسيدية β-1,4: C1 (الحلقة الأولى) ↑ O ↓ C4 (الحلقة الثانية)
    c1, c4 = p1[3], p2[0]
    mx = (c1[0] + c4[0]) / 2
    svg += [f'<polyline points="{c1[0]},{c1[1]} {mx},{c1[1] + 34} {c4[0]},{c4[1]}" fill="none" stroke="#a78bfa" stroke-width="3"/>',
            t(mx, c1[1] + 52, "O", "#f87171"), t(mx, c1[1] + 72, "رابطة غليكوسيدية β-1,4", "#a78bfa", 13)]
    svg += [t(170, 30, "وحدة β-D-غلوكوز", "#2ee6d6", 14), t(420, 30, "وحدة β-D-غلوكوز (مقلوبة 180°)", "#2ee6d6", 14),
            t(300, 262, "وحدة التكرار: السيلوبيوز – الصيغة العامة (C₆H₁₀O₅)ₙ", "#e6f1ff", 13), "</svg>"]
    return "".join(svg)
