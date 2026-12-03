"""Tests for stplot.config loading, presets, merging, and resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from stplot.config import (
    Config,
    list_presets,
    load_config,
    resolve_category_order,
    resolve_column,
    resolve_palette,
    resolve_spatial_source,
)


def test_default_preset_is_npsfm_lawa() -> None:
    cfg = load_config()
    assert isinstance(cfg, Config)
    assert cfg.name == "npsfm_lawa"
    assert cfg.columns["site_id"] == "sID"
    assert cfg.columns["state_band"] == "NOF_Grade"
    assert cfg.columns["zone"] == "Freshwater.Management.Unit.FMU"
    assert cfg.columns["x"] == "NZTM.X"
    assert cfg.category_orders["state_bands"][:4] == ["A", "B", "C", "D"]
    assert "Virtually certain" in cfg.palettes["trend_confidence"]
    assert "Virtually certain improving" in cfg.palettes["trend_categories"]


def test_list_and_load_presets() -> None:
    presets = list_presets()
    assert "default" in presets
    assert "npsfm_lawa" in presets
    assert "horizons_one_plan" in presets

    hp = load_config("horizons_one_plan")
    assert hp.name == "horizons_one_plan"
    # Overridden fields from horizons_one_plan.yaml
    assert hp.columns["site_id"] == "Site.Name"
    assert hp.columns["indicator"] == "VarName"
    assert hp.columns["state_band"] == "SitePasses"
    assert hp.columns["zone"] == "Freshwater.Management.Unit.FMU"
    assert hp.columns["subzone"] == "Water.management.subzone.One.Plan"
    assert hp.category_orders["state_bands"] == [
        "Pass",
        "Fail",
        "Insufficient data",
        "Insufficient FLOW data",
    ]
    assert set(hp.palettes["state_bands"].keys()) == {
        "Pass",
        "Fail",
        "Insufficient data",
        "Insufficient FLOW data",
    }
    # Inherited fields from default.yaml
    assert hp.columns["sen_slope"] == "AnnualSenSlope"
    assert "trend_categories" in hp.palettes


def test_load_custom_yaml_and_toml(tmp_path: Path) -> None:
    yaml_file = tmp_path / "custom.yaml"
    yaml_file.write_text(
        "name: custom_yaml\ncolumns:\n  site_id: SiteCode\ntheme:\n  title_size: 16\n",
        encoding="utf-8",
    )
    cfg_yaml = load_config(yaml_file)
    assert cfg_yaml.name == "custom_yaml"
    assert cfg_yaml.columns["site_id"] == "SiteCode"
    assert cfg_yaml.columns["state_band"] == "NOF_Grade"  # inherited
    assert cfg_yaml.theme.title_size == 16

    toml_file = tmp_path / "custom.toml"
    toml_file.write_text(
        'name = "custom_toml"\n[columns]\nsite_id = "LawaSiteID"\n',
        encoding="utf-8",
    )
    cfg_toml = load_config(toml_file)
    assert cfg_toml.name == "custom_toml"
    assert cfg_toml.columns["site_id"] == "LawaSiteID"


def test_resolution_precedence_and_errors() -> None:
    cfg = load_config()
    assert resolve_column(None, cfg, "site_id") == "sID"
    assert resolve_column("CustomSite", cfg, "site_id") == "CustomSite"

    with pytest.raises(KeyError, match="not found in config"):
        resolve_column(None, cfg, "nonexistent_col")

    custom_palette = {"A": "#000000"}
    assert resolve_palette(custom_palette, cfg, "state_bands") == custom_palette
    assert "A" in resolve_palette(None, cfg, "state_bands")

    with pytest.raises(KeyError, match="Palette 'missing'"):
        resolve_palette(None, cfg, "missing")

    assert resolve_category_order(["D", "C"], cfg, "state_bands") == ["D", "C"]
    with pytest.raises(KeyError, match="Category order 'missing'"):
        resolve_category_order(None, cfg, "missing")


def test_load_missing_file_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "does_not_exist.yaml")


def test_spatial_sources_and_resolution() -> None:
    cfg = load_config("npsfm_lawa")
    assert "nz_regional_councils" in cfg.spatial_sources
    assert "horizons_fmu" in cfg.spatial_sources
    assert "horizons_wms" in cfg.spatial_sources
    assert resolve_spatial_source(None, cfg, "horizons_fmu").startswith("https://")
    assert resolve_spatial_source(None, cfg, "horizons_wms").startswith("https://")
    assert resolve_spatial_source("local.gpkg", cfg, "horizons_fmu") == "local.gpkg"

    hp = load_config("horizons_one_plan")
    assert "nz_regional_councils" in hp.spatial_sources  # inherited from default
    assert "horizons_fmu" in hp.spatial_sources
    assert "horizons_wms" in hp.spatial_sources

    with pytest.raises(KeyError, match="Spatial source 'missing'"):
        resolve_spatial_source(None, cfg, "missing")
