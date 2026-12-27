import pytest
from streamlit.testing.v1 import AppTest

from src.database import ROOT
from src.filters import NAMES


def test_snapshot_period_and_reset():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert tuple(app.select_slider[0].value) == (2015, 2025)
    app.select_slider[0].set_value((2000, 2025)).run()
    app.multiselect[0].set_value(["URY"]).run()
    assert tuple(app.select_slider[0].value) == (2000, 2025)
    app.button[0].click().run()
    assert not app.exception and not app.error
    assert tuple(app.select_slider[0].value) == (2015, 2025)
    assert set(app.multiselect[0].value) == set(NAMES)


@pytest.mark.parametrize(
    ("years", "expected"),
    [
        (list(range(2000, 2033)), (2022, 2032)),
        ([2030, 2031, 2032], (2030, 2032)),
        ([2000, 2021, 2023, 2032], (2023, 2032)),
    ],
)
def test_future_period(years, expected):
    app = AppTest.from_string(f"""
import pyarrow as pa
from src.filters import shared
years = {years!r}
shared(pa.table({{"ano": years, "entity_code": ["BRA"]*len(years), "entity": ["Brasil"]*len(years)}}))
""").run()
    assert tuple(app.select_slider[0].value) == expected
    app.select_slider[0].set_value((years[0], years[1])).run()
    app.button[0].click().run()
    assert not app.exception and tuple(app.select_slider[0].value) == expected
