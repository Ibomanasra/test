"""رسوم Plotly التفاعلية بعناوين عربية."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go

FONT = "Tajawal, Cairo, 'Segoe UI', sans-serif"
PALETTE = ["#2ee6d6", "#60a5fa", "#e8c26a", "#a78bfa", "#fb7185", "#22d3ee", "#a3e635", "#94a3b8"]


def style(fig: go.Figure, title: str = "", height: int = 380, legend: bool = True) -> go.Figure:
    fig.update_layout(
        title={"text": title, "x": 0.98, "xanchor": "right", "font": {"size": 15}},
        font={"family": FONT, "size": 13},
        height=height, margin={"l": 50, "r": 30, "t": 55 if title else 25, "b": 45},
        template="plotly_dark", showlegend=legend,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(255,255,255,0.02)",
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "right", "x": 1},
        hoverlabel={"font": {"family": FONT}},
        colorway=PALETTE,
    )
    return fig


def lines(df: pd.DataFrame, x: str, ys: list[str], title: str = "", logy: bool = False, logx: bool = False,
          height: int = 360, ytitle: str | None = None, dash: dict | None = None) -> go.Figure:
    fig = go.Figure()
    for i, y in enumerate(ys):
        fig.add_trace(go.Scatter(x=df[x], y=df[y], name=y, mode="lines",
                                 line={"width": 2.6, "dash": (dash or {}).get(y, "solid")}))
    fig.update_xaxes(title=x, type="log" if logx else "linear")
    fig.update_yaxes(title=ytitle or (ys[0] if len(ys) == 1 else ""), type="log" if logy else "linear")
    return style(fig, title, height, legend=len(ys) > 1)


def gauge(value: float, title: str, label: str = "") -> go.Figure:
    color = "#4ade80" if value >= 70 else ("#fbbf24" if value >= 40 else "#f87171")
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=value, number={"suffix": " / 100", "font": {"size": 26}},
        title={"text": f"{title}<br><span style='font-size:13px;color:{color}'>{label}</span>"},
        gauge={"axis": {"range": [0, 100]}, "bar": {"color": color},
               "steps": [{"range": [0, 40], "color": "rgba(248,113,113,.18)"}, {"range": [40, 70], "color": "rgba(251,191,36,.16)"},
                         {"range": [70, 100], "color": "rgba(74,222,128,.16)"}]}))
    fig = style(fig, "", 260, legend=False)
    fig.update_layout(margin={"l": 30, "r": 30, "t": 80, "b": 10}, font={"size": 14})
    return fig


def bar_h(labels, values, title="", color="#2ee6d6", height=320, xtitle="") -> go.Figure:
    fig = go.Figure(go.Bar(x=values, y=labels, orientation="h", marker_color=color,
                           text=[f"{v:.3g}" for v in values], textposition="auto"))
    fig.update_xaxes(title=xtitle)
    fig.update_yaxes(autorange="reversed")
    return style(fig, title, height, legend=False)


def parity(df: pd.DataFrame, title: str) -> go.Figure:
    ref = df.columns[0]
    fig = go.Figure()
    for i, c in enumerate(df.columns[1:]):
        fig.add_trace(go.Scatter(x=df[ref], y=df[c], mode="markers", name=c, opacity=0.65,
                                 marker={"size": 6, "color": PALETTE[i + 1]}))
    lo, hi = float(np.nanmin(df.values)), float(np.nanmax(df.values))
    fig.add_trace(go.Scatter(x=[lo, hi], y=[lo, hi], mode="lines", name="تطابق تام y = x",
                             line={"dash": "dash", "color": "#94a3b8"}))
    fig.update_xaxes(title="القيمة المرجعية (من المحاكي)")
    fig.update_yaxes(title="القيمة المتوقعة")
    return style(fig, title, 400)


def heatmap(df: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure(go.Heatmap(z=df.values, x=list(df.columns), y=list(df.index), zmin=-1, zmax=1,
                               colorscale="RdBu", reversescale=True,
                               text=np.round(df.values, 2), texttemplate="%{text}", textfont={"size": 10}))
    return style(fig, title, 560, legend=False)


def range_chart(df: pd.DataFrame, prop: str, title: str, sim_value: float | None = None,
                sim_label: str = "قيمة المحاكاة") -> go.Figure:
    sub = df[df["property_key"] == prop]
    fig = go.Figure()
    for i, (_, r) in enumerate(sub.iterrows()):
        fig.add_trace(go.Scatter(x=[r["min"], r["max"]], y=[r["fiber_ar"]] * 2, mode="lines+markers",
                                 line={"width": 12, "color": PALETTE[i % len(PALETTE)]}, name=r["fiber_ar"],
                                 hovertemplate=f"{r['fiber_ar']}: %{{x}} {r['unit']}<extra>المصدر: {r['source']}</extra>"))
    if sim_value is not None:
        fig.add_vline(x=sim_value, line_dash="dash", line_color="#e8c26a",
                      annotation_text=sim_label, annotation_position="top")
    unit = sub["unit"].iloc[0] if len(sub) else ""
    fig.update_xaxes(title=f"{sub['property_ar'].iloc[0] if len(sub) else prop} ({unit})")
    return style(fig, title, 320, legend=False)


def radar(categories: list[str], series: dict[str, list[float]], title: str) -> go.Figure:
    fig = go.Figure()
    for name, vals in series.items():
        fig.add_trace(go.Scatterpolar(r=vals + vals[:1], theta=categories + categories[:1], fill="toself",
                                      name=name, opacity=0.55))
    fig.update_layout(polar={"radialaxis": {"visible": True, "range": [0, 1]}})
    return style(fig, title, 460)


def gantt(df: pd.DataFrame, title: str) -> go.Figure:
    fig = go.Figure()
    for i, r in df.iterrows():
        fig.add_trace(go.Bar(x=[max(r["المدة (ساعة)"], 0.05)], y=[r["المرحلة"]], base=[r["البداية (ساعة)"]],
                             orientation="h", marker_color=PALETTE[i % len(PALETTE)], name=r["المرحلة"],
                             hovertemplate="%{y}: من %{base:.1f} لمدة %{x:.1f} ساعة<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title="الزمن (ساعة)")
    return style(fig, title, 340, legend=False)


def multi_axis_time(df: pd.DataFrame, x: str, cols: list[str], title: str, height: int = 520) -> go.Figure:
    """رسوم متعددة صغيرة (subplots) مشتركة المحور الزمني."""
    from plotly.subplots import make_subplots
    fig = make_subplots(rows=len(cols), cols=1, shared_xaxes=True, vertical_spacing=0.04, subplot_titles=cols)
    for i, c in enumerate(cols, start=1):
        fig.add_trace(go.Scatter(x=df[x], y=df[c], mode="lines", name=c,
                                 line={"width": 2.2, "color": PALETTE[(i - 1) % len(PALETTE)]}), row=i, col=1)
    fig.update_xaxes(title=x, row=len(cols), col=1)
    fig = style(fig, title, height, legend=False)
    fig.update_annotations(font_size=12, xanchor="right", x=1)
    return fig
