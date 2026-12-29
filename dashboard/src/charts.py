import json

from plotly import graph_objects as go

from src.database import ROOT
from src.metrics import balance_class, br

COLORS = {"BRA": "#4ADE80", "ARG": "#7DD3FC", "PRY": "#FB8197", "URY": "#C4B5FD"}
MEASURES = {
    "pct": "Renováveis (%)",
    "g": "Geração (TWh)",
    "d": "Demanda (TWh)",
    "solar": "Solar (%)",
    "wind": "Eólica (%)",
    "coverage": "Autossuficiência elétrica (%)",
    "net": "Intercâmbio elétrico (TWh)",
}
LAND = json.loads((ROOT / "assets/south-america.geojson").read_bytes())["features"]
LABELS = {"BRA": (-51, -10), "ARG": (-65, -36), "PRY": (-42, -23), "URY": (-42, -34)}
PANEL = "#152033"
CYAN = "#00D4FF"


def figure(h):
    fig = go.Figure()
    fig.update_layout(
        height=h,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font={"color": "#B8C6DA", "size": 12},
        hoverlabel={"bgcolor": "#0B1120", "font_color": "white"},
        separators=",.",
        showlegend=False,
        margin={"l": 0, "r": 0, "b": 0, "t": 0},
        dragmode=False,
    )
    fig.update_xaxes(fixedrange=True, zeroline=False, showgrid=False)
    fig.update_yaxes(fixedrange=True, zeroline=False, gridcolor="#293A52")
    return fig


def metric_text(key, v):
    if v is None:
        return "—"
    return br(v, key == "net") + (" TWh" if key in ("g", "d", "net") else "%")


def choropleth(rows, names, key):
    # Polígonos locais na projeção equiretangular. Sem CDN de mapas ou tokens.
    fig = figure(370)
    values = {r["code"]: r[key] for r in rows}
    top = max((abs(float(v)) for v in values.values() if v is not None), default=0) or 1
    if key in ("pct", "solar", "wind"):
        top = 100
    if key == "coverage":
        top = max(top, 100)

    def tooltip(code):
        value = values.get(code)
        label = names.get(code, code) + " · " + metric_text(key, value)
        return label + "<br>" + balance_class(value) if key == "net" else label

    for feat in sorted(LAND, key=lambda f: f["id"] in values):
        code = feat["id"]
        geom = feat["geometry"]
        paths = geom["coordinates"]
        if geom["type"] == "Polygon":
            paths = [paths]
        v = values.get(code)
        color = COLORS.get(code, "#22334B") if v is not None else "#22334B"
        label = tooltip(code)
        for polygon in paths:
            x, y = zip(*polygon[0])
            fig.add_scatter(
                x=x,
                y=y,
                mode="lines",
                line={"color": "#0B192D", "width": 1.2},
                fill="toself",
                fillcolor=color,
                hoveron="fills",
                name=label,
                hoverinfo="name" if code in values else "skip",
                hoverlabel_namelength=-1,
            )
    for code, v in values.items():
        if code not in LABELS:
            continue
        x, y = LABELS[code]
        if code in ("PRY", "URY"):
            fig.add_scatter(
                x=[-58 if code == "PRY" else -56, x - 3],
                y=[y, y],
                mode="lines",
                line={"color": "#D1DFED", "width": 1},
                hoverinfo="skip",
            )
        fig.add_annotation(
            x=x,
            y=y,
            text=f"<b>{code}</b>",
            captureevents=False,
            bgcolor="rgba(9,21,39,0.92)",
            font={"color": "#F1F5F9", "size": 11},
            borderpad=4,
            showarrow=False,
        )
    codes = [c for c in values if c in LABELS]
    fig.add_scatter(
        x=[LABELS[c][0] for c in codes],
        y=[LABELS[c][1] for c in codes],
        mode="markers",
        marker={"size": 36, "opacity": 0.01},
        customdata=codes,
        text=[tooltip(c) for c in codes],
        hovertemplate="%{text}<extra></extra>",
        selected={"marker": {"opacity": 0.01}},
        unselected={"marker": {"opacity": 0.01}},
    )
    fig.update_layout(clickmode="event+select", hoverdistance=12)
    fig.update_xaxes(visible=False, range=[-83, -27], constrain="domain")
    fig.update_yaxes(
        visible=False, range=[-57, 8], scaleanchor="x", scaleratio=1, constrain="domain"
    )
    return fig, top
