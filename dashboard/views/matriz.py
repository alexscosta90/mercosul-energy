from hashlib import sha256
from html import escape

import streamlit as st

from src import components as ui
from src import theme
from src.metrics import br, describe, extreme, ratio, total
from src.queries import matrix_data
from views.transicao import transition_panel

SOURCES = {
    "Hydro": ("Hidráulica", "#38BDF8"),
    "Solar": ("Solar", ui.SUN),
    "Wind": ("Eólica", ui.WIND),
    "Nuclear": ("Nuclear", "#E99AEF"),
    "Bioenergy": ("Bioenergia", "#54D68A"),
    "Gas": ("Gás", "#FB923C"),
    "Coal": ("Carvão", "#94A3B8"),
    "Other fossil": ("Outras fósseis", "#E87979"),
    "Other renewables": ("Outras renováveis", "#2DD4BF"),
}


def style(source):
    return SOURCES.get(
        source, (source, ["#E5A6F7", "#64DFDF", "#FDBA74"][sha256(source.encode()).digest()[0] % 3])
    )


def composition(data, countries, year, sources):
    generation, values, _ = data
    denominator = total(generation.get((c, year)) for c in countries)
    by_source = {}
    for s in sources:
        # Agregar apenas combinações publicadas. Um registro nulo invalida a soma.
        obs = [values[c, year, s] for c in countries if (c, year, s) in values]
        by_source[s] = total(obs)
    return denominator, by_source


def profile(pair, renewable):
    generation, values = pair
    active = {style(s)[0]: v for s, v in values.items() if v is not None and v > 0}
    leader, peak = extreme(active)
    return (
        leader,
        ratio(peak, generation),
        renewable if generation else None,
        len(active) if any(v is not None for v in values.values()) else None,
    )


def matrix_chart(national, chosen, unit):
    fig = ui.figure(66 * len(national) + 50)
    labels = list(national)
    scale = (
        100 if unit == "%" else max(sum(v[s] or 0 for s in chosen) for _, v in national.values())
    )
    for source in chosen:
        name, color = style(source)
        volumes = [v[source] for _, v in national.values()]
        shares = [ratio(v[source], g) for g, v in national.values()]
        fig.add_bar(
            name=name,
            marker_color=color,
            orientation="h",
            y=labels,
            hovertext=labels,
            x=shares if unit == "%" else volumes,
            customdata=[
                [describe(v, "TWh"), describe(r, "%")] for v, r in zip(volumes, shares, strict=True)
            ],
            hovertemplate="<b>%{hovertext} · "
            + escape(name)
            + "</b><br>Geração elétrica · %{customdata[0]}<br>Participação · %{customdata[1]}<extra></extra>",
            text=[
                br(r) + "%" if r and x and x * 20 >= scale else ""
                for r, x in zip(shares, shares if unit == "%" else volumes, strict=True)
            ],
            textposition="inside",
            insidetextanchor="middle",
            textangle=0,
            textfont={"color": "#081526", "size": 12, "weight": 600},
        )
    fig.update_layout(
        barmode="stack",
        bargap=0.39,
        uniformtext={"mode": "hide", "minsize": 12},
        margin={"l": 2, "r": 16, "t": 3, "b": 4},
    )
    fig.update_yaxes(
        type="category",
        autorange="reversed",
        showgrid=False,
        automargin=True,
        tickvals=labels,
        ticklabelstandoff=7,
        ticktext=[
            f"<b>{escape(country)}</b><br>{describe(g, 'TWh')}"
            for country, (g, _) in national.items()
        ],
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#293A52",
        automargin=True,
        nticks=5,
        tickvals=[0, 25, 50, 75, 100] if unit == "%" else None,
        rangemode="tozero",
        ticksuffix=unit if unit == "%" else "",
        range=[0, 100] if unit == "%" else None,
    )
    return fig


def profiles(national, renewables, year):
    cards = []
    for country, pair in national.items():
        leader, share, green, count = profile(pair, renewables[country])
        cards.append(f"""<div class="stat">
            <b>{escape(country)}</b>
            <div class="mix-row">Fonte dominante</div>
            <div class="mix-row mix-lead">{escape(leader)}<b>{describe(share, "%")}</b></div>
            <div class="mix-row">Renováveis<b style="color:{ui.GREEN}">{describe(green, "%")}</b></div>
            <div class="mix-row">Fontes ativas<b>{count if count is not None else "—"}</b></div>
        </div>""")
    st.html(
        f'<div class="analysis-title">Perfil da matriz elétrica · {year}</div><div class="context">Todas as fontes de cada país</div><div class="mix-cards">{"".join(cards)}</div>'
    )


def matriz(tables, names, countries, start, end):
    if not countries:
        ui.begin("Matriz elétrica e transição energética", names, countries, start, end)
        return
    data = matrix_data(tables, countries)
    years = sorted({y for _, y, _ in data[1] if start <= y <= end}, reverse=True)
    if not years:
        st.info("Sem dados de geração elétrica por fonte no período.")
        return
    st.html("""<style>
    .st-key-mix_metrics .summary{grid-template-columns:repeat(3,minmax(0,1fr))}
    .mix-cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(210px,100%),1fr));gap:12px;margin-top:12px}
    .mix-row{display:flex;justify-content:space-between;gap:5px;flex-wrap:wrap;color:#B8C6DA;font-size:13px;margin-top:9px}
    .mix-row b{color:#F1F6FF}
    .mix-lead{font-weight:600;font-size:15px;color:#F1F6FF;margin:2px 0 12px;border-bottom:1px solid #293A52;padding-bottom:10px}
    .mix-legend{display:flex;flex-wrap:wrap;gap:7px 16px;font-size:13px;color:#D1DCEC}
    .mix-legend i{display:inline-block;width:10px;height:10px;border-radius:3px;margin-right:5px}
    @media(max-width:600px){.st-key-mix_metrics .summary{grid-template-columns:1fr}
    .st-key-mix_metrics .stat{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;padding:7px 12px}
    .st-key-mix_metrics .foot{width:100%}}
    </style>""")
    heading = st.container()
    available = sorted({s for _, y, s in data[1] if start <= y <= end}, key=lambda s: style(s)[0])
    with st.container(horizontal=True, vertical_alignment="bottom"):
        year = st.selectbox("Ano de referência", years, width=165)
        with (
            st.popover("Fontes de geração elétrica", icon=":material/tune:"),
            st.container(key="source_filter"),
        ):
            picks = st.multiselect(
                "Fontes visíveis",
                available,
                default=available,
                format_func=lambda s: style(s)[0],
                key="sources",
            )
    with heading:
        theme.heading(
            " · ".join(names[c] for c in countries) + f"   |   {start}–{end}",
            year,
            "Matriz elétrica e transição energética",
        )
    if not picks:
        st.info("Escolha uma ou mais fontes de geração elétrica.")
        transition_panel(data, names, countries, start, end)
        return
    g, current = composition(data, countries, year, available)
    chosen = sorted(picks, key=lambda s: current[s] if current[s] is not None else -1, reverse=True)
    national = {names[c]: composition(data, [c], year, available) for c in countries}
    renewables = {names[c]: data[2].get((c, year), (None, None))[1] for c in countries}
    volume = total(current[s] for s in chosen if any((c, year, s) in data[1] for c in countries))
    with st.container(key="mix_metrics"):
        theme.tiles(
            [
                ui.kpi(
                    "Geração selecionada",
                    volume,
                    "TWh",
                    f"{len(chosen)} de {len(available)} fontes",
                ),
                ui.kpi(
                    "Participação",
                    ratio(volume, g),
                    "%",
                    f"Do total de {describe(g, 'TWh')}",
                    ui.SUN,
                ),
                ui.kpi(
                    "Renováveis",
                    (renewables[names[countries[0]]] if g else None)
                    if len(countries) == 1
                    else ratio(
                        total(data[2].get((c, year), (None, None))[0] for c in countries), g
                    ),
                    "%",
                    "Matriz elétrica completa",
                    ui.GREEN,
                ),
            ]
        )
    with ui.panel("mixcountries", f"Composição da matriz elétrica por país · {year}"):
        unit = st.radio(
            "Unidade",
            ["%", "TWh"],
            format_func=lambda u: "Participação (%)" if u == "%" else "Geração (TWh)",
            horizontal=True,
            key="mix_unit",
            label_visibility="collapsed",
        )
        legend = "".join(
            f'<span><i style="background:{style(s)[1]}"></i>{escape(style(s)[0])}</span>'
            for s in chosen
        )
        st.html(f'<div class="mix-legend">{legend}</div>')
        ui.show(
            matrix_chart(national, chosen, unit),
            "Geração elétrica por fonte e total nacional por país",
        )
        st.caption(
            "Totais e percentuais consideram toda a geração elétrica nacional, inclusive as fontes fora do filtro."
        )
    transition_panel(data, names, countries, start, end)
    profiles(national, renewables, year)
    with st.expander("Dados e método de cálculo"):
        st.caption(
            f"Dados de {year} · Gold matriz_eletrica e evolucao_renovaveis. O filtro de fontes afeta as barras, a geração selecionada e sua participação. Cada parcela usa o total nacional publicado. No conjunto dos países, dividimos as somas de geração pelo total agregado. A participação renovável na matriz elétrica de cada país vem diretamente da Gold. Diferenças de arredondamento são preservadas. A fonte dominante tem a maior geração e as fontes ativas têm geração positiva. O traço indica ausência ou valor indefinido."
        )
        st.caption(
            "A transição energética é analisada pela mudança da participação renovável na matriz elétrica durante o período global. A variação em pontos percentuais é a participação renovável final menos a inicial. O ano de referência vale para a composição da matriz elétrica e os perfis nacionais."
        )
        st.dataframe(
            [
                {
                    "País": country,
                    "Fonte": style(s)[0],
                    "TWh": br(v[s]),
                    "% do total": br(ratio(v[s], den)),
                    "Total nacional (TWh)": br(den),
                }
                for country, (den, v) in national.items()
                for s in chosen
            ],
            hide_index=True,
            width="stretch",
        )
