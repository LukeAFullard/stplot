"""Example 53: End-to-end Horizons One Plan Compliance Word (.docx) report.

Writes the reusable One Plan Word template to ``templates/`` and builds a complete report
from the synthetic One Plan demo data (the same data as the web app's One Plan demo):
headings with placeholders for your text, and every standard figure and table filled in.
"""

import shutil
import sys
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import stplot as stp  # noqa: E402

here = Path(__file__).parent
repo = here.parent.parent
sys.path.insert(0, str(repo / "webapp"))
import sample_data  # noqa: E402

cfg = stp.load_config("horizons_one_plan")
cfg.export.dpi = 120  # keeps this committed example small; real reports use 300
# The preset fetches the council logo from its website for the cover. This example is
# committed to the repository, which must not hold the logo, so it is left out here.
cfg.document.logo_path = ""

# 1. The reusable template: headings, [bracketed notes] where text goes, figure and
#    table slots, and a logo slot on the cover (filled from document.logo_path when the
#    report is built). Edit it in Word if you like; keep the {{ ... }} tags.
tpl_path = stp.reporting.create_one_plan_report_template(
    repo / "templates" / "horizons_one_plan_report_template.docx", config=cfg
)
print(f"Template: {tpl_path}")

# 2. One call draws every figure and table and fills the template. Text you pass replaces
#    its placeholder; the rest stay as notes of what to write.
demo = sample_data.make_one_plan_example()
state = stp.transform.disambiguate_labels(demo["state_df"], config=cfg)
with tempfile.TemporaryDirectory() as tmp:
    res = stp.reporting.build_one_plan_report(
        state,
        tmp,
        author="Science & Innovation Team",
        abstract="Synthetic example: One Plan Schedule E water quality targets, 2020-2025.",
        text={
            "methods_fmu": "Sites were assigned to Freshwater Management Units by location.",
        },
        discharge_df=demo["discharge_df"],
        html=False,
        figures_zip=False,
        progress=print,
        config=cfg,
    )
    out = here / "horizons_one_plan_report.docx"
    shutil.copy(res["docx"], out)

print(f"Report: {out} ({len(res['figures'])} figures, {len(res['tables'])} tables)")
for line in res["key_findings"]:
    print(" -", line)
