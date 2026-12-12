"""stplot: Post-processing and templated plotting helpers for state and trends results."""

from stplot import config, io, plots, reporting, theme, transform
from stplot.config import Config, list_presets, load_config
from stplot.plots import save_figure

__version__ = "0.1.14"

__all__ = [
    "Config",
    "__version__",
    "config",
    "io",
    "list_presets",
    "load_config",
    "plots",
    "reporting",
    "save_figure",
    "theme",
    "transform",
]
