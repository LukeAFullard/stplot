"""Example 74: Best-to-worst site order and smaller Word reports.

order_sites_by_compliance ranks sites by the share of criteria they meet, then by how
far their results sit inside (or outside) the limits; use the list as site_order= or
with apply_site_order. fit_figures_to_page and compress_docx_images tidy a finished
Word report: tall pictures are shrunk to fit the page and chart images are stored with
fewer colours (they look the same, the file is about half the size). The report
builders apply both through config.document (max_figure_height_mm, compress_images).
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

import stplot as stp  # noqa: E402

here = Path(__file__).parent
# Synthetic One Plan results: the same demo data as the web app's One Plan demo.
sys.path.insert(0, str(here.parent.parent / "webapp"))
import sample_data  # noqa: E402

cfg = stp.load_config("horizons_one_plan")
demo = sample_data.make_one_plan_example()
df = demo["state_df"]
now = df[df["Period"] == "2020-2025"]


def save(fig, name: str) -> None:
    out = here / name
    stp.save_figure(fig, out, dpi=110, config=cfg)
    plt.close(fig)
    print(f"Saved {out}")


import tempfile  # noqa: E402

manawatu = now[now[cfg.columns["zone"]] == "Manawatu"]
order = stp.transform.order_sites_by_compliance(manawatu, config=cfg)
print("Best to worst:", order)

# Use the order in a chart that takes site_order=.
fig, _ = stp.plots.compliance_dot_matrix(
    manawatu, site_order=order, title="Manawatū FMU sites, best first", config=cfg
)
save(fig, "dot_matrix_best_first.png")

# Word clean-up: a report with one very tall figure.
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    tpl = stp.reporting.create_starter_docx_template(tmp / "template.docx", config=cfg)
    fig, _ = stp.plots.criteria_met_bars(now, group_col="site_id", config=cfg)
    fig.savefig(tmp / "tall.png", dpi=200)
    plt.close(fig)
    plain = stp.reporting.render_docx_report(
        tpl, tmp / "plain.docx", figures={"state_bar_fig": tmp / "tall.png"}, config=cfg
    )
    tidy = stp.reporting.render_docx_report(
        tpl,
        tmp / "tidy.docx",
        figures={"state_bar_fig": tmp / "tall.png"},
        max_figure_height_mm=200,
        compress_images=True,
        config=cfg,
    )
    for path in (plain, tidy):
        print(f"{path.name}: {path.stat().st_size // 1024} KB")
