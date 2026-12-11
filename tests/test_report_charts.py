"""Charts ported from the approved One Plan assessment report."""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import stplot as stp  # noqa: E402

WEBAPP = Path(__file__).resolve().parents[1] / "webapp"
if str(WEBAPP) not in sys.path:
    sys.path.insert(0, str(WEBAPP))
import sample_data  # noqa: E402

SEL = {"count_statuses": ["Final", "Interim"], "flow_limited": "interim"}


@pytest.fixture(scope="module")
def cfg() -> stp.Config:
    return stp.load_config("horizons_one_plan")


@pytest.fixture(scope="module")
def demo() -> dict:
    return sample_data.make_one_plan_example()


@pytest.fixture(scope="module")
def df(demo, cfg) -> pd.DataFrame:
    return stp.transform.disambiguate_labels(demo["state_df"], config=cfg)


def _texts(fig) -> list[str]:
    return [t.get_text() for ax in fig.axes for t in ax.texts] + [t.get_text() for t in fig.texts]


# --- criteria_met_donuts ---------------------------------------------------------------
def test_met_donuts_grid_with_total(df, cfg, tmp_path) -> None:
    fig, axes = stp.plots.criteria_met_donuts(df, title="Met", config=cfg, **SEL)
    titles = [ax.get_title() for ax in axes]
    assert titles[0] == "River SoE" and titles[-1] == "All results"
    t = stp.transform.summarise_met_by_status(
        df.assign(_a="a"), group_col="_a", site_types="all", config=cfg, **SEL
    ).iloc[0]
    assert f"{100 * t['n_met'] / t['n_counted']:.0f}%" in [x.get_text() for x in axes[-1].texts]
    assert any("interim" in s for s in _texts(fig))
    legend = [t.get_text() for t in fig.legends[0].get_texts()]
    assert legend == ["Met (Final)", "Met (Interim)", "Not met (Interim)", "Not met (Final)"]
    stp.plots.save_figure(fig, tmp_path / "donuts.png", config=cfg)
    assert (tmp_path / "donuts.png").stat().st_size > 0
    plt.close(fig)


def test_met_donuts_matrix_and_overrides(df, cfg) -> None:
    fig, axes = stp.plots.criteria_met_donuts(
        df,
        column_col="period",
        order=["Lake", "River SoE"],
        total=None,
        palette={"Pass": "#00ff00", "Fail": "#ff0000"},
        config=cfg,
    )
    periods = sorted(df["Period"].astype(str).unique())
    assert len(axes) == 2 * len(periods)
    assert [ax.get_title() for ax in axes[: len(periods)]] == periods
    rows = [t.get_text() for t in fig.texts]
    assert rows.index("Lake") < rows.index("River SoE")
    # Final only by default: two legend entries, the custom colours.
    legend = fig.legends[0]
    assert [t.get_text() for t in legend.get_texts()] == ["Met", "Not met"]
    assert matplotlib.colors.to_hex(legend.legend_handles[0].get_facecolor()) == "#00ff00"
    plt.close(fig)


def test_met_donuts_errors(df, cfg) -> None:
    with pytest.raises(ValueError, match="no counted results"):
        stp.plots.criteria_met_donuts(df.assign(SitePasses=None, State=None), config=cfg)
    with pytest.raises(KeyError):
        stp.plots.criteria_met_donuts(df, group_col="nope", config=cfg)
