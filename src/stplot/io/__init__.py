"""Input/output loaders for tabular and spatial state & trends data."""

from stplot.io.spatial import read_spatial
from stplot.io.tabular import read_results

__all__ = ["read_results", "read_spatial"]
