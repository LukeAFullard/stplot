"""Shared pytest fixtures and headless Matplotlib setup for stplot tests."""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")

import pandas as pd
import pytest


@pytest.fixture
def sample_state_df() -> pd.DataFrame:
    """Synthetic NPS-FM / LAWA state results DataFrame matching real column schema."""
    return pd.DataFrame(
        {
            "sID": [
                "Manawatu at Hopelands",
                "Manawatu at Opiki Bridge",
                "Manawatu at Weber Road",
                "Rangitikei at Mangaweka",
                "Whangaehu at Kauangaroa",
                "Whanganui at Te Maire",
            ],
            "npID": ["DRP", "DRP", "DRP", "DRP", "DRP", "DRP"],
            "Attr": ["NOF.DRP.Med"] * 6,
            "NOF_Grade": ["A", "B", "C", "D", "B", "A"],
            "Freshwater.Management.Unit.FMU": [
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Rangitikei/Turakina",
                "Whangaehu",
                "Whanganui",
            ],
            "DirectionConf": [
                "Virtually certain",
                "Very likely",
                "As likely as not",
                "Unlikely",
                "Extremely unlikely",
                "As likely as not",
            ],
            "Improving_Confidence": [
                "Virtually certain improving",
                "Very likely improving",
                "As likely as not improving",
                "Unlikely improving",
                "Extremely unlikely improving",
                "As likely as not improving",
            ],
            "FilterOK": [True, True, True, True, True, True],
        }
    )


@pytest.fixture
def sample_zone_lookup() -> pd.DataFrame:
    """Synthetic site-to-FMU lookup table."""
    return pd.DataFrame(
        {
            "sID": [
                "Manawatu at Hopelands",
                "Manawatu at Opiki Bridge",
                "Manawatu at Weber Road",
                "Rangitikei at Mangaweka",
                "Whangaehu at Kauangaroa",
            ],
            "Freshwater.Management.Unit.FMU": [
                "Manawatu",
                "Manawatu",
                "Manawatu",
                "Rangitikei/Turakina",
                "Whangaehu",
            ],
        }
    )


TEST_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="188" height="38" viewBox="0 0 188 38">'
    '<rect width="188" height="38" fill="#243746"/><circle cx="19" cy="19" r="15" '
    'fill="#00A6CF"/></svg>'
)


@pytest.fixture(autouse=True)
def _offline_assets(monkeypatch, tmp_path_factory):
    """Tests never download: config web links (e.g. the One Plan preset's logo) resolve to
    a small synthetic SVG instead."""
    from stplot.config import loader

    svg = tmp_path_factory.getbasetemp() / "test_logo.svg"
    if not svg.exists():
        svg.write_text(TEST_SVG, encoding="utf-8")
    monkeypatch.setattr(loader, "_download_asset", lambda url, timeout: svg)
