"""Comparação dos extremos do período na página de matriz elétrica."""

from html import escape

import streamlit as st

from src import components as ui
from src.metrics import describe, diff


def transition_rows(data, countries, start, end):
    generation, _, renewables = data

    def endpoint(code, year):
        volume, share = renewables.get((code, year), (None, None))
        return volume, share if generation.get((code, year)) else None

    rows = []
    for code in countries:
        initial_volume, initial = endpoint(code, start)
        final_volume, final = endpoint(code, end)
        change = diff(final, initial) if start != end else None
        rows.append((code, initial, final, change, initial_volume, final_volume))
    return sorted(rows, key=lambda r: (r[3] is None, -(r[3] or 0), r[0]))


def dumbbell(rows, names, start, end):
    fig = ui.figure(60 * len(rows) + 48)
    labels = []
    for i, (code, first, last, change, v0, v1) in enumerate(rows):
        color = ui.country(code)
        country = escape(names[code])
        delta = describe(change, "p.p.", True)
        labels.append(f"<b>{country}</b>")
        tooltip = (
            f"<b>{country}</b><br>{start} · {describe(first, '%')} · {describe(v0, 'TWh')}"
            f"<br>{end} · {describe(last, '%')} · {describe(v1, 'TWh')}"
            f"<br>Variação · {delta}<extra></extra>"
        )
        fig.add_scatter(
            x=[first, last],
            y=[i, i],
            mode="lines+markers",
            name=names[code],
            line={"color": color, "width": 3},
            marker={
                "size": [17, 9],
                "color": color,
                "symbol": ["circle-open", "circle"],
                "line": {"width": [2, 0], "color": color},
            },
            cliponaxis=False,
            hovertemplate=tooltip,
        )
        fig.add_annotation(
            x=1,
            xref="paper",
            xanchor="left",
            xshift=14,
            y=i,
            text=f"<b>{delta}</b>",
            font={"color": color, "size": 12},
            showarrow=False,
        )
    fig.update_xaxes(
        range=[0, 100],
        tickvals=[0, 25, 50, 75, 100],
        ticksuffix="%",
        showgrid=True,
        gridcolor="#304058",
        layer="below traces",
    )
    fig.update_yaxes(
        range=[len(rows) - 0.5, -0.5],
        tickvals=list(range(len(rows))),
        ticktext=labels,
        ticklabelstandoff=12,
        showgrid=False,
        layer="below traces",
    )
    fig.update_layout(margin={"l": 82, "r": 98, "t": 6, "b": 32}, hovermode="closest")
    return fig


def transition_panel(data, names, countries, start, end):
    with ui.panel("transition", "Transição energética por país"):
        if start == end:
            st.info(
                "Selecione dois anos distintos no filtro de período para comparar a participação renovável na matriz elétrica."
            )
            return
        rows = transition_rows(data, countries, start, end)
        st.html(
            f'<div class="mix-legend"><b>Participação renovável na matriz elétrica</b><span>○ {start}</span><span>● {end}</span><span>Variação em pontos percentuais</span></div>'
        )
        ui.show(
            dumbbell(rows, names, start, end),
            f"Variação da participação renovável na matriz elétrica entre {start} e {end} em pontos percentuais",
        )
        if any(row[3] is None for row in rows):
            st.caption("O traço indica participação indefinida em pelo menos um dos anos.")
        if any(row[3] == 0 for row in rows):
            st.caption("Marcadores coincidentes indicam a mesma participação nos dois anos.")
