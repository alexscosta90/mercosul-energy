import streamlit as st

from src import components as ui
from src import theme
from src.metrics import (
    EXCHANGE_GUIDE,
    annual,
    balance_class,
    br,
    describe,
    diff,
    exchange_text,
    extreme,
    ratio,
)
from src.queries import select

IMPORT = "#FFAD52"
EXPORT = "#2DD4BF"


def balance_data(tables, countries):
    """Usa os volumes publicados no balanço, sem reconstruir a demanda."""
    rows = select(
        {"balanco_eletrico": tables["balanco_eletrico"]},
        countries,
        """
        SELECT entity_code, ano, geracao_total_twh AS g, demanda_twh AS d,
               importacao_liquida_twh AS net
        FROM balanco_eletrico
        WHERE entity_code IN (SELECT unnest(?))
    """,
    )
    return {(r["entity_code"], r["ano"]): r for r in rows}


def sufficiency(row):
    return ratio(row.get("g"), row.get("d"))


def comparison(data, names, countries, year):
    entries = [(c, data.get((c, year), {})) for c in countries]
    entries = [(c, row, sufficiency(row)) for c, row in entries]
    ranked = sorted(
        (item for item in entries if item[2] is not None), key=lambda item: item[2], reverse=True
    )
    if not ranked:
        return None
    fig = ui.figure(max(175, 54 * len(ranked) + 62))
    labels = [names[c] for c, _, _ in ranked]
    fig.add_bar(
        y=labels,
        x=[v for _, _, v in ranked],
        orientation="h",
        width=0.53,
        marker_color=[ui.country(c) for c, _, _ in ranked],
        customdata=[
            [
                describe(row["g"], "TWh"),
                describe(row["d"], "TWh"),
                describe(row["net"], "TWh", True),
                br(v) + "%",
                balance_class(row["net"]),
            ]
            for _, row, v in ranked
        ],
        hovertemplate=(
            "<b>%{y} · " + str(year) + "</b><br>Geração elétrica · %{customdata[0]}"
            "<br>Demanda · %{customdata[1]}<br>Intercâmbio elétrico · %{customdata[2]}<br>%{customdata[4]}"
            "<br>Autossuficiência · %{customdata[3]}<extra></extra>"
        ),
    )
    for c, _, v in ranked:
        fig.add_annotation(
            xref="paper",
            x=1,
            xanchor="left",
            xshift=6,
            y=names[c],
            text=f"<b>{br(v)}%</b>",
            showarrow=False,
            font={"color": ui.country(c), "size": 13},
        )
    fig.add_vline(x=100, line_dash="dash", line_color="#F1F5F9", line_width=1.6)
    fig.add_annotation(x=100, yref="paper", y=1, yanchor="bottom", text="100%", showarrow=False)
    fig.update_layout(margin={"t": 28, "b": 30, "l": 4, "r": 76}, barcornerradius=4)
    fig.update_yaxes(
        type="category",
        autorange="reversed",
        automargin=True,
        showgrid=False,
        dtick=1,
        ticklabelstandoff=5,
    )
    fig.update_xaxes(
        range=[0, max(100, float(ranked[0][2])) * 1.09],
        ticksuffix="%",
        nticks=5,
        showgrid=True,
        gridcolor="#293A52",
    )
    return fig


def history(data, names, countries, years):
    def index(c, y):
        return sufficiency(data.get((c, y), {}))

    values = [index(c, y) for c in countries for y in years]
    valid = [float(v) for v in values if v is not None]
    if not valid:
        return None
    fig = ui.country_lines(years, countries, names, index, "%", 100)
    lower, upper = min(100, min(valid)), max(100, max(valid))
    pad = max(3, (upper - lower) * 0.09)
    bottom, top = max(0, lower - pad), upper + pad
    for y0, y1, tone in [(bottom, 100, IMPORT), (100, top, EXPORT)]:
        fig.add_hrect(y0=y0, y1=y1, fillcolor=tone, opacity=0.075, line_width=0, layer="below")
    fig.update_yaxes(range=[bottom, top], ticksuffix="%")
    fig.update_layout(height=355)
    return fig


def sufficiency_panel(data, names, countries, years):
    start, end = years[0], years[-1]
    with ui.panel("sufficiency", "Autossuficiência elétrica"):
        mode = st.radio(
            "Visualização da autossuficiência",
            ["Comparação por país", "Evolução histórica"],
            horizontal=True,
            key="sufficiency_mode",
            label_visibility="collapsed",
        )
        ranking = mode == "Comparação por país"
        period = str(end) if ranking or start == end else f"{start}–{end}"
        st.caption(
            f"{period} · Geração elétrica anual em relação à demanda · 100% indica equilíbrio."
        )
        fig = (
            comparison(data, names, countries, end)
            if ranking
            else history(data, names, countries, years)
        )
        if fig is None:
            st.info("Índice indefinido. Confira a geração e a demanda no período selecionado.")
        else:
            if not ranking:
                st.html(
                    f'<div class="legend"><span style="color:{EXPORT}">▲ Excedente acima de 100%</span><span style="color:{IMPORT}">▼ Déficit abaixo de 100%</span></div>'
                )
            ui.show(fig, f"Autossuficiência elétrica · {mode} · {period}. Referência de 100%.")
        last = {c: sufficiency(data.get((c, end), {})) for c in countries}
        missing = [names[c] for c, v in last.items() if v is None]
        if missing and fig is not None:
            st.caption(f"Sem índice em {end} · {', '.join(missing)}.")
        valid = [v for v in last.values() if v is not None]
        if valid:
            st.markdown(
                f"**Balanço anual de {end}** · Excedente em {sum(v > 100 for v in valid)} · Déficit em {sum(v < 100 for v in valid)} · Equilíbrio em {sum(v == 100 for v in valid)}"
            )
        if start < end:
            changes = {
                names[c]: diff(last[c], sufficiency(data.get((c, start), {}))) for c in countries
            }
            comparable = {name: v for name, v in changes.items() if v is not None}
            if comparable:
                detail = "  ·  ".join(
                    f"{name} {describe(v, 'p.p.', True)}" for name, v in comparable.items()
                )
                st.markdown(f"**Variação de {start} a {end}** · {detail}")
            else:
                st.caption(
                    "Sem dois extremos válidos para calcular a variação em pontos percentuais."
                )


def exchange_history(data, names, countries, years, key, unit):
    fig = ui.country_lines(years, countries, names, lambda c, y: annual(data, [c], y)[key], unit, 0)
    for c, trace in zip(countries, fig.data, strict=True):
        trace.customdata = [balance_class(data.get((c, y), {}).get("net")) for y in years]
        trace.text = [describe(v, unit, True) for v in trace.y]
        trace.hovertemplate = trace.name + " · %{text} · %{customdata}<extra></extra>"
    return fig


def balanco(tables, names, countries, start, end):
    if not ui.begin("Balanço elétrico", names, countries, start, end):
        return
    data = balance_data(tables, countries)
    now = annual(data, countries, end)
    theme.tiles(
        [
            ui.kpi("Geração", now["g"], "TWh", str(end)),
            ui.kpi("Demanda", now["d"], "TWh", str(end), ui.SUN),
            theme.exchange_card(now["net"]),
            ui.kpi(
                "Intercâmbio relativo",
                abs(now["balance_pct"]) if now["balance_pct"] is not None else None,
                "%",
                "Da demanda",
                ui.GREEN,
            ),
        ]
    )
    unit = st.radio(
        "Unidade do intercâmbio", ["TWh", "% da demanda"], horizontal=True, key="balance_unit"
    )
    key = "net" if unit == "TWh" else "balance_pct"
    years = list(range(start, end + 1))

    def read(c, y):
        return annual(data, [c], y)[key]

    ordered = sorted(
        countries, key=lambda c: (read(c, end) is not None, read(c, end) or 0), reverse=True
    )
    labels = [names[c] for c in ordered]
    values = [read(c, end) for c in ordered]
    status = {c: balance_class(data.get((c, end), {}).get("net")) for c in ordered}
    left, right = st.columns(2)
    with left, ui.panel("balancebars", f"Intercâmbio elétrico em {end} · {unit}", EXCHANGE_GUIDE):
        shades = [ui.GREY if not v else IMPORT if v > 0 else EXPORT for v in values]
        fig = ui.bars(
            labels, [("Intercâmbio elétrico", values, shades)], unit, center=True, height=272
        )
        # O sinal e a unidade também aparecem nos eixos e na legenda.
        fig.data[0].text = [describe(v, "", True) for v in values]
        fig.data[0].customdata = [status[c] for c in ordered]
        fig.data[0].hovertemplate = "%{y} · %{text} " + unit + "<br>%{customdata}<extra></extra>"
        ui.show(fig, "Importadores à direita e exportadores à esquerda")
    with (
        right,
        ui.panel(
            "balancehistory",
            f"Intercâmbio ao longo do tempo · {unit}",
            "Intercâmbio elétrico anual por país",
        ),
    ):
        ui.show(
            exchange_history(data, names, countries, years, key, unit),
            "Evolução do intercâmbio elétrico com referência em zero",
        )
    sufficiency_panel(data, names, countries, years)
    st.markdown(f"**Posição dos países em {end}**")
    st.dataframe(
        [
            {
                "País": names[c],
                "Classificação": status[c],
                "Intercâmbio elétrico": describe(read(c, end), unit, True),
            }
            for c in ordered
        ],
        hide_index=True,
        alt="Classificação nacional pelo sinal da importação líquida",
    )
    groups = list(status.values())
    high, v = extreme(dict(zip(labels, values, strict=True)))
    low, w = extreme(dict(zip(labels, values, strict=True)), False)
    notes = [
        (
            "Posição da seleção",
            f"{exchange_text(now[key], unit)} em {end}.",
        ),
        (
            "Perfil dos países",
            f"Importadores · {groups.count('Importador líquido')}. Exportadores · {groups.count('Exportador líquido')}. Em equilíbrio · {groups.count('Intercâmbio equilibrado')}.",
        ),
    ]
    if v is not None and w != v:
        notes.append(
            ("Extremos", f"{low} · {exchange_text(w, unit)}. {high} · {exchange_text(v, unit)}.")
        )
    rows = []
    for c in ordered:
        row = annual(data, [c], end)
        rows.append(
            {
                "País": names[c],
                "Geração": describe(row["g"], "TWh"),
                "Demanda": describe(row["d"], "TWh"),
                "Intercâmbio elétrico": describe(row["net"], "TWh", True),
                "% demanda": describe(row["balance_pct"], "%", True),
                "Autossuficiência": describe(sufficiency(row), "%"),
            }
        )
    ui.finish(
        notes,
        rows,
        f"Intercâmbio elétrico = importações − exportações. {EXCHANGE_GUIDE} Os cartões mostram a magnitude após a soma com sinais. A razão usa o intercâmbio agregado dividido pela demanda agregada. Pode haver diferenças de arredondamento entre o intercâmbio publicado e a demanda menos a geração. Não há identificação de fluxos bilaterais. "
        "Autossuficiência elétrica = geração elétrica total ÷ demanda total de eletricidade × 100, ambas publicadas na Gold balanco_eletrico. "
        "Acima de 100%, a geração anual supera a demanda. Abaixo de 100%, ela é inferior à demanda. "
        "O balanço elétrico anual não garante autossuficiência elétrica em todos os horários. "
        "Demanda zero ou ausência de geração ou demanda tornam o índice indefinido.",
    )
