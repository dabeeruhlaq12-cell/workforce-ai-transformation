"""Smoke-test the Streamlit dashboard headlessly (skipped when the dashboard extra is not installed)."""

from pathlib import Path

import pytest

pytest.importorskip("streamlit")
pytest.importorskip("plotly")
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
PAGES = ["Overview", "Opportunities", "Skills and training", "Review queue", "Policy assistant", "Scenarios", "Governance"]


@pytest.mark.parametrize("page", PAGES)
def test_every_page_renders_for_hr_admin(page):
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.radio[0].set_value(page).run()
    assert not at.exception, at.exception


def test_consultant_sees_no_individuals():
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    at.sidebar.selectbox[0].set_value("Consultant").run()
    at.sidebar.radio[0].set_value("Skills and training").run()
    assert not at.exception
    assert any("aggregates only" in w.value for w in at.warning)
