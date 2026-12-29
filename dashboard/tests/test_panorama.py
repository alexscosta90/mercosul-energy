import json
from decimal import Decimal as D
from pathlib import Path

import pyarrow as pa
import pytest
from streamlit.testing.v1 import AppTest

from src.database import ROOT, read_files, validate
from src.filters import NAMES
from src.metrics import annual, balance_class, br, delta, insights
from src.queries import query
from src.theme import exchange_card
from views.balanco import balance_data, exchange_history

DIR = ROOT / "data" / "v1.0.0"


@pytest.fixture(scope="module")
def data():
    return validate(read_files(DIR), DIR.name)


def test_snapshot(data):
    m, tables = data
    assert len(tables) == 5 and sum(t.num_rows for t in tables.values()) == 1300
    assert m["countries"] == ["ARG", "BRA", "PRY", "URY"]
    assert sum(sum(t["nulls"].values()) for t in m["tables"].values()) == 612


def test_corruption(monkeypatch):
    original = Path.read_bytes

    def truncated(path):
        data = original(path)
        return data[:-1] if path.name == "balanco_eletrico.parquet" else data

    monkeypatch.setattr(Path, "read_bytes", truncated)
    with pytest.raises(ValueError, match="SHA-256"):
        read_files(DIR)


@pytest.mark.parametrize("change", ["rows", "key", "schema", "source", "nulls", "period"])
def test_manifest(change):
    files = read_files(DIR)
    m = json.loads(files["manifest.json"])
    t = m["tables"]["evolucao_solar"]
    if change == "schema":
        t["columns"][3]["type"] = "double"
    elif change == "source":
        m["source"] = "sandbox"
    elif change == "period":
        m["period"] = [2001, 2025]
    else:
        t[change] = None
    files["manifest.json"] = json.dumps(m).encode()
    with pytest.raises(ValueError):
        validate(files, DIR.name)


def test_annual(data):
    m, t = data
    series, rank = query(t, m["countries"], 2000, 2025)
    assert len(series) == 26
    n = series[-1]
    assert (n["g"], n["d"], n["net"], n["r"]) == tuple(
        map(D, ["974.80", "982.75", "7.95", "772.74"])
    )
    assert br(n["pct"]) == "79,27"
    assert [r["code"] for r in rank] == ["BRA", "ARG", "PRY", "URY"]
    assert br(delta(n["pct"], series[-2]["pct"], True)) == "−0,86"
    assert "78,34%" in insights(n, series[0], rank, dict.fromkeys(m["countries"], "X"))[0][1]


def test_filters_and_previous(data):
    _, t = data
    history, rows = query(t, ["PRY"], 2025, 2025)
    assert len(rows) == 1 and [r["yr"] for r in history] == [2024, 2025]
    assert history[-1]["net"] == D("-15.7")
    assert history[-1]["pct"] == 100
    assert query(t, [], 2020, 2025) == ([], [])
    assert query(t, ["BRA", "XXX"], 2020, 2025)[0] == []


def test_new_year_and_zero(data):
    _, tables = data
    local = {}
    for name in ("balanco_eletrico", "evolucao_renovaveis"):
        row = tables[name].slice(0, 1).to_pylist()[0]
        row.update(ano=2031, geracao_total_twh=D(0))
        local[name] = pa.Table.from_pylist([row], schema=tables[name].schema)
    history, rows = query(local, [row["entity_code"]], 2031, 2031)
    assert history[0]["yr"] == 2031 and history[0]["pct"] is None and rows[0]["pct"] is None


def test_missing(data):
    _, tables = data
    local = tables.copy()
    t = local["balanco_eletrico"]
    row = t.slice(0, 1).to_pylist()[0]
    row["demanda_twh"] = None
    local["balanco_eletrico"] = pa.Table.from_pylist([row], schema=t.schema)
    assert not query(local, [row["entity_code"]], row["ano"], row["ano"])[0]


def test_format():
    assert br(D("12345.675")) == "12.345,68"
    assert br(None) == "—"
    assert delta(1, 0) is None and delta(1, 0, True) == 1
    assert br(0) == "0,00"
    assert br(D("7.95"), True) == "+7,95"


@pytest.mark.parametrize(
    ("net", "demand", "value", "label", "share"),
    [
        ("7.95", "982.75", "7,95", "Importador líquido", "0,81% da demanda"),
        ("-15.70", "29.70", "15,70", "Exportador líquido", "52,86% da demanda"),
        ("0", "100", "0,00", "Intercâmbio equilibrado", "0,00% da demanda"),
        ("1", "0", "1,00", "Importador líquido", "Percentual indefinido"),
        ("-1", None, "1,00", "Exportador líquido", "Percentual indefinido"),
    ],
)
def test_interchange_card(monkeypatch, net, demand, value, label, share):
    from src import theme

    items = []
    monkeypatch.setattr(theme, "tiles", items.extend)
    theme.cards({"g": 1, "pct": 0, "net": D(net), "d": D(demand) if demand else None}, {})
    assert items[3] == ("Intercâmbio elétrico", value, "TWh", label, "#B6A5FF", " · " + share)


@pytest.mark.parametrize(
    "codes,net,value,label",
    [
        (["PRY"], "-15.70", "15,70", "Exportador líquido"),
        (["BRA"], "11.59", "11,59", "Importador líquido"),
        (["ARG"], "9.28", "9,28", "Importador líquido"),
        (["URY"], "2.78", "2,78", "Importador líquido"),
        (list(NAMES), "7.95", "7,95", "Importador líquido"),
    ],
)
def test_exchange_gold(data, codes, net, value, label):
    _, tables = data
    raw = annual(balance_data(tables, codes), codes, 2025)["net"]
    assert raw == D(net) == query(tables, codes, 2025, 2025)[0][-1]["net"]
    assert exchange_card(raw)[1:4] == (value, "TWh", label)


def test_missing_exchange():
    assert exchange_card(None)[1:4] == ("—", "", "Dados indisponíveis")


@pytest.mark.parametrize("key,unit", [("net", "TWh"), ("balance_pct", "% da demanda")])
def test_signed_history(data, key, unit):
    _, tables = data
    records = balance_data(tables, list(NAMES))
    years = list(range(2000, 2026))
    fig = exchange_history(records, NAMES, list(NAMES), years, key, unit)
    traces = {line.name: line for line in fig.data}
    for row in tables["balanco_eletrico"].to_pylist():
        trace = traces[NAMES[row["entity_code"]]]
        i = years.index(row["ano"])
        net = row["importacao_liquida_twh"]
        expected = net if key == "net" else net * 100 / row["demanda_twh"]
        assert float(trace.y[i]) == float(expected)
        assert trace.customdata[i] == balance_class(net)


def test_page():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not app.exception and not app.error
    assert len(app.get("plotly_chart")) == 1
    from src.charts import MEASURES

    for key in MEASURES:
        app.selectbox[0].select(key).run()
        assert not app.exception and not app.error
    app.multiselect[0].set_value(["PRY"]).run()
    assert any("Excedente de geração" in h.proto.body for h in app.get("html"))
    app.multiselect[0].set_value([]).run()
    assert not app.exception and app.info and not app.get("plotly_chart")
    app.button[0].click().run()
    assert not app.exception and len(app.get("plotly_chart")) == 1


def test_balance_by_country(data):
    from views.panorama import balance

    errors = []
    for row in data[1]["balanco_eletrico"].to_pylist():
        g, d, n = (row[k] for k in ("geracao_total_twh", "demanda_twh", "importacao_liquida_twh"))
        coverage, gap = balance({"g": g, "d": d, "net": n})
        assert coverage == g * 100 / d and gap == d - g - n
        if gap:
            errors.append(gap)
    assert len(errors) == 15 and set(errors) == {D("0.01"), D("-0.01")}
    assert balance({"g": 1, "d": 0, "net": -1}) == (None, 0)


def test_geographic(data):
    from views.panorama import enrich

    m, t = data
    _, rows = query(t, m["countries"], 2025, 2025)
    enrich(t, m["countries"], 2025, rows)
    for row in rows:
        for tech, key in [("solar", "solar"), ("eolica", "wind")]:
            match = next(
                r
                for r in t["evolucao_" + tech].to_pylist()
                if r["ano"] == 2025 and r["entity_code"] == row["code"]
            )
            assert row[key] == match[tech + "_pct"]
        assert row["coverage"] == row["g"] * 100 / row["d"]
