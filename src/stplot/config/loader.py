"""Configuration loaders for YAML/TOML files and built-in presets."""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Any

import yaml

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    import tomli as tomllib  # type: ignore[no-redef]

from stplot.config.models import Config, merge_config_dicts

_PRESET_ALIASES: dict[str, str] = {
    "default": "default.yaml",
    "npsfm_lawa": "default.yaml",
    "horizons_one_plan": "horizons_one_plan.yaml",
}


def list_presets() -> list[str]:
    """Return sorted names of built-in configuration presets."""
    return sorted(_PRESET_ALIASES.keys())


_ASSET_CACHE: dict[str, Path | None] = {}


def _download_asset(url: str, timeout: float) -> Path | None:
    """Download ``url`` once per session into a temporary cache folder."""
    import hashlib
    import tempfile
    import urllib.request
    from urllib.parse import urlparse

    if url in _ASSET_CACHE:
        return _ASSET_CACHE[url]
    suffix = Path(urlparse(url).path).suffix.lower() or ".png"
    target = Path(tempfile.gettempdir()) / "stplot_assets"
    target.mkdir(parents=True, exist_ok=True)
    path = target / (hashlib.sha1(url.encode("utf-8")).hexdigest()[:16] + suffix)
    data: bytes | None = None
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "stplot"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            data = resp.read()
    except Exception:  # browser (Pyodide) builds have no sockets: try its fetch
        try:
            from pyodide.http import open_url  # type: ignore[import-not-found]

            data = open_url(url).read().encode("utf-8")  # text formats (SVG) only
        except Exception:
            data = None
    if data:
        path.write_bytes(data)
    _ASSET_CACHE[url] = path if data else None
    return _ASSET_CACHE[url]


def resolve_asset_path(value: str | Path | None, *, timeout: float = 15.0) -> Path | None:
    """Find a file named in a config (e.g. ``document.logo_path``).

    A local file path is used as is. A web link (``http://`` / ``https://``) is
    downloaded once per session to a temporary folder, so files such as an
    organisation's logo are fetched when a report is built and never stored with the
    config or the code. Returns ``None`` when ``value`` is empty, the file does not exist
    or the download fails.
    """
    text = str(value or "").strip()
    if not text:
        return None
    if text.lower().startswith(("http://", "https://")):
        return _download_asset(text, timeout)
    path = Path(text).expanduser()
    return path if path.is_file() else None


def _read_yaml_text(text: str) -> dict[str, Any]:
    parsed = yaml.safe_load(text)
    if parsed is None:
        return {}
    if not isinstance(parsed, dict):
        raise ValueError("Configuration file must contain a top-level mapping.")
    return parsed


def _load_preset_dict(preset_name: str) -> dict[str, Any]:
    filename = _PRESET_ALIASES[preset_name]
    preset_file = resources.files("stplot.config.presets").joinpath(filename)
    return _read_yaml_text(preset_file.read_text(encoding="utf-8"))


def _load_file_dict(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        return _read_yaml_text(path.read_text(encoding="utf-8"))
    if suffix == ".toml":
        with path.open("rb") as f:
            parsed = tomllib.load(f)
        if not isinstance(parsed, dict):
            raise ValueError("TOML configuration file must contain a top-level table.")
        return parsed
    raise ValueError(
        f"Unsupported configuration file extension '{suffix}' for {path}. "
        "Supported formats: .yaml, .yml, .toml."
    )


def load_config(
    source: str | Path | Config | None = None,
    *,
    base: str = "default",
) -> Config:
    """Load an stplot Config from a preset name, YAML/TOML file path, or existing Config.

    Args:
        source: One of:
            - ``None``: Load the default preset (``"npsfm_lawa"``).
            - ``Config``: Returned as-is.
            - Built-in preset name (see :func:`list_presets`).
            - Path (``str`` or ``Path``) to a ``.yaml``, ``.yml``, or ``.toml`` file.
        base: Built-in preset name used as the fallback base when merging overrides.

    Returns:
        Resolved :class:`Config` instance.
    """
    if isinstance(source, Config):
        return source

    if base not in _PRESET_ALIASES:
        raise ValueError(f"Unknown base preset '{base}'. Available presets: {list_presets()}.")

    base_dict = _load_preset_dict(base)

    if source is None:
        return Config.from_dict(base_dict)

    if isinstance(source, str) and source in _PRESET_ALIASES:
        if source == base:
            return Config.from_dict(base_dict)
        preset_dict = _load_preset_dict(source)
        return Config.from_dict(merge_config_dicts(base_dict, preset_dict))

    file_dict = _load_file_dict(Path(source))
    return Config.from_dict(merge_config_dicts(base_dict, file_dict))


def ensure_config(config: str | Path | Config | None = None) -> Config:
    """Normalize an optional config argument (None, path, preset, or Config) into a Config."""
    return load_config(config)
