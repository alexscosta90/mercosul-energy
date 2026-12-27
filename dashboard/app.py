import os
import re
from datetime import UTC, datetime
from functools import partial

import streamlit as st

from src import database, filters, theme
from views.balanco import balanco
from views.matriz import matriz
from views.panorama import panorama
from views.proporcional import proporcional
from views.tecnologias import tecnologias

st.set_page_config(
    page_title="Mercosul Energy Analytics", page_icon=":material/bolt:", layout="wide"
)
st.html(theme.STYLE)
load_snapshot = st.cache_data(max_entries=2, show_spinner=False)(database.validate)
try:
    version = os.getenv("MERCOSUL_SNAPSHOT", "v1.0.0")
    if not re.fullmatch(r"v\d+\.\d+\.\d+", version):
        raise ValueError("versão")
    manifest, tables = load_snapshot(database.read_files(database.ROOT / "data" / version), version)
    updated = datetime.fromisoformat(manifest["created_utc"]).astimezone(UTC)
except (ValueError, TypeError, KeyError, AttributeError, OSError, IndexError):
    st.error("Snapshot indisponível ou inválido. Confira o manifesto, os contratos e os checksums.")
    st.stop()


def render(view):
    try:
        view(tables, *selection)
    except ValueError as exc:
        if "Geração divergente" not in str(exc):
            raise
        st.error("Geração elétrica divergente nas tabelas Gold. Confira o snapshot.")


pages = [
    st.Page(
        partial(render, view),
        title=title,
        icon=f":material/{icon}:",
        url_path=path,
        default=view is panorama,
    )
    for view, title, icon, path in [
        (panorama, "Panorama energético", "dashboard", "panorama"),
        (matriz, "Matriz elétrica e transição", "donut_large", "matriz"),
        (tecnologias, "Solar e eólica", "sunny", "solar-eolica"),
        (balanco, "Balanço elétrico", "balance", "balanco"),
        (proporcional, "Evolução proporcional", "trending_up", "proporcional"),
    ]
]

page = st.navigation(pages, position="hidden")
with st.sidebar:
    st.html(theme.BRAND)
    st.space("small")
    for item in pages:
        st.page_link(item, width="stretch")
    st.divider()
    selection = filters.shared(tables["balanco_eletrico"])
    st.divider()
    st.caption(
        f"Ember · {manifest['period'][0]}–{manifest['period'][1]}  \nSnapshot {version} · {updated:%d/%m/%Y} UTC"
    )
page.run()
st.caption(
    f"Dados anuais de eletricidade da [Ember](https://ember-energy.org/data/api/) · Adaptados sob [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) · Cobertura {manifest['period'][0]}–{manifest['period'][1]} · Snapshot {version} gerado em {updated:%d/%m/%Y} UTC · Mapa [Natural Earth](https://www.naturalearthdata.com/)"
)
