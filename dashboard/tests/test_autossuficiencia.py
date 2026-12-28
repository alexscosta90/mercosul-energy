from decimal import Decimal as D

import pytest

from src.charts import COLORS
from src.database import ROOT, read_files, validate
from src.filters import NAMES
from src.metrics import br
from views.balanco import balance_data, comparison, history, sufficiency


@pytest.fixture(scope="module")
def gold():
    folder = ROOT / "data/v1.0.0"
    table = validate(read_files(folder), folder.name)[1]["balanco_eletrico"]
    return table, balance_data({"balanco_eletrico": table}, list(NAMES))


def test_gold(gold):
    table, data = gold
    assert len(data) == table.num_rows == 104
    for row in table.to_pylist():
        key = row["entity_code"], row["ano"]
        expected = 100 * row["geracao_total_twh"] / row["demanda_twh"]
        assert sufficiency(data[key]) == expected


@pytest.mark.parametrize(
    ("row", "expected"),
    [
        ({"g": D(60), "d": D(80), "net": D(-50)}, D(75)),
        ({"g": D(80), "d": D(80)}, D(100)),
        ({"g": D(0), "d": D(80)}, D(0)),
        ({"g": D(80), "d": D(0)}, None),
        ({"g": None, "d": D(80)}, None),
        ({"g": D(80), "d": None}, None),
        ({}, None),
    ],
)
def test_limites(row, expected):
    assert sufficiency(row) == expected


def test_comparacao(gold):
    _, data = gold
    fig = comparison(data, NAMES, list(NAMES), 2025)
    bars = fig.data[0]
    assert list(bars.y) == ["Paraguai", "Brasil", "Argentina", "Uruguai"]
    assert list(bars.marker.color) == [COLORS[c] for c in ["PRY", "BRA", "ARG", "URY"]]
    assert [br(v) for v in bars.x] == ["152,86", "98,51", "94,31", "81,19"]
    assert list(bars.customdata[0]) == [
        "45,40 TWh",
        "29,70 TWh",
        "−15,70 TWh",
        "152,86%",
        "Exportador líquido",
    ]
    assert fig.layout.shapes[0].x0 == fig.layout.shapes[0].x1 == 100
    assert comparison({}, NAMES, ["PRY"], 2025) is None


def test_serie(gold):
    _, data = gold
    filtered = {k: v for k, v in data.items() if k != ("BRA", 2024)}
    fig = history(filtered, NAMES, ["BRA"], [2023, 2024, 2025])
    assert len(fig.data) == 1 and list(fig.data[0].x) == [2023, 2024, 2025]
    assert fig.data[0].y[1] is None and not fig.data[0].connectgaps
    assert fig.layout.shapes[0].y0 == fig.layout.shapes[0].y1 == 100
    assert history({}, NAMES, ["BRA"], [2030]) is None
