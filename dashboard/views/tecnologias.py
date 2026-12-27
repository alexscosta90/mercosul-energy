from html import escape

import streamlit as st

from src import components as ui
from src import theme
from src.metrics import annual, describe, diff
from src.queries import annual_data

TECH = {"Solar": ("solar", ui.SUN), "Eólica": ("eolica", ui.WIND)}
UNITS = {"%": "Participação (%)", "TWh": "Geração (TWh)"}


def observation(data, code, year, key):
    row = data.get((code, year), {})
    volume = row.get(key)
    share = row.get(key + "_p") if row.get("g") and volume is not None else None
    return volume, share


def comparison(data, names, countries, year, unit):
    fig = ui.figure(74 * len(countries) + 52)
    labels = [names[c] for c in countries]
    for title, (key, color) in TECH.items():
        points = [observation(data, c, year, key) for c in countries]
        values = [p[unit == "%"] for p in points]
        fig.add_bar(
            name=title,
            y=labels,
            x=values,
            orientation="h",
            marker_color=color,
            text=[describe(v, unit) for v in values],
            textposition="outside",
            textfont={"color": "#F1F5F9", "size": 12},
            cliponaxis=False,
            customdata=[[describe(v, "TWh"), describe(p, "%")] for v, p in points],
            hovertemplate="<b>%{y} · "
            + title
            + "</b><br>Geração elétrica · %{customdata[0]}<br>Participação · %{customdata[1]}<extra></extra>",
        )
    fig.update_layout(
        barmode="group",
        bargap=0.30,
        bargroupgap=0.12,
        barcornerradius=4,
        margin={"l": 4, "r": 88, "b": 6, "t": 4},
    )
    fig.update_yaxes(
        autorange="reversed",
        categoryorder="array",
        categoryarray=labels,
        type="category",
        automargin=True,
        showgrid=False,
        ticklabelstandoff=6,
    )
    fig.update_xaxes(
        rangemode="tozero",
        nticks=5,
        automargin=True,
        showgrid=True,
        gridcolor="#293A52",
        ticksuffix="%" if unit == "%" else "",
    )
    return fig


def history_chart(years, series, unit, limit):
    fig = ui.figure(232)
    for title, values in series.items():
        color = TECH[title][1]
        # Plotly omite pontos nulos no hover unificado. Indicar a lacuna na outra curva.
        text = []
        for i, value in enumerate(values):
            missing = "".join(
                f"<br>{name} · sem dados"
                for name, other in series.items()
                if name != title and other[i] is None
            )
            text.append(f"{title} · {describe(value, unit)}{missing}")
        fig.add_scatter(
            name=title,
            x=years,
            y=values,
            mode="lines+markers",
            line={"color": color, "width": 2.5},
            marker={
                "size": [7 if y == years[-1] else 4 for y in years],
                "color": color,
                "opacity": 1,
            },
            connectgaps=False,
            cliponaxis=False,
            text=text,
            hovertemplate="%{text}<extra></extra>",
        )
    fig.update_xaxes(
        fixedrange=False,
        range=[years[0] - 0.45, years[-1] + 0.45],
        tickformat="d",
        hoverformat="d",
        nticks=5,
        dtick=1 if len(years) <= 4 else None,
        ticklabelstandoff=4,
        automargin=True,
    )
    fig.update_yaxes(
        fixedrange=False,
        range=[0, limit],
        nticks=5,
        automargin=True,
        ticksuffix="%" if unit == "%" else "",
    )
    fig.update_layout(
        margin={"l": 2, "r": 14, "t": 10, "b": 2},
        hovermode="x unified",
        dragmode="zoom",
        hoverdistance=-1,
        modebar={"remove": ["pan2d", "select2d", "lasso2d", "autoScale2d", "toImage"]},
    )
    return fig


def history(data, names, countries, years):
    with ui.panel("tech_history", "Evolução histórica por país"):
        with st.container(horizontal=True, gap="small"):
            unit = st.radio(
                "Unidade",
                list(UNITS),
                format_func=UNITS.get,
                horizontal=True,
                key="tech_history_unit",
            )
            scale = st.radio(
                "Escala", ["Individual", "Compartilhada"], horizontal=True, key="tech_scale"
            )
        series = {
            c: {
                title: [observation(data, c, y, key)[unit == "%"] for y in years]
                for title, (key, _) in TECH.items()
            }
            for c in countries
        }
        peaks = {
            c: max((v for curve in curves.values() for v in curve if v is not None), default=None)
            for c, curves in series.items()
        }
        shared = max((v for v in peaks.values() if v is not None), default=None)
        label = (
            "Escala individual por país"
            if scale == "Individual"
            else "Escala compartilhada entre países"
        )
        st.caption(
            f"**{label}** · {years[0]}–{years[-1]} · Arraste para ampliar e dê dois cliques para restaurar."
        )
        with st.grid(min(2, len(countries)), min_column_width=300):
            for c, curves in series.items():
                with st.container(border=True, gap=None):
                    final = "".join(
                        f'<span style="color:{TECH[title][1]}">{title} <b>{describe(values[-1], unit)}</b></span>'
                        for title, values in curves.items()
                    )
                    st.html(f"""<div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:4px 10px">
                    <b style="color:{ui.country(c)}">{escape(names[c])}</b>
                    <div style="display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px"><span style="color:#B8C6DA">{years[-1]}</span>{final}</div></div>""")
                    if peaks[c] is None:
                        st.caption("Sem dados no período selecionado.")
                        continue
                    peak = peaks[c] if scale == "Individual" else shared
                    st.plotly_chart(
                        history_chart(years, curves, unit, float(peak) * 1.1 or 1),
                        theme=None,
                        key=f"tech_series_{c}",
                        alt=f"Solar e eólica em {names[c]} · {unit}",
                        config={
                            "displayModeBar": "hover",
                            "displaylogo": False,
                            "scrollZoom": False,
                            "doubleClick": "reset",
                        },
                    )


def tecnologias(tables, names, countries, start, end):
    if not ui.begin("Solar e eólica", names, countries, start, end):
        return
    data = annual_data(tables, countries)
    years = list(range(start, end + 1))
    regional = {y: annual(data, countries, y) for y in years}
    now = regional[end]
    growth = diff(now["combined"], regional[start]["combined"]) if start < end else None
    theme.tiles(
        [
            ui.kpi("Solar", now["solar"], "TWh", str(end), ui.SUN),
            ui.kpi("Eólica", now["eolica"], "TWh", str(end), ui.WIND),
            ui.kpi(
                "Participação conjunta",
                now["combined_pct"],
                "%",
                "Da geração elétrica total",
                ui.GREEN,
            ),
            ui.kpi("Expansão conjunta", growth, "TWh", ui.ends(start, end), ui.CYAN, True),
        ]
    )
    history(data, names, countries, years)
    with ui.panel("tech_comparison", "Participação solar e eólica na matriz elétrica"):
        with st.container(horizontal=True, vertical_alignment="center", gap="large"):
            year = st.selectbox("Ano de referência", years[::-1], width=170, key="tech_year")
            unit = st.radio(
                "Unidade",
                list(UNITS),
                format_func=UNITS.get,
                horizontal=True,
                key="tech_comparison_unit",
            )
        st.html(
            f'<div class="legend"><span><i style="border-color:{ui.SUN}"></i>Solar</span><span><i style="border-color:{ui.WIND}"></i>Eólica</span></div>'
        )
        fig = comparison(data, names, countries, year, unit)
        ui.show(fig, f"Solar e eólica por país em {year} · {unit}")
        if any(v is None for trace in fig.data for v in trace.x):
            st.caption("Barras sem valor indicam dados ausentes ou participação indefinida.")
    with st.expander("Dados e método de cálculo"):
        st.caption(
            f"O ano de referência controla as barras. Os cartões usam o ano final ({end}) e a expansão conjunta compara os extremos do período em TWh. As séries usam os anos do filtro global. As participações nacionais de cada tecnologia vêm da Gold. A participação conjunta na matriz elétrica é a soma da geração solar e eólica dividida pela geração elétrica total dos países selecionados. O traço indica dado ausente ou participação indefinida. Lacunas interrompem a linha."
        )
        st.dataframe(
            [
                {
                    "País": names[c],
                    "Ano": y,
                    "Tecnologia": tech,
                    "Geração": describe(volume, "TWh"),
                    "Participação": describe(pct, "%"),
                }
                for y in reversed(years)
                for c in countries
                for tech, (key, _) in TECH.items()
                for volume, pct in [observation(data, c, y, key)]
            ],
            hide_index=True,
            width="stretch",
        )
