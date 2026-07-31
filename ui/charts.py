"""Constructores Plotly con estilo institucional uniforme."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from ui.tokens import BLUE, PALETTE


def style_fig(fig, *, height=300, showlegend=False, margin=None):
    fig.update_layout(
        height=height,
        showlegend=showlegend,
        margin=margin or dict(t=10, b=10, l=0, r=0),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="gobCL, system-ui, sans-serif", size=11, color="#334155"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left"),
    )
    fig.update_xaxes(showgrid=False, zerolinecolor="#E4E9F0")
    fig.update_yaxes(showgrid=True, gridcolor="#EEF3F8", zerolinecolor="#E4E9F0")
    return fig


def bar_h(df, *, valor, categoria, color=BLUE, height=300, top=10):
    data = df.nlargest(top, valor).sort_values(valor) if not df.empty else df
    fig = px.bar(data, x=valor, y=categoria, orientation="h", color_discrete_sequence=[color])
    return style_fig(fig, height=height)


def donut(labels, values, *, color_map=None, height=300, centro="total"):
    data = pd.DataFrame({"label": list(labels), "value": list(values)})
    fig = px.pie(
        data,
        names="label",
        values="value",
        hole=.58,
        color="label" if color_map else None,
        color_discrete_map=color_map,
        color_discrete_sequence=PALETTE,
    )
    total = data["value"].sum() if not data.empty else 0
    fig.add_annotation(text=f"<b>{total:g}</b><br>{centro}", x=.5, y=.5, showarrow=False)
    return style_fig(fig, height=height, showlegend=True)


def area_ts(df, *, x, y, color, color_map=None, height=280):
    fig = px.area(
        df,
        x=x,
        y=y,
        color=color,
        color_discrete_map=color_map,
        color_discrete_sequence=PALETTE,
    )
    return style_fig(fig, height=height, showlegend=True)


def box_por_producto(df, *, valor, producto, height=300):
    fig = px.box(
        df,
        x=producto,
        y=valor,
        color=producto,
        color_discrete_sequence=PALETTE,
        points="outliers",
    )
    return style_fig(fig, height=height, showlegend=False)


def scatter_transito_decaimiento(df, *, height=320):
    fig = px.scatter(
        df,
        x="transito_h",
        y="pct_restante",
        color="radiofarmaco",
        hover_data=[c for c in ("destino", "llegada_dt") if c in df.columns],
        color_discrete_sequence=PALETTE,
    )
    return style_fig(fig, height=height, showlegend=True)
