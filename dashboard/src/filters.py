import streamlit as st

NAMES = {"ARG": "Argentina", "BRA": "Brasil", "PRY": "Paraguai", "URY": "Uruguai"}


def shared(table):
    names = {
        r["entity_code"]: NAMES.get(r["entity_code"], r["entity"])
        for r in table.select(["entity_code", "entity"]).to_pylist()
    }
    countries = sorted(names, key=names.get)
    years = sorted(set(table["ano"].to_pylist()))
    latest = years[-1]
    default_period = (next(year for year in years if year >= latest - 10), latest)

    def reset():
        st.session_state.countries = countries
        st.session_state.period = default_period

    st.html('<div class="eyebrow">FILTROS</div>')
    selected = st.multiselect(
        "Países",
        countries,
        default=countries,
        format_func=names.get,
        key="countries",
        placeholder="Escolha um país",
    )
    if len(years) > 1:
        with st.container(key="period_filter"):
            start, end = st.select_slider(
                "Período", options=years, value=default_period, key="period"
            )
    else:
        start = end = years[0]
        st.caption(f"Ano disponível · {end}")
    st.button("Restaurar filtros", icon=":material/restart_alt:", on_click=reset, width="stretch")
    return names, selected, start, end
