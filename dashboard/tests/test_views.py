from decimal import Decimal as D

import pytest
from streamlit.testing.v1 import AppTest

from src.database import ROOT, read_files, validate
from src.queries import matrix_data
from views.matriz import composition, matrix_chart, profile


@pytest.fixture(scope="module")
def tables():
    return validate(read_files(ROOT / "data/v1.0.0"), "v1.0.0")[1]


def render(view):
    script = f"""
from views.{view} import {view}
from src.database import ROOT,read_files,validate
from src.filters import NAMES
tables=validate(read_files(ROOT/"data/v1.0.0"),"v1.0.0")[1]
{view}(tables,NAMES,list(NAMES),2000,2025)
"""
    app = AppTest.from_string(script, default_timeout=30).run()
    assert not app.exception and not app.error
    if view == "matriz":
        assert len(app.get("plotly_chart")) == 2
    else:
        assert len(app.get("plotly_chart")) >= 3
    return app


def test_matriz(tables):
    countries = ["BRA", "ARG", "PRY", "URY"]
    data = matrix_data(tables, countries)
    g, solar = composition(data, countries, 2025, ["Solar"])
    assert g == D("974.8") and solar["Solar"] == D("94.22")
    assert composition(data, ["BRA"], 2025, ["Other renewables"])[1]["Other renewables"] is None
    assert composition(data, ["PRY"], 2025, ["Other renewables"])[1]["Other renewables"] == 0
    app = render("matriz")
    assert app.radio[0].value == "%" and app.selectbox[0].value == 2025
    app.multiselect[0].set_value(["Solar"]).run()
    assert len(app.dataframe[0].value) == 4
    app.radio[0].set_value("TWh").run()
    app.selectbox[0].select(2020).run()
    assert app.selectbox[0].value == 2020
    assert not app.exception
    app.multiselect[0].set_value([]).run()
    assert app.info


def test_matrix_profiles_and_filter(tables):
    codes = ["BRA", "ARG", "PRY", "URY"]
    data = matrix_data(tables, codes)
    sources = {s for _, _, s in data[1]}
    for row in tables["evolucao_renovaveis"].to_pylist():
        code, year = row["entity_code"], row["ano"]
        pair = composition(data, [code], year, sources)
        _, share, green, count = profile(pair, data[2][code, year][1])
        active = [v for v in pair[1].values() if v and v > 0]
        assert count == len(active)
        assert share == max(active) * 100 / row["geracao_total_twh"]
        assert green == row["renovaveis_pct"]
    national = {"Brasil": composition(data, ["BRA"], 2025, sources)}
    assert matrix_chart(national, ["Solar"], "%").data[0].x[0] == D(8802) / D("763.67")
    assert matrix_chart(national, ["Solar"], "TWh").data[0].x[0] == D("88.02")
    assert profile((0, {"Solar": 0}), 0)[1:] == (None, None, 0)
    assert profile((None, {"Solar": None}), None)[1:] == (None, None, None)


def test_transicao(tables):
    from src.metrics import annual, br, diff
    from src.queries import annual_data

    codes = ["BRA", "ARG", "PRY", "URY"]
    data = annual_data(tables, codes)
    a, b = [annual(data, codes, y) for y in (2000, 2025)]
    assert br(b["rp"]) == "79,27"
    assert diff(b["r"], a["r"]) == D("370.90")
    assert diff(b["f"], a["f"]) == D("90.57")
    assert annual(data, ["URY"], 2025)["rp"] == D("97.85")
    from views.transicao import transition_rows

    matrix = matrix_data(tables, codes)
    rows = transition_rows(matrix, codes, 2000, 2025)
    assert [(r[0], r[3]) for r in rows] == [
        ("URY", D("4.44")),
        ("ARG", D("1.41")),
        ("PRY", 0),
        ("BRA", D("-2.63")),
    ]
    assert rows[2][4:] == (D("53.49"), D("45.40"))
    assert all(r[3] is None for r in transition_rows(matrix, codes, 2020, 2020))
    matrix[0]["ARG", 2025] = 0
    del matrix[2]["URY", 2000]
    assert [r[3] for r in transition_rows(matrix, ["ARG", "URY"], 2000, 2025)] == [None, None]


def test_tecnologias(tables):
    from src.metrics import annual, br
    from src.queries import annual_data

    codes = ["BRA", "ARG", "PRY", "URY"]
    data = annual_data(tables, codes)
    now = annual(data, codes, 2025)
    assert now["solar"] == D("94.22") and now["eolica"] == D("139.34")
    assert br(now["combined_pct"]) == "23,96"
    assert data["BRA", 2025]["solar"] - data["BRA", 2020]["solar"] == D("77.27")
    app = render("tecnologias")
    assert len(app.get("plotly_chart")) == 5
    assert app.radio(key="tech_history_unit").value == "%"
    assert app.radio(key="tech_comparison_unit").value == "%"
    assert app.radio(key="tech_scale").value == "Individual"
    assert all(radio.key != "tech_mode" for radio in app.radio)
    app.radio(key="tech_scale").set_value("Compartilhada").run()
    app.radio(key="tech_history_unit").set_value("TWh").run()
    app.radio(key="tech_scale").set_value("Individual").run()
    app.radio(key="tech_comparison_unit").set_value("TWh").run()
    app.selectbox(key="tech_year").select(2020).run()
    assert not app.exception and len(app.get("plotly_chart")) == 5
    assert app.selectbox(key="tech_year").value == 2020


@pytest.mark.parametrize("unit", ["%", "TWh"])
def test_history_curves(unit):
    from src.components import SUN, WIND
    from views.tecnologias import history_chart

    years = [2021, 2022, 2023]
    series = {"Solar": [0, None, 1], "Eólica": [3, 4, 5]}
    fig = history_chart(years, series, unit, 6)
    assert fig.layout.hovermode == "x unified"
    assert fig.layout.dragmode == "zoom"
    assert not fig.layout.xaxis.fixedrange and not fig.layout.yaxis.fixedrange
    assert fig.layout.yaxis.range == (0, 6)
    assert [trace.line.color for trace in fig.data] == [SUN, WIND]
    assert "Solar · sem dados" in fig.data[1].text[1]
    for trace in fig.data:
        assert list(trace.x) == years
        assert list(trace.y) == series[trace.name]
        assert not trace.connectgaps


def test_solar_wind_gold(tables):
    from src.filters import NAMES
    from src.queries import annual_data
    from views.tecnologias import comparison, observation

    codes = list(NAMES)
    data = annual_data(tables, codes)
    for key in ("solar", "eolica"):
        for row in tables["evolucao_" + key].to_pylist():
            assert observation(data, row["entity_code"], row["ano"], key) == (
                row[key + "_twh"],
                row[key + "_pct"],
            )
    data["BRA", 2025]["solar"] = None
    data["ARG", 2025]["g"] = 0
    del data["URY", 2025]
    assert observation(data, "BRA", 2025, "solar") == (None, None)
    assert observation(data, "ARG", 2025, "solar") == (D("5.53"), None)
    assert observation(data, "URY", 2025, "solar") == (None, None)
    fig = comparison(data, NAMES, ["BRA", "PRY"], 2025, "%")
    assert fig.data[0].x[0] is None and fig.data[1].x[1] == 0


def test_balanco(tables):
    from src.metrics import annual, balance_class, br
    from src.queries import annual_data

    codes = ["BRA", "ARG", "PRY", "URY"]
    data = annual_data(tables, codes)
    assert data["PRY", 2025]["net"] == D("-15.70")
    assert balance_class(data["PRY", 2025]["net"]) == "Exportador líquido"
    assert balance_class(D(0)) == "Intercâmbio equilibrado"
    assert balance_class(None) == "Dados indisponíveis"
    assert br(annual(data, codes, 2025)["balance_pct"]) == "0,81"
    app = render("balanco")
    app.radio[0].set_value("% da demanda").run()
    assert not app.exception
    app.radio(key="sufficiency_mode").set_value("Evolução histórica").run()
    assert not app.exception and len(app.get("plotly_chart")) == 3
    assert len(app.dataframe) == 2


def test_proporcional(tables):
    from src.metrics import br, cagr, proportional
    from src.queries import annual_data

    data = annual_data(tables, ["BRA", "ARG", "PRY", "URY"])
    row = proportional(data, ["BRA"], 2025, "solar")
    assert [br(row[k]) for k in ("index", "growth", "cagr", "pp")] == [
        "818,79",
        "718,79",
        "52,28",
        "9,81",
    ]
    empty = proportional(data, ["PRY"], 2025, "eolica")
    assert empty["pp"] == 0 and empty["index"] is None and empty["cagr"] is None
    assert proportional(data, ["BRA"], 2019, "g")["index"] is None
    assert proportional(data, ["BRA"], 2020, "r")["index"] == 100
    assert cagr(D(0), D(3), 5) == -100 and cagr(D(1), D(0), 2) is None
    del data["BRA", 2024]
    assert proportional(data, ["BRA"], 2025, "solar")["annual"] is None
    app = render("proporcional")
    for name in ["Geração total", "Renováveis", "Eólica"]:
        app.radio[0].set_value(name).run()
        assert not app.exception


def test_gold_national_indicators(tables):
    from src.metrics import proportional
    from src.queries import annual_data

    data = annual_data(tables, ["ARG", "BRA", "PRY", "URY"])
    assert len(data) == 104
    fields = {
        "index": "indice_base_100",
        "growth": "crescimento_acumulado_pct",
        "pp": "evolucao_participacao_pp",
        "annual": "crescimento_anual_pct",
    }
    for tech in ["solar", "eolica"]:
        for row in tables["evolucao_" + tech].to_pylist():
            checked = proportional(data, [row["entity_code"]], row["ano"], tech)
            for result, column in fields.items():
                assert checked[result] == row[column]


def test_coverage_and_nulls(tables):
    from src.metrics import annual, cagr, proportional
    from src.queries import annual_data

    codes = ["BRA", "ARG"]
    data = annual_data(tables, codes)
    data["BRA", 2025]["d"] = 0
    data["BRA", 2025]["r"] = None
    assert annual(data, ["BRA"], 2025)["balance_pct"] is None
    assert annual(data, codes, 2025)["rp"] is None
    assert proportional(data, codes, 2025, "r")["growth"] is None
    assert cagr(None, 100, 1) is None and cagr(100, 100, 0) is None
    del data["ARG", 2025]
    assert annual(data, codes, 2025)["g"] is None
    assert proportional(data, codes, 2025, "g")["index"] is None


def test_future_and_fixed_base(tables):
    from src.metrics import proportional
    from src.queries import annual_data

    data = annual_data(tables, ["BRA"])
    data["BRA", 2032] = {**data["BRA", 2025], "g": data["BRA", 2020]["g"] * 2}
    future = proportional(data, ["BRA"], 2032, "g")
    assert future["index"] == 200 and future["growth"] == 100
    assert future["annual"] is None
    assert future["pp"] == 0
    assert future["cagr"].quantize(D("0.01")) == D("5.95")


def test_all_views_empty():
    script = """
from views.matriz import matriz
from views.balanco import balanco
from views.tecnologias import tecnologias
from views.proporcional import proporcional
for view in [matriz,tecnologias,balanco,proporcional]:
    view({}, {}, [], 2020,2025)
"""
    app = AppTest.from_string(script, default_timeout=30).run()
    assert not app.exception and len(app.info) == 4 and not app.get("plotly_chart")


@pytest.mark.parametrize("start,end", [(2018, 2019), (2020, 2020), (2022, 2025)])
def test_periods(start, end):
    script = f"""
from views.proporcional import proporcional
from src.database import ROOT,read_files,validate
from src.filters import NAMES
tables=validate(read_files(ROOT/"data/v1.0.0"),"v1.0.0")[1]
proporcional(tables,NAMES,["PRY"],{start},{end})
"""
    app = AppTest.from_string(script, default_timeout=30).run()
    app.radio[0].set_value("Eólica").run()
    assert not app.exception and app.info
