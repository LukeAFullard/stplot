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
