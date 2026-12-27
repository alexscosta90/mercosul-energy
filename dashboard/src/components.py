"""Componentes das análises Gold, com as mesmas escalas e cartões do Panorama."""

from contextlib import contextmanager
from html import escape

import streamlit as st

from src import theme
from src.charts import COLORS, CYAN, figure
from src.metrics import br, describe

GREEN = "#36D399"
FOSSIL = "#F58C68"
SUN = "#FFD166"
WIND = "#928BFF"
VIOLET = "#B6A5FF"
GREY = "#B8C6DA"


def kpi(title, value, unit, foot, tone=CYAN, signed=False):
    return (
        title,
        br(value, signed),
        unit if value is not None else "",
        foot if value is not None else "Indefinido",
        tone,
    )


def begin(title, names, countries, start, end):
    theme.heading(" · ".join(names[c] for c in countries) + f"   |   {start}–{end}", end, title)
    if not countries:
        st.info("Selecione pelo menos um país nos filtros laterais.")
    return bool(countries)


@contextmanager
def panel(key, title, caption=None):
    st.html(f"<style>.st-key-{key}{{background:#152033;border-radius:14px}}</style>")
    with st.container(border=True, key=key):
        st.html(f'<div class="analysis-title">{escape(title)}</div>')
        if caption:
            st.caption(caption)
        yield


def show(fig, alt):
    st.plotly_chart(fig, theme=None, alt=alt, config={"displayModeBar": False, "scrollZoom": False})


def finish(notes, rows, method):
    with panel("notes", "Destaques da seleção"), st.grid(len(notes), min_column_width=200):
        for title, body in notes:
            st.markdown(f"**{title}**  \n{body}")
    with st.expander("Dados e método de cálculo"):
        st.caption(method + " O traço indica valor ausente ou indefinido.")
        st.dataframe(
            rows,
            hide_index=True,
            width="stretch",
            alt="Valores dos indicadores no recorte selecionado",
        )


def country(code):
    return COLORS.get(code, VIOLET)


def layout(fig, legend=False):
    fig.update_layout(
        showlegend=legend,
        legend={
            "traceorder": "normal",
            "orientation": "h",
            "x": 0,
            "y": -0.18,
            "font": {"size": 11},
        },
        margin={"l": 5, "r": 14, "t": 14, "b": 6},
    )
    fig.update_xaxes(automargin=True)
    fig.update_yaxes(automargin=True)
    return fig


def time_axis(fig, years):
    step = max(1, (len(years) + 4) // 5)
    ticks = [y for y in years[::step] if y <= years[-1] - step] + [years[-1]]
    fig.update_xaxes(tickvals=ticks, tickformat="d")
    fig.update_layout(hovermode="x unified")
    return fig


def lines(years, series, unit, ref=None, height=280, stack=False):
    fig = figure(height)
    for name, values, color in series:
        fig.add_scatter(
            x=years,
            y=values,
            mode="lines+markers" if len(years) < 10 or not stack else "lines",
            line={"color": color, "width": 1 if stack else 2.5},
            marker={"size": 5},
            name=name,
            connectgaps=False,
            stackgroup="energy" if stack else None,
            fillcolor=color if stack else None,
            text=[describe(v, unit) for v in values],
            hovertemplate=name + " · %{text}<extra></extra>",
        )
    if stack:
        fig.update_xaxes(range=[years[0] - 0.3, years[-1] + 0.3])
    if ref is not None:
        fig.add_hline(y=ref, line_dash="dot", line_color=GREY)
    return time_axis(layout(fig, len(series) > 1), years)


def bars(labels, series, unit, mode="group", center=False, height=254):
    fig = figure(height)
    for name, values, color in series:
        fig.add_bar(
            y=labels,
            x=values,
            orientation="h",
            name=name,
            marker_color=color,
            text=[describe(v, unit, center) for v in values],
            textposition="none" if mode == "stack" or len(series) > 1 else "auto",
            insidetextanchor="middle",
            textfont={"size": 11},
            cliponaxis=False,
            hovertemplate="%{y} · " + name + "<br>%{text}<extra></extra>",
        )
    fig.update_layout(barmode=mode, bargap=0.32, barcornerradius=3)
    fig.update_yaxes(
        autorange="reversed", showgrid=False, type="category", dtick=1, ticklabelstandoff=5
    )
    fig.update_xaxes(showgrid=True, gridcolor="#293A52", nticks=5)
    if center:
        bound = (
            max([abs(float(v)) for _, values, _ in series for v in values if v is not None] + [0])
            or 1
        )
        fig.update_xaxes(range=[-bound * 1.3, bound * 1.3])
        fig.add_vline(x=0, line_color=GREY, line_width=1)
    return layout(fig, len(series) > 1)


def heatmap(years, labels, grid, unit, signed=False):
    fig = figure(max(200, len(labels) * 42 + 90))
    bound = max([abs(float(v)) for row in grid for v in row if v is not None] + [0]) or 1
    fig.add_heatmap(
        x=years,
        y=labels,
        z=grid,
        xgap=2,
        ygap=3,
        zmin=-bound if signed else 0,
        zmax=bound if signed else 100,
        colorscale=["#2DD4BF", "#32405C", "#FFAD52"] if signed else ["#20304D", "#14677D", GREEN],
        colorbar={
            "orientation": "h",
            "thickness": 8,
            "len": 0.8,
            "y": -0.4,
            "tickvals": [-bound, 0, bound] if signed else [0, 50, 100],
            "ticktext": [br(-bound), "0", br(bound)] if signed else ["0", "50", "100"],
        },
        text=[[describe(v, unit, signed) for v in row] for row in grid],
        hoverongaps=False,
        hovertemplate="%{y} · %{x}<br>%{text}<extra></extra>",
    )
    fig.update_yaxes(autorange="reversed", showgrid=False)
    return time_axis(layout(fig), years).update_layout(hovermode="closest")


def country_lines(years, countries, names, read, unit, ref=None):
    return lines(
        years, [(names[c], [read(c, y) for y in years], country(c)) for c in countries], unit, ref
    )


def matrix_heat(years, countries, names, read, unit, signed=False):
    return heatmap(
        years,
        [names[c] for c in countries],
        [[read(c, y) for y in years] for c in countries],
        unit,
        signed,
    )


def ends(start, end):
    return f"{start} → {end}" if start != end else "Escolha dois anos"
