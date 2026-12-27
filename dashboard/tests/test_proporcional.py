from decimal import Decimal as D

import pytest
from streamlit.testing.v1 import AppTest

from src.database import ROOT, read_files, validate
from src.filters import NAMES
from src.metrics import br
from src.queries import annual_data
from views.proporcional import (
    MODES,
    OPTIONS,
    bars,
    cards,
    evolution,
    highlights,
    ordered,
    trajectory,
    volumes,
)


@pytest.fixture(scope="module")
def gold():
    tables = validate(read_files(ROOT / "data/v1.0.0"), "v1.0.0")[1]
    return annual_data(tables, list(NAMES))


@pytest.mark.parametrize("start", [2015, 2020])
@pytest.mark.parametrize("key", list(OPTIONS.values()))
@pytest.mark.parametrize("codes", [["BRA"], list(NAMES)])
def test_dynamic(gold, start, key, codes):
    series = evolution(gold, codes, start, 2025, key)
    x = sum(gold[c, start][key] for c in codes)
    y = sum(gold[c, 2025][key] for c in codes)
    final = series[2025]
    assert series[start]["index"] == 100
    assert series[start]["annual"] is None and series[start]["annual_twh"] is None
    assert final["absolute"] == y - x
    assert final["growth"] == (y - x) * 100 / x
    assert final["index"] == 100 * y / x
    assert final["cagr"] == ((y / x) ** (D(1) / (2025 - start)) - 1) * 100
    if key == "g":
        assert final["pp"] is None
    else:
        assert final["pp"] == 100 * y / sum(gold[c, 2025]["g"] for c in codes) - 100 * x / sum(
            gold[c, start]["g"] for c in codes
        )


def test_base_small_zero_and_single(gold):
    small = evolution(gold, ["BRA"], 2015, 2025, "solar")[2025]
    assert small["base"] == D("0.06") and small["growth"] == 146600
    assert small["absolute"] == D("87.96")
    zero = evolution(gold, ["PRY"], 2015, 2025, "solar")[2025]
    assert all(zero[k] is None for k in ("index", "growth", "cagr"))
    assert zero["absolute"] == D("0.05") and zero["pp"] > 0
    one = evolution(gold, ["BRA"], 2018, 2018, "g")[2018]
    assert one["index"] == 100 and one["absolute"] == one["growth"] == 0
    assert one["cagr"] is one["annual"] is None
    assert evolution(gold, ["PRY"], 2015, 2025, "eolica")[2025]["pp"] == 0


def test_missing_and_final_zero(gold):
    # Cenários de borda apenas em memória, sem modificar o snapshot.
    local = gold.copy()
    del local["BRA", 2024]
    local["BRA", 2025] = {**gold["BRA", 2025], "solar": D(0)}
    points = evolution(local, ["BRA"], 2020, 2025, "solar")
    assert points[2025]["growth"] == points[2025]["cagr"] == -100
    assert points[2025]["annual"] is points[2025]["annual_twh"] is None
    fig = trajectory({"BRA": points}, NAMES, list(points))
    assert fig.data[0].y[-2] is None and not fig.data[0].connectgaps
    assert fig.data[0].y[-1] == 0
    incomplete = evolution(local, ["ARG", "BRA"], 2024, 2025, "solar")[2025]
    assert incomplete["base"] is incomplete["growth"] is incomplete["absolute"] is None
    assert incomplete["pp"] is None
    assert incomplete["x"] == gold["ARG", 2025]["solar"]


def test_reconcile(gold, monkeypatch):
    from src import theme

    series = {c: evolution(gold, [c], 2015, 2025, "solar") for c in NAMES}
    summary = evolution(gold, list(NAMES), 2015, 2025, "solar")[2025]
    tiles = []
    monkeypatch.setattr(theme, "tiles", tiles.extend)
    cards(summary, "solar", 2015, 2025)
    assert [t[1] for t in tiles] == ["+72.376,92", "+93,21", "+94,09", "+9,65"]
    assert sum(p[2025]["absolute"] for p in series.values()) == summary["absolute"]
    table = volumes(series, NAMES, 2015, 2025, "solar").data.set_index("País")
    chart = bars(series, NAMES, 2015, 2025, ["growth", "absolute"])
    for i, c in enumerate(ordered(series, 2025, "growth")):
        row = series[c][2025]
        assert chart.data[0].x[i] == row["growth"]
        assert chart.data[1].x[i] == row["absolute"]
        assert table.loc[NAMES[c], "Crescimento absoluto (TWh)"] == float(row["absolute"])
    assert chart.data[0].x[-1] is None and chart.data[1].x[-1] == D("0.05")
    assert "146.600,00%" in highlights(series, NAMES, 2015, 2025, "solar")[0][1]
    assert "0,06" in highlights(series, NAMES, 2015, 2025, "solar")[0][1]
    assert br(evolution(gold, ["BRA"], 2020, 2025, "solar")[2025]["pp"]) == "9,82"
    wind = evolution(gold, ["URY"], 2020, 2025, "eolica")[2025]
    assert br(wind["growth"]) == "−11,13" and br(wind["pp"]) == "0,20"


def test_modes_and_total():
    app = AppTest.from_string(
        """
from src.database import ROOT, read_files, validate
from src.filters import NAMES
from views.proporcional import proporcional
tables=validate(read_files(ROOT/"data/v1.0.0"),"v1.0.0")[1]
proporcional(tables,NAMES,list(NAMES),2015,2025)
""",
        default_timeout=30,
    ).run()
    assert not app.exception and app.radio[1].value == MODES[0]
    assert len(app.expander) == 3 and len(app.dataframe[0].value.columns) == 7
    for mode in MODES[1:]:
        app.radio[1].set_value(mode).run()
        assert not app.exception
    app.radio[2].set_value("Variação anual (TWh)").run()
    app.radio[0].set_value("Geração total").run()
    assert not app.exception and len(app.dataframe[0].value.columns) == 6
    assert len(app.get("plotly_chart")) == 3
    assert any("Geração no ano final" in h.proto.body for h in app.get("html"))
