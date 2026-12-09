"""Text and annotation helpers that work on Matplotlib and Plotly figures.

Each helper takes either a Matplotlib ``Axes`` / ``Figure`` or a Plotly ``Figure``, draws in
the shared theme (fonts, colours) and returns the object it was given, so calls can be
chained after any ``stplot.plots`` template::

    fig, ax = stp.plots.state_band_bar(df, config=cfg)
    add_reference_line(ax, 50, label="Regional target", config=cfg)
    add_callout(ax, "Largest decline", xy=(2, 61), offset=(30, 25), config=cfg)
    add_source_note(fig, config=cfg)  # text from config.theme.source_note
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from stplot.config import Config, ensure_config

_SOURCE_NOTE_GID = "stplot-source-note"


def _is_plotly(obj: Any) -> bool:
    return type(obj).__module__.startswith("plotly")


def _mpl_axes(obj: Any, func: str) -> Axes:
    if isinstance(obj, Axes):
        return obj
    if isinstance(obj, Figure):
        if not obj.axes:
            raise ValueError(f"{func}: the Matplotlib figure has no axes.")
        return obj.axes[0]
    raise TypeError(
        f"{func}: expected a Matplotlib Axes/Figure or a Plotly Figure, got {type(obj).__name__}."
    )


def add_source_note(
    fig: Any,
    text: str | None = None,
    *,
    config: str | Path | Config | None = None,
) -> Any:
    """Add a source / footnote line under a figure.

    Args:
        fig: Matplotlib Figure or Axes, or Plotly Figure.
        text: Note text. Defaults to ``config.theme.source_note``; nothing is drawn if both
            are empty. Calling again replaces the earlier note.
        config: Supplies the default text and the caption font size and colour.

    Returns:
        The object passed in.
    """
    cfg = ensure_config(config)
    t = cfg.theme
    note = t.source_note if text is None else text
    if not note:
        return fig
    if _is_plotly(fig):
        anns = [
            a
            for a in (fig.layout.annotations or ())
            if getattr(a, "name", None) != _SOURCE_NOTE_GID
        ]
        fig.layout.annotations = anns
        fig.add_annotation(
            name=_SOURCE_NOTE_GID,
            text=note,
            xref="paper",
            yref="paper",
            x=0,
            y=0,
            xanchor="left",
            yanchor="top",
            yshift=-45,
            showarrow=False,
            align="left",
            font={"size": t.caption_size, "color": t.caption_color},
        )
        bottom = fig.layout.margin.b if fig.layout.margin.b is not None else 0
        fig.update_layout(margin={"b": max(bottom, 80)})
        return fig
    mfig = fig.figure if isinstance(fig, Axes) else fig
    if not isinstance(mfig, Figure):
        raise TypeError(f"add_source_note: unsupported figure type {type(fig).__name__}.")
    for old in [a for a in mfig.texts if a.get_gid() == _SOURCE_NOTE_GID]:
        old.remove()
    # Below everything drawn so far (rotated tick labels and legends under the axes can
    # reach past the figure's bottom edge), left-aligned with the leftmost artist.
    x, y = 0.01, 0.0
    try:
        w_in, h_in = mfig.get_size_inches()
        tight = mfig.get_tightbbox(mfig.canvas.get_renderer())
        x = min(x, tight.x0 / w_in)
        y = min(y, tight.y0 / h_in - 0.06 / h_in)
    except Exception:  # pragma: no cover - backends without a renderer
        pass
    mfig.text(
        x,
        y,
        note,
        ha="left",
        va="top",
        fontsize=t.caption_size,
        color=t.caption_color,
        gid=_SOURCE_NOTE_GID,
    )
    return fig


def add_callout(
    target: Any,
    text: str,
    xy: tuple[Any, Any],
    *,
    offset: tuple[float, float] = (30.0, 30.0),
    arrow: bool = True,
    color: str | None = None,
    config: str | Path | Config | None = None,
) -> Any:
    """Add a text callout pointing at a data point.

    Args:
        target: Matplotlib Axes (or Figure: first axes) or Plotly Figure.
        text: Callout text.
        xy: Data coordinates of the point (category labels work on categorical axes).
        offset: Text position relative to the point, in points (right, up).
        arrow: Draw an arrow from the text to the point.
        color: Text and arrow colour. Defaults to ``config.theme.text_color``.
        config: Supplies font size and colours.

    Returns:
        The object passed in.
    """
    cfg = ensure_config(config)
    t = cfg.theme
    c = color or t.text_color
    if _is_plotly(target):
        target.add_annotation(
            x=xy[0],
            y=xy[1],
            text=text,
            showarrow=arrow,
            ax=offset[0] if arrow else 0,
            ay=-offset[1] if arrow else 0,
            xshift=0 if arrow else offset[0],
            yshift=0 if arrow else offset[1],
            arrowhead=2,
            arrowcolor=c,
            font={"size": t.label_size, "color": c},
            bgcolor=t.background_color,
        )
        return target
    ax = _mpl_axes(target, "add_callout")
    ax.annotate(
        text,
        xy=xy,
        xytext=offset,
        textcoords="offset points",
        fontsize=t.label_size,
        color=c,
        ha="left" if offset[0] >= 0 else "right",
        va="bottom" if offset[1] >= 0 else "top",
        arrowprops={"arrowstyle": "->", "color": c, "lw": 1.0} if arrow else None,
        bbox={"boxstyle": "round,pad=0.25", "fc": t.background_color, "ec": "none", "alpha": 0.85},
        zorder=6,
    )
    return target


def add_reference_line(
    target: Any,
    value: float,
    *,
    axis: Literal["x", "y"] = "y",
    label: str | None = None,
    color: str | None = None,
    linestyle: str = "--",
    config: str | Path | Config | None = None,
) -> Any:
    """Draw a labelled horizontal (``axis="y"``) or vertical (``axis="x"``) reference line,
    such as a target, guideline or limit.

    Args:
        target: Matplotlib Axes (or Figure: first axes) or Plotly Figure.
        value: Position of the line in data units.
        axis: ``"y"`` for a horizontal line at y=value, ``"x"`` for a vertical one.
        label: Optional text drawn at the end of the line.
        color: Line colour. Defaults to ``config.theme.text_color``.
        linestyle: Matplotlib line style (``"--"``, ``":"``, ``"-"``); Plotly uses dash.
        config: Supplies font sizes and colours.

    Returns:
        The object passed in.
    """
    if axis not in ("x", "y"):
        raise ValueError(f"add_reference_line: axis must be 'x' or 'y', got {axis!r}.")
    cfg = ensure_config(config)
    t = cfg.theme
    c = color or t.text_color
    if _is_plotly(target):
        dash = {"--": "dash", ":": "dot", "-": "solid", "-.": "dashdot"}.get(linestyle, "dash")
        kw: dict[str, Any] = {"line_color": c, "line_dash": dash, "line_width": 1.5}
        if label:
            kw.update(annotation_text=label, annotation_font_size=t.caption_size)
            kw["annotation_font_color"] = c
        if axis == "y":
            target.add_hline(y=value, annotation_position="top right", **kw)
        else:
            target.add_vline(x=value, annotation_position="top right", **kw)
        return target
    ax = _mpl_axes(target, "add_reference_line")
    if axis == "y":
        ax.axhline(value, color=c, linestyle=linestyle, linewidth=1.2, zorder=4)
        if label:
            ax.text(
                1.0,
                value,
                f" {label}",
                transform=ax.get_yaxis_transform(),
                ha="right",
                va="bottom",
                fontsize=t.caption_size,
                color=c,
                zorder=5,
            )
    else:
        ax.axvline(value, color=c, linestyle=linestyle, linewidth=1.2, zorder=4)
        if label:
            ax.text(
                value,
                1.0,
                f" {label}",
                transform=ax.get_xaxis_transform(),
                ha="left",
                va="top",
                fontsize=t.caption_size,
                color=c,
                zorder=5,
            )
    return target


def add_reference_band(
    target: Any,
    lower: float,
    upper: float,
    *,
    axis: Literal["x", "y"] = "y",
    label: str | None = None,
    color: str | None = None,
    alpha: float = 0.12,
    config: str | Path | Config | None = None,
) -> Any:
    """Shade a labelled band between two values, e.g. a grade band or acceptable range.

    Args:
        target: Matplotlib Axes (or Figure: first axes) or Plotly Figure.
        lower: Lower edge in data units.
        upper: Upper edge in data units.
        axis: ``"y"`` for a horizontal band, ``"x"`` for a vertical one.
        label: Optional text drawn inside the band.
        color: Fill colour. Defaults to ``config.theme.accent_color``.
        alpha: Fill opacity.
        config: Supplies font sizes and colours.

    Returns:
        The object passed in.
    """
    if axis not in ("x", "y"):
        raise ValueError(f"add_reference_band: axis must be 'x' or 'y', got {axis!r}.")
    lo, hi = sorted((lower, upper))
    cfg = ensure_config(config)
    t = cfg.theme
    c = color or t.accent_color
    if _is_plotly(target):
        kw: dict[str, Any] = {"fillcolor": c, "opacity": alpha, "line_width": 0, "layer": "below"}
        if label:
            kw.update(
                annotation_text=label,
                annotation_position="top left",
                annotation_font_size=t.caption_size,
                annotation_font_color=t.caption_color,
            )
        if axis == "y":
            target.add_hrect(y0=lo, y1=hi, **kw)
        else:
            target.add_vrect(x0=lo, x1=hi, **kw)
        return target
    ax = _mpl_axes(target, "add_reference_band")
    if axis == "y":
        ax.axhspan(lo, hi, color=c, alpha=alpha, lw=0, zorder=0)
        if label:
            ax.text(
                0.005,
                hi,
                label,
                transform=ax.get_yaxis_transform(),
                ha="left",
                va="top",
                fontsize=t.caption_size,
                color=t.caption_color,
            )
    else:
        ax.axvspan(lo, hi, color=c, alpha=alpha, lw=0, zorder=0)
        if label:
            ax.text(
                lo,
                0.995,
                f" {label}",
                transform=ax.get_xaxis_transform(),
                ha="left",
                va="top",
                fontsize=t.caption_size,
                color=t.caption_color,
            )
    return target


def relabel(
    target: Any,
    *,
    title: str | None = None,
    xlabel: str | None = None,
    ylabel: str | None = None,
    legend_title: str | None = None,
    legend_labels: dict[str, str] | None = None,
) -> Any:
    """Change the title, axis labels and legend text of a finished figure.

    Arguments left as None are unchanged; pass ``""`` to remove a label.

    Args:
        target: Matplotlib Axes (or Figure: first axes) or Plotly Figure.
        title: New axes title (Matplotlib) or figure title (Plotly).
        xlabel: New x-axis label.
        ylabel: New y-axis label.
        legend_title: New legend title.
        legend_labels: Mapping from current legend entry text to new text.

    Returns:
        The object passed in.
    """
    if _is_plotly(target):
        layout: dict[str, Any] = {}
        if title is not None:
            layout["title_text"] = title
        if xlabel is not None:
            layout["xaxis_title_text"] = xlabel
        if ylabel is not None:
            layout["yaxis_title_text"] = ylabel
        if legend_title is not None:
            layout["legend_title_text"] = legend_title
        if layout:
            target.update_layout(**layout)
        if legend_labels:
            target.for_each_trace(
                lambda tr: (
                    tr.update(name=legend_labels.get(tr.name, tr.name))
                    if tr.name is not None
                    else None
                )
            )
        return target
    ax = _mpl_axes(target, "relabel")
    if title is not None:
        ax.set_title(title)
    if xlabel is not None:
        ax.set_xlabel(xlabel)
    if ylabel is not None:
        ax.set_ylabel(ylabel)
    legends = [ax.get_legend()] + [lg for lg in ax.figure.legends]
    for lg in [lg for lg in legends if lg is not None]:
        if legend_title is not None:
            lg.set_title(legend_title)
        if legend_labels:
            for txt in lg.get_texts():
                txt.set_text(legend_labels.get(txt.get_text(), txt.get_text()))
    return target
