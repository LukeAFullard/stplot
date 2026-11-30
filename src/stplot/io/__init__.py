"""Input/output loaders for tabular and spatial state & trends data."""

from stplot.io.spatial import read_spatial
from stplot.io.tabular import merge_period_files, read_results

__all__ = ["merge_period_files", "read_results", "read_spatial"]
