from html import escape

import streamlit as st

from src import charts, theme
from src import components as ui
from src.metrics import EXCHANGE_GUIDE, balance_class, br, describe, ratio
from src.queries import query, select
from views.matriz import style

CSS = """<style>
.geo-rank{display:flex;justify-content:space-between;align-items:center;gap:12px;font-size:15px;margin:22px 0 9px}
.geo-rank small{font-size:12px;color:#9CAFC8;margin-right:10px}
.geo-track{height:7px;border-radius:6px;background:#26374F;position:relative}
.geo-track div{height:100%;border-radius:6px;position:absolute}
.geo-copy{font-size:13px;color:#B8C6DA;margin:16px 0 0}
.supply-header{display:flex;align-items:baseline;justify-content:space-between;gap:6px;flex-wrap:wrap;margin-bottom:14px}
.supply-header b{color:#00D4FF;font-size:21px}
.supply-bar{display:flex;overflow:hidden;border-radius:7px;height:30px;background:#293A52}
.supply-bar div{display:flex;align-items:center;justify-content:center;color:#071021;font-weight:700;white-space:nowrap;font-size:13px;overflow:hidden}
.supply-items,.country-grid{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(min(200px,100%),1fr));margin-top:14px}
.supply-items span,.country-grid p{color:#C1CFE3;font-size:13px;line-height:1.5;margin:6px 0 0}
.supply-items strong{display:block;margin-top:3px;font-size:16px}
.supply-items i{display:inline-block;width:9px;height:9px;border-radius:2px;margin-right:6px}
.country-grid strong{display:block;font-size:17px;margin-top:12px}
.country-grid .stat{padding:15px}
@media(max-width:600px){.supply-items{grid-template-columns:1fr 1fr}.supply-items strong{font-size:14px}}
</style>"""


def enrich(tables, countries, year, rows):
    tech = select(
        tables,
        countries,
        """
        SELECT s.entity_code, s.ano, s.solar_pct, w.eolica_pct
        FROM evolucao_solar s JOIN evolucao_eolica w USING(entity_code,ano)
        WHERE s.entity_code IN (SELECT unnest(?))""",
    )
    shares = {r["entity_code"]: r for r in tech if r["ano"] == year}
    for row in rows:
        values = shares.get(row["code"], {})
        row.update(
            solar=values.get("solar_pct") if row["g"] else None,
            wind=values.get("eolica_pct") if row["g"] else None,
            coverage=ratio(row["g"], row["d"]),
        )


def select_country():
    points = st.session_state.geo.selection.points
    if points:
        code = points[-1].get("customdata")
        if code in st.session_state.get("countries", []):
            st.session_state.countries = [code]


def geographic(rows, names, end):
    with ui.panel("map", f"Panorama por país · {end}"):
        metric = st.selectbox(
            "Indicador do mapa",
            list(charts.MEASURES),
            format_func=charts.MEASURES.get,
            label_visibility="collapsed",
            key="map_metric",
        )
        left, right = st.columns([1.3, 1], gap="medium", vertical_alignment="center")
        fig, top = charts.choropleth(rows, names, metric)
        signed = metric == "net"
        with left:
            st.plotly_chart(
                fig,
                theme=None,
                key="geo",
                on_select=select_country,
                selection_mode="points",
                alt="Mapa de " + charts.MEASURES[metric],
                config={"displayModeBar": False, "scrollZoom": False},
            )
        with right:
            html = '<div class="analysis-title">' + charts.MEASURES[metric] + "</div>"
            ranked = sorted(
                rows, key=lambda r: (r[metric] is not None, r[metric] or 0), reverse=True
            )
            for i, r in enumerate(ranked, 1):
                code = r["code"]
                v = r[metric]
                width = abs(float(v or 0)) / top * (50 if signed else 100)
                offset = (50 - width if (v or 0) < 0 else 50) if signed else 0
                color = ui.country(code)
                html += f"""<div class="geo-rank"><span><small>{i:02d}</small>{escape(names[code])}</span>
                <b style="color:{color}">{charts.metric_text(metric, v)}</b></div>
                <div class="geo-track"><div style="background:{color};width:{width}%;left:{offset}%"></div></div>"""
            if signed:
                html += f'<div class="geo-copy">{EXCHANGE_GUIDE}</div>'
            st.html(html)
            st.caption(
                "Clique na sigla no mapa para filtrar um país. Cinza indica países fora da seleção ou sem dados."
            )
    return metric


def balance(row):
    g, d, net = row["g"], row["d"], row["net"]
    return ratio(g, d), d - g - net


def supply(now, rows, names):
    g, d, net = now["g"], now["d"], now["net"]
    coverage, gap = balance(now)
    export = net < 0
    first, second = (d, max(g - d, 0)) if export else (g, net)
    labels = (
        ("Demanda interna", "Excedente de geração")
        if export
        else ("Geração própria", "Importação líquida")
    )
    scale = max(first + second, g, d) or 1
    segments = items = ""
    for value, color, label in zip(
        (first, second), (charts.CYAN, ui.GREEN if export else ui.SUN), labels, strict=True
    ):
        size = float(value / scale) * 100
        text = describe(value, "TWh") if size >= 38 else ""
        segments += f'<div title="{label} · {describe(value, "TWh")}" style="width:{size}%;background:{color}">{text}</div>'
        items += f'<div><span><i style="background:{color}"></i>{label}</span><strong>{describe(value, "TWh")}</strong></div>'
    if export:
        items += f"<div><span>Geração própria</span><strong>{describe(g, 'TWh')}</strong></div>"
    else:
        items += f"<div><span>Demanda total</span><strong>{describe(d, 'TWh')}</strong></div>"
    items += f"<div><span>Intercâmbio elétrico</span><strong>{describe(abs(net), 'TWh')}</strong><span>{balance_class(net)}</span></div>"
    with st.container(border=True, key="lines"):
        st.html(f"""<div class="supply-header"><div class="analysis-title">Atendimento à demanda elétrica · {now["yr"]}</div>
        <span><b>{describe(coverage, "%")}</b> de cobertura</span></div>
        <div class="supply-bar">{segments}</div><div class="supply-items">{items}</div>""")
        differences = [
            f"{names[r['code']]} {br(balance(r)[1], True)} TWh" for r in rows if balance(r)[1]
        ]
        if differences or gap:
            st.warning(
                f"Diferença entre demanda e geração mais intercâmbio elétrico · {br(gap, True)} TWh no conjunto. "
                + " · ".join(differences)
            )
        else:
            st.caption(
                "Demanda = geração própria + importações − exportações. Sem diferença nos países selecionados."
            )


def highlights(tables, rows, names, now, metric):
    sources = select(
        tables,
        [r["code"] for r in rows],
        """
        SELECT entity_code, ano, fonte, generation_twh FROM matriz_eletrica
        WHERE entity_code IN (SELECT unnest(?)) AND generation_twh>0
        QUALIFY rank() OVER(PARTITION BY entity_code,ano ORDER BY generation_twh DESC)=1""",
    )
    cards = ""
    for row in rows:
        code = row["code"]
        leaders = [r for r in sources if r["entity_code"] == code and r["ano"] == now["yr"]]
        title = " / ".join(style(r["fonte"])[0] for r in leaders) or "Sem fonte dominante"
        if leaders and row["g"]:
            title += " · " + charts.metric_text(
                "pct", ratio(leaders[0]["generation_twh"], row["g"])
            )
        facts = []
        if len(rows) > 1 and row["g"] == max(r["g"] for r in rows) and now["g"] and metric != "g":
            facts.append(
                f"Lidera a geração elétrica com {br(ratio(row['g'], now['g']))}% do total selecionado."
            )
        if metric != "coverage" and row["coverage"] is not None and row["coverage"] > 100:
            facts.append(f"Geração elétrica {br(row['coverage'] - 100)}% acima da demanda.")
        if metric != "pct" and row["pct"] is not None and len(rows) > 1:
            facts.append(f"Fontes renováveis respondem por {br(row['pct'])}% da geração elétrica.")
        if metric != "net":
            facts.append(balance_class(row["net"]) + ".")
        cards += f"""<div class="stat"><b style="color:{ui.country(code)}">{escape(names[code])}</b>
        <strong>{escape(title)}</strong><p>{" ".join(facts[:2])}</p></div>"""
    st.html(
        f'<div class="analysis-title">Destaques por país · fonte dominante e perfil elétrico</div><div class="country-grid">{cards}</div>'
    )


def panorama(tables, names, countries, start, end):
    if not ui.begin("Panorama energético", names, countries, start, end):
        return
    try:
        annual, rows = query(tables, countries, start, end)
    except ValueError:
        st.error("Totais de geração elétrica incompatíveis entre as tabelas Gold.")
        return
    by_year = {r["yr"]: r for r in annual}
    if end not in by_year:
        st.warning(f"Cobertura incompleta em {end}. Escolha outro período ou conjunto de países.")
        return
    now = by_year[end]
    theme.cards(now, by_year.get(end - 1, {}))
    enrich(tables, countries, end, rows)
    st.html(CSS)
    metric = geographic(rows, names, end)
    supply(now, rows, names)
    highlights(tables, rows, names, now, metric)
    with st.expander("Dados e método de cálculo"):
        st.caption(EXCHANGE_GUIDE)
        st.dataframe(
            [
                {
                    "País": names[r["code"]],
                    **{label: br(r[k], k == "net") for k, label in charts.MEASURES.items()},
                    "Diferença (TWh)": br(balance(r)[1], True),
                }
                for r in rows
            ],
            hide_index=True,
            width="stretch",
        )
        st.caption(
            "O último ano do período define o panorama. Variações comparam o ano anterior em % para volumes e em pontos percentuais para participações. A participação solar e eólica na matriz elétrica usa a geração elétrica total de cada país como denominador. Para grupos de países, a participação renovável na matriz elétrica é a razão entre a soma da geração elétrica renovável e a soma da geração elétrica total. A fonte dominante é a de maior geração individual."
        )
        st.caption(
            "Cobertura anual ou autossuficiência elétrica = geração elétrica ÷ demanda de eletricidade × 100. Um excedente anual não garante autonomia em todos os horários. Intercâmbio elétrico = importações − exportações. O cartão mostra a magnitude após a soma com sinais. O excedente é a geração acima da demanda interna. Diferença = demanda − geração − intercâmbio elétrico registrado. O traço indica dado ausente ou denominador zero."
        )
