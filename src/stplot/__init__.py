"""stplot: Post-processing and templated plotting helpers for state and trends results."""

from stplot import config, io, plots, theme, transform
from stplot.config import Config, list_presets, load_config
from stplot.plots import save_figure

__version__ = "0.1.0"

__all__ = [
    "Config",
    "__version__",
    "config",
    "io",
    "list_presets",
    "load_config",
    "plots",
    "save_figure",
    "theme",
    "transform",
]
