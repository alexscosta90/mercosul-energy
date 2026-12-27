"""Evolução proporcional no intervalo global, sem depender da base fixa da Gold."""

from html import escape

import pandas as pd
import streamlit as st

from src import components as ui
from src import theme
from src.metrics import br, cagr, delta, diff, extreme, ratio, total
from src.queries import annual_data

OPTIONS = {"Solar": "solar", "Eólica": "eolica", "Geração total": "g", "Renováveis": "r"}
MODES = ["Comparativo", "Crescimento relativo (%)", "Crescimento absoluto (TWh)"]
UNITS = {"growth": "%", "absolute": "TWh", "pp": "p.p."}


def evolution(data, countries, start, end, key):
    """Usar os mesmos países em todas as somas. Nunca buscar uma base substituta."""
    series = {}
    for year in range(start, end + 1):
        rows = [data.get((c, year), {}) for c in countries]
        x = total(r.get(key) for r in rows)
        share = ratio(x, total(r.get("g") for r in rows)) if key != "g" else None
        if year == start:
            base, initial_share = x, share
        previous = series.get(year - 1, {}).get("x")
        series[year] = {
            "x": x,
            "base": base,
            "share": share,
            "index": ratio(x, base) if base and base > 0 else None,
            "growth": delta(x, base) if base and base > 0 else None,
            "cagr": cagr(x, base, year - start),
            "absolute": diff(x, base),
            "pp": diff(share, initial_share),
            "annual": delta(x, previous) if previous and previous > 0 else None,
            "annual_twh": diff(x, previous),
        }
    return series


def fmt(value, unit="", signed=False):
    return (
        (br(value, signed) + (" " if unit and unit != "%" else "") + unit)
        if value is not None
        else "N/D"
    )


def cards(now, key, start, end):
    period = f"{start} → {end}"

    def tile(title, field, unit, foot, color):
        value = now[field]
        return (
            title,
            fmt(value, signed=field != "x"),
            unit if value is not None else "",
            foot,
            color,
        )

    theme.tiles(
        [
            tile("Crescimento acumulado", "growth", "%", period, ui.CYAN),
            tile("Crescimento médio anual", "cagr", "% a.a.", "CAGR · " + period, ui.GREEN),
            tile("Crescimento absoluto", "absolute", "TWh", period, ui.SUN),
            tile("Geração no ano final", "x", "TWh", str(end), ui.VIOLET)
            if key == "g"
            else tile("Variação de participação", "pp", "p.p.", period, ui.VIOLET),
        ]
    )


def trajectory(series, names, years):
    fig = ui.figure(375)
    ends = []
    maximum = 100
    for c, points in series.items():
        values = [points[y]["index"] for y in years]
        if values[0] is None:
            continue
        color = ui.country(c)
        maximum = max(maximum, max(v for v in values if v is not None))
        last = points[years[-1]]
        if last["index"] is not None:
            ends.append((last["index"], c, last["growth"]))
        fig.add_scatter(
            name=names[c],
            x=years,
            y=values,
            mode="lines+markers",
            connectgaps=False,
            line={"color": color, "width": 2.6},
            cliponaxis=False,
            marker={"size": [10 if y == years[-1] else 5 for y in years], "opacity": 1},
            customdata=[
                [fmt(p["x"], "TWh"), fmt(p["index"]), fmt(p["growth"], "%", True)]
                for p in points.values()
            ],
            hovertemplate="<b>"
            + escape(names[c])
            + " · %{x}</b><br>Geração · %{customdata[0]}<br>Índice · %{customdata[1]}<br>Acumulado · %{customdata[2]}<extra></extra>",
        )
    if not fig.data:
        return None
    ceiling = float(maximum) * 1.08
    fig.add_hline(y=100, line_color=ui.GREY, line_dash="dot", line_width=1.5, layer="below")
    # Espaçar só os rótulos. Os pontos permanecem na posição original.
    previous = -0.07
    for i, (index, c, growth) in enumerate(sorted(ends)):
        y = float(index) / ceiling
        target = min(0.98 - 0.085 * (len(ends) - i - 1), max(y, previous + 0.085))
        previous = target
        color = ui.country(c)
        fig.add_shape(
            type="line",
            xref="paper",
            yref="paper",
            x0=1 if len(years) > 1 else 0.5,
            x1=1.012,
            y0=y,
            y1=target,
            line={"color": color, "width": 1},
        )
        fig.add_annotation(
            xref="paper",
            yref="paper",
            x=1.012,
            y=target,
            xanchor="left",
            yanchor="middle",
            text=f"<b>{fmt(growth, '%', True)}</b>",
            font={"color": color, "size": 12},
            showarrow=False,
        )
    ticks = years if len(years) <= 3 else [years[0], years[len(years) // 2], years[-1]]
    fig.update_xaxes(
        tickvals=ticks,
        tickformat="d",
        range=[years[0] - 0.15, years[-1] if len(years) > 1 else years[0] + 0.15],
        layer="below traces",
    )
    fig.update_yaxes(
        range=[0, ceiling], nticks=5, tickformat=",.0f", automargin=True, layer="below traces"
    )
    fig.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": -0.12, "font": {"size": 11}},
        margin={"l": 6, "r": 126, "t": 14, "b": 12},
        hovermode="closest",
    )
    return fig


def ordered(series, end, field):
    def order(code):
        value = series[code][end][field]
        return value is None, -value if value is not None else 0

    return sorted(series, key=order)


def bars(series, names, start, end, fields):
    order = ordered(series, end, fields[0])
    fig = ui.figure(63 * len(order) + 65)
    fig.set_subplots(rows=1, cols=len(fields), shared_yaxes=True, horizontal_spacing=0.09)
    for col, field in enumerate(fields, 1):
        unit = UNITS[field]
        share = field == "pp"
        key = "share" if share else "x"
        base_unit = "%" if share else "TWh"
        values = [series[c][end][field] for c in order]
        valid = [float(v) for v in values if v is not None]
        low, high = min([0, *valid]), max([0, *valid])
        if low == high:
            high = 1
        axis = "x" if col == 1 else "x2"
        label = {"growth": "Relativo (%)", "absolute": "Absoluto (TWh)", "pp": "Variação (p.p.)"}[
            field
        ]
        fig.add_annotation(
            xref=axis + " domain",
            x=0.5,
            yref="paper",
            y=1,
            yshift=15,
            text=f"<b>{label}</b>",
            showarrow=False,
            font={"size": 11},
        )
        fig.add_bar(
            row=1,
            col=col,
            x=values,
            y=list(range(len(order))),
            orientation="h",
            width=0.28,
            marker_color=[ui.country(c) for c in order],
            customdata=[
                [
                    names[c],
                    fmt(series[c][start][key], base_unit),
                    fmt(series[c][end][key], base_unit),
                    fmt(v, unit, True),
                ]
                for c, v in zip(order, values, strict=True)
            ],
            hovertemplate=f"<b>%{{customdata[0]}}</b><br>{start} · %{{customdata[1]}}<br>{end} · %{{customdata[2]}}<br>Variação · %{{customdata[3]}}<extra></extra>",
        )
        for i, (c, v) in enumerate(zip(order, values, strict=True)):
            pos = (float(v) - low) / (high - low) if v is not None else 0.5
            fig.add_annotation(
                xref=axis + " domain",
                x=pos,
                xanchor="left" if pos < 0.3 else "right" if pos > 0.7 else "center",
                yref="y",
                y=i,
                yshift=19,
                showarrow=False,
                text=f"<b>{fmt(v, unit, True)}</b>",
                font={"color": ui.country(c) if v is not None else ui.GREY, "size": 11},
            )
        fig.update_xaxes(
            row=1,
            col=col,
            range=[low, high],
            showticklabels=False,
            showgrid=False,
            zeroline=True,
            zerolinecolor="#8092AB",
            zerolinewidth=1,
            fixedrange=True,
        )
        fig.add_vline(x=0, row=1, col=col, line_width=1, line_color="#8092AB", layer="below")
    fig.update_yaxes(
        range=[len(order) - 0.4, -0.62],
        tickvals=list(range(len(order))),
        ticktext=[names[c] for c in order],
        showgrid=False,
        automargin=True,
        ticklabelstandoff=6,
        fixedrange=True,
    )
    fig.update_layout(margin={"l": 2, "r": 5, "t": 35, "b": 4}, barcornerradius=3)
    return fig


def highlights(series, names, start, end, key):
    if len(series) < 2 or start == end:
        return []
    notes = []
    for field, title in [
        ("growth", "Maior crescimento relativo"),
        ("absolute", "Maior crescimento absoluto"),
        ("pp", "Maior ganho de participação"),
    ]:
        if key == "g" and field == "pp":
            continue
        values = {names[c]: p[end][field] for c, p in series.items() if p[end][field] is not None}
        if len(values) < 2:
            continue
        leader, peak = extreme(values)
        if peak <= 0:
            continue
        context = ""
        if field == "growth":
            winners = [p for p in series.values() if p[end][field] == peak]
            if len(winners) == 1:
                p = winners[0]
                context = f" · de {fmt(p[start]['x'])} para {fmt(p[end]['x'], 'TWh')}"
        notes.append((title, f"{leader} · {fmt(peak, UNITS[field], True)}{context}"))
    return notes


def annual_panel(series, names, years):
    with st.expander("Análise das variações anuais"):
        if len(years) < 2:
            st.info("N/D · Selecione pelo menos dois anos para comparar anos consecutivos.")
            return
        mode = st.radio(
            "Medida anual", ["Variação anual (%)", "Variação anual (TWh)"], horizontal=True
        )
        field, unit = ("annual", "%") if mode.endswith("(%)") else ("annual_twh", "TWh")
        fig = ui.figure(280)
        missing = []
        for c, points in series.items():
            values = [points[y][field] for y in years[1:]]
            if None in values:
                missing.append(names[c])
            fig.add_bar(
                x=years[1:],
                y=values,
                name=names[c],
                marker_color=ui.country(c),
                text=[fmt(v, unit, True) for v in values],
                textposition="none",
                hovertemplate=escape(names[c]) + " · %{text}<extra></extra>",
            )
        if missing:
            st.caption(
                "N/D em parte ou em todo o intervalo por dados ausentes ou base percentual zero · "
                + ", ".join(missing)
            )
        if any(v is not None for trace in fig.data for v in trace.y):
            fig.add_hline(y=0, line_color=ui.GREY, line_width=1)
            ui.show(
                ui.time_axis(ui.layout(fig, True), years[1:]), mode + " em relação ao ano anterior"
            )


def volumes(series, names, start, end, key):
    rows = []
    for c, points in series.items():
        last = points[end]
        row = {
            "País": names[c],
            "Geração inicial (TWh)": points[start]["x"],
            "Geração final (TWh)": last["x"],
            "Crescimento absoluto (TWh)": last["absolute"],
            "Crescimento acumulado (%)": last["growth"],
            "Crescimento médio anual (% a.a.)": last["cagr"],
        }
        if key != "g":
            row["Variação de participação (p.p.)"] = last["pp"]
        rows.append(row)
    # Preservar tipos numéricos na ordenação. Formatar só a apresentação.
    frame = pd.DataFrame(rows)
    numbers = frame.columns[1:]
    frame[numbers] = frame[numbers].astype(float)
    return frame.style.format(br, subset=list(numbers), na_rep="N/D")


def proporcional(tables, names, countries, start, end):
    if not ui.begin("Evolução proporcional", names, countries, start, end):
        return
    choice = st.radio("Série de geração elétrica", list(OPTIONS), horizontal=True, key="series")
    key = OPTIONS[choice]
    years = list(range(start, end + 1))
    data = annual_data(tables, countries)
    series = {c: evolution(data, [c], start, end, key) for c in countries}
    now = evolution(data, countries, start, end, key)[end]
    cards(now, key, start, end)
    if start == end:
        st.caption(
            "Ano único · Diferenças entre extremos iguais são zero. CAGR e variação anual exigem dois anos."
        )
    if any(
        p[y]["x"] is None or (key != "g" and p[y]["share"] is None)
        for p in series.values()
        for y in years
    ):
        st.warning(
            "Cobertura incompleta ou geração total zero. Indicadores sem os dados necessários aparecem como N/D. As somas exigem todos os países selecionados."
        )
    if now["base"] is None or now["base"] == 0:
        st.caption(
            f"N/D · A geração inicial em {start} é nula ou ausente. Não há crescimento relativo nem CAGR para a seleção."
        )
    with ui.panel(
        "basecurve",
        "Evolução proporcional da geração",
        f"{choice} · Índice {start} = 100 · Crescimento acumulado até {end}",
    ):
        fig = trajectory(series, names, years)
        if fig is not None:
            ui.show(fig, "Índice de geração e crescimento acumulado por país")
        excluded = [names[c] for c, p in series.items() if p[start]["index"] is None]
        if excluded:
            st.info(
                f"Índice e crescimento relativo N/D · Base zero ou ausente em {start} para "
                + ", ".join(excluded)
                + "."
            )
    left, right = st.columns([0.58, 0.42]) if key != "g" else (st.container(), None)
    with left, ui.panel("growthrank", "Crescimento da geração por país"):
        mode = st.radio("Comparação", MODES, horizontal=True, label_visibility="collapsed")
        fields = [["growth", "absolute"], ["growth"], ["absolute"]][MODES.index(mode)]
        ui.show(bars(series, names, start, end, fields), mode)
        if len(fields) > 1:
            st.caption("Escalas independentes · Ordem pelo crescimento relativo.")
    if right is not None:
        with (
            right,
            ui.panel(
                "gains",
                "Variação de participação na matriz elétrica",
                f"{choice} · {start} → {end}",
            ),
        ):
            ui.show(bars(series, names, start, end, ["pp"]), "Variação na matriz elétrica nacional")
    notes = highlights(series, names, start, end, key)
    if notes:
        with ui.panel("notes", "Destaques da seleção"), st.grid(len(notes), min_column_width=200):
            for title, text in notes:
                st.markdown(f"**{title}**  \n{text}")
    annual_panel(series, names, years)
    with st.expander("Tabela comparativa de volumes"):
        st.caption(f"{choice} · {start} → {end}")
        st.dataframe(
            volumes(series, names, start, end, key),
            hide_index=True,
            width="stretch",
            placeholder="N/D",
        )
    with st.expander("Dados e método de cálculo"):
        st.markdown(f"""
**{choice} · {start} → {end}** · Volumes anuais da Gold. Os cartões usam a soma dos países selecionados. Os gráficos e a tabela comparam cada país com sua própria base.

- **Índice** = 100 × geração do ano ÷ geração inicial. Crescimento acumulado = índice final − 100. Uma base pequena pode gerar uma taxa elevada mesmo com poucos TWh adicionais.
- **CAGR** é a taxa composta de crescimento anual. Calculamos 100 × [(final ÷ inicial) elevado a 1/n − 1], com n anos transcorridos.
- **Crescimento absoluto** = geração final − inicial. Variações anuais usam somente anos consecutivos do intervalo.
- **Participação** = 100 × geração da fonte ÷ geração elétrica total. A diferença entre as participações final e inicial é expressa em pontos percentuais.
- **N/D** indica dado ausente ou razão indefinida. Base zero impede o cálculo relativo, mas permite calcular a diferença em TWh quando há dados nos dois extremos.
""")
