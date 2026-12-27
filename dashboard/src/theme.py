from base64 import b64encode
from html import escape

import streamlit as st

from src.metrics import br, delta, ratio

STYLE = """<style>
.brand{display:flex;align-items:center;gap:12px;font-size:20px;font-weight:750;line-height:1.1}
.brand small,.eyebrow{display:block;font-weight:650;font-size:10px;letter-spacing:2px;color:#00D4FF;margin-top:5px}
.brand img{width:38px;height:38px}
.st-key-map,.st-key-lines,.st-key-ranking,.st-key-notes{background:#152033;border-radius:14px}
.summary{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:14px}
.stat{padding:17px 18px;background:#152033;border:1px solid #2A3A52;border-radius:14px;min-width:0}
.stat .label{color:#C2D0E4;font-size:14px;display:flex;align-items:center;gap:8px}
.stat img{width:19px;height:19px;stroke:var(--tone);fill:none;stroke-width:1.8;flex-shrink:0}
.stat strong{display:block;font-size:clamp(23px,2.2vw,35px);font-weight:650;letter-spacing:-1px;line-height:1.65;font-variant-numeric:tabular-nums}
.stat small{font-size:14px;color:#ADBED6;letter-spacing:0;font-weight:500}
.stat .foot{font-size:12px;color:#B8C6DA}
.stat .foot b{color:var(--tone);font-weight:600}
.pan-title{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.pan-title h1{padding:0!important;margin:0!important;font-size:clamp(26px,2.2vw,34px);letter-spacing:-.8px;line-height:1.3}
.context{font-size:14px;color:#B8C6DA;margin-top:4px}
.year{font-size:13px;color:#84E5F8;padding:7px 13px;border:1px solid #23546B;border-radius:20px;background:#10283B}
.chart-title{font-weight:650;font-size:17px;line-height:1.3}
.legend{display:flex;gap:18px;font-size:12px;color:#C2D0E4;align-items:center}
.legend i{display:inline-block;width:18px;border-top:solid 3px #00D4FF;margin:0 6px 3px 0}
.legend .demand{border-top:dotted 3px #FFD166}
.scale{height:7px;flex:1;border-radius:4px}
.mobile-brand{display:none}
@media(max-width:992px){.mobile-brand{display:block;color:#00D4FF;font-size:11px;letter-spacing:2px;font-weight:700}}
@media(max-width:1150px){.summary{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){.stat{padding:12px 9px}.stat .label{font-size:12px;gap:4px}.stat strong{font-size:22px}.stat small{font-size:11px}.stat img{width:16px}.summary{gap:8px}.year{display:none}.stat .foot{font-size:11px}}
@media(max-width:600px){.year{display:inline-block;font-size:12px;padding:3px 9px}.pan-title{gap:6px}}
@media(max-width:335px){.summary{grid-template-columns:1fr}}
.st-key-period_filter p{color:#E7F8FF!important;font-weight:600}
.st-key-period_filter{--st-primary-color:#4DDBFF}
.st-key-source_filter{--st-primary-color:#12648C}
.analysis-title{font-weight:650;font-size:17px;line-height:1.3}
.summary .stat{overflow-wrap:anywhere}
.summary .stat .compact{font-size:clamp(19px,1.7vw,25px);line-height:1.35;margin:7px 0}
@media(max-width:600px){.summary .stat .compact{font-size:17px}.stat .foot{line-height:1.35}}
</style>"""


def icon(body, size=24):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}">{body}</svg>'
    return '<img alt="" src="data:image/svg+xml;base64,' + b64encode(svg.encode()).decode() + '">'


MARK = icon(
    """<rect width="40" height="40" rx="11" fill="#00D4FF"/><path d="M23 4L8 23H18L16 36L32 16H22Z" fill="#0B1120"/>""",
    40,
)
BRAND = f"""<div class="brand">{MARK}<div>Mercosul<small>ENERGY ANALYTICS</small></div></div>"""
ICONS = [
    "M14 2 4 14h7l-1 8 10-12h-7Z",
    "M1 13h5l4-10 4 18 4-8h5",
    "M4 19C0 6 14 7 21 3c0 10-2 19-15 16M3 22l12-12",
    "M2 8h19l-5-5M22 16H3l5 5",
]


def cards(now, previous):
    items = []
    for key, title, tone in [
        ("g", "Geração elétrica", "#00D4FF"),
        ("d", "Demanda", "#FFD166"),
        ("pct", "Renováveis", "#36D399"),
        ("net", "Intercâmbio elétrico", "#B6A5FF"),
    ]:
        v = now[key]
        unit = "%" if key == "pct" else "TWh"
        if key == "net":
            if v > 0:
                foot = "Importação líquida"
            elif v < 0:
                foot = "Exportação líquida"
            else:
                foot = "Equilíbrio no intercâmbio"
            share = ratio(abs(v), now.get("d"))
            compare = (
                f" · {br(share)}% da demanda" if share is not None else " · Percentual indefinido"
            )
        else:
            change = delta(v, previous.get(key), key == "pct")
            foot = (
                ("Indefinido" if v is None else "Sem comparação")
                if change is None
                else br(change, True) + (" p.p." if key == "pct" else "%")
            )
            compare = f" · vs. {now['yr'] - 1}" if previous else ""
        items.append(
            (title, br(v, key == "net"), unit if v is not None else "", foot, tone, compare)
        )
    tiles(items)


def tiles(items):
    html = ""
    for i, (title, value, unit, foot, tone, *suffix) in enumerate(items):
        compare = suffix[0] if suffix else ""
        compact = "compact" if len(value) > 8 else ""
        symbol = icon(
            f'<path d="{ICONS[i]}" fill="none" stroke="{tone}" stroke-width="1.9" stroke-linejoin="round" stroke-linecap="round"/>'
        )
        html += f"""<div class="stat" style="--tone:{tone}"><div class="label">{symbol}{escape(title)}</div>
        <strong class="{compact}">{escape(value)} <small>{escape(unit)}</small></strong>
        <div class="foot"><b>{escape(foot)}</b>{escape(compare)}</div></div>"""
    st.html(f'<div class="summary">{html}</div>')


def heading(context, year, title="Panorama energético"):
    st.html(
        f'<div class="mobile-brand">MERCOSUL ENERGY ANALYTICS</div><div class="pan-title"><div><h1>{escape(title)}</h1><div class="context">{escape(context)}</div></div><span class="year">Indicadores de {year}</span></div>'
    )
