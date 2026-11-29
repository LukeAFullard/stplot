"""Tests for stplot.io readers."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from stplot.io import read_results


def test_read_results_csv_and_tsv(tmp_path: Path, sample_state_df: pd.DataFrame) -> None:
    csv_path = tmp_path / "state.csv"
    sample_state_df.to_csv(csv_path, index=False)
    loaded_csv = read_results(csv_path)
    pd.testing.assert_frame_equal(loaded_csv, sample_state_df)

    tsv_path = tmp_path / "state.tsv"
    sample_state_df.to_csv(tsv_path, sep="\t", index=False)
    loaded_tsv = read_results(tsv_path)
    pd.testing.assert_frame_equal(loaded_tsv, sample_state_df)


def test_read_results_errors(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        read_results(tmp_path / "missing.csv")

    bad_file = tmp_path / "data.json"
    bad_file.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported tabular file format"):
        read_results(bad_file)
