"""The README quick start runs as written (it is the first thing new users try)."""

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

README = Path(__file__).resolve().parents[1] / "README.md"


def test_readme_quick_start_runs(tmp_path, monkeypatch) -> None:
    text = README.read_text(encoding="utf-8")
    match = re.search(r"## Quick Start.*?```python\n(.*?)```", text, re.S)
    assert match, "README has no Quick Start Python block"
    monkeypatch.chdir(tmp_path)
    exec(compile(match.group(1), "README quick start", "exec"), {})
    plt.close("all")
    out = tmp_path / "outputs" / "state_by_fmu.png"
    assert out.exists() and out.stat().st_size > 0


def test_licence_is_mit() -> None:
    root = README.parent
    assert (root / "LICENSE").read_text(encoding="utf-8").startswith("MIT License")
    assert 'license = "MIT"' in (root / "pyproject.toml").read_text(encoding="utf-8")
