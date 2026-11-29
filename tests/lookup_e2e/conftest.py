"""Shared pytest fixtures and strict JSON/CDP/Oracle helpers for `tests/lookup_e2e/`."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pytest

_THIS_DIR = Path(__file__).resolve().parent
if str(_THIS_DIR) not in sys.path:
    sys.path.insert(0, str(_THIS_DIR))

from cdp_harness import ALL_PARAM_KEYS, CDPPage, LocalStaticServer  # noqa: E402
from raw_oracle import RawOracle, haversine_km, haversine_km_vec  # noqa: E402

WORKSPACE_ROOT = _THIS_DIR.parents[1]
FIVE_MIB = 5 * 1024 * 1024  # 5,242,880 bytes


def _reject_non_finite_constant(val: str) -> Any:
    raise ValueError(f"Non-standard non-finite JSON constant encountered: {val}")


def load_json_strict(path: Path) -> Any:
    """Parse JSON file rejecting NaN / Infinity / -Infinity and Git LFS pointers."""
    assert path.exists(), f"Required static asset missing: {path}"
    raw_bytes = path.read_bytes()
    assert not raw_bytes.startswith(
        b"version https://git-lfs.github.com/spec/v1"
    ), f"Git LFS pointer found instead of real asset: {path}"
    return json.loads(raw_bytes.decode("utf-8"), parse_constant=_reject_non_finite_constant)


def load_manifest(lookup_data_dir: Path) -> dict[str, Any]:
    manifest_path = lookup_data_dir / "manifest.json"
    data = load_json_strict(manifest_path)
    assert isinstance(data, dict), "manifest.json must be a JSON object"
    return data


def load_coords(lookup_data_dir: Path, grid_id: str) -> dict[str, Any]:
    coords_path = lookup_data_dir / f"coords_{grid_id}.json"
    data = load_json_strict(coords_path)
    assert isinstance(data, dict), f"coords_{grid_id}.json must be a JSON object"
    return data


def load_tile(lookup_data_dir: Path, grid_id: str, tile_key: str) -> dict[str, Any]:
    tile_path = lookup_data_dir / "tiles" / grid_id / f"{tile_key}.json"
    data = load_json_strict(tile_path)
    assert isinstance(data, dict), f"Tile {tile_path} must be a JSON object"
    return data


def snap_in_json_grid(
    lookup_data_dir: Path, grid_id: str, lat: float, lon: float
) -> dict[str, Any]:
    """Find nearest point in `coords_<grid_id>.json` and load its tile series."""
    coords = load_coords(lookup_data_dir, grid_id)
    lats = np.asarray(coords["lats"], dtype=np.float64)
    lons = np.asarray(coords["lons"], dtype=np.float64)
    dists = haversine_km_vec(lat, lon, lats, lons)
    idx = int(np.argmin(dists))
    tile_key = str(coords["tiles"][idx])
    tile = load_tile(lookup_data_dir, grid_id, tile_key)
    points = tile["points"]
    pt = points[str(idx)]
    return {
        "index": idx,
        "lat": float(lats[idx]),
        "lon": float(lons[idx]),
        "distance_km": float(dists[idx]),
        "tile_key": tile_key,
        "series_map": pt,
    }


@pytest.fixture(scope="session")
def workspace_root() -> Path:
    return WORKSPACE_ROOT


@pytest.fixture(scope="session")
def lookup_data_dir(workspace_root: Path) -> Path:
    return workspace_root / "lookup_data"


@pytest.fixture(scope="session")
def raw_oracle(workspace_root: Path) -> RawOracle:
    return RawOracle(workspace_root)


@pytest.fixture(scope="session")
def http_server(workspace_root: Path):
    srv = LocalStaticServer(workspace_root).start()
    try:
        yield srv
    finally:
        srv.stop()


@pytest.fixture(scope="session")
def chrome_page():
    page = CDPPage()
    try:
        yield page
    finally:
        page.close()


@pytest.fixture()
def baseline_page(chrome_page: CDPPage, http_server: LocalStaticServer):
    """Freshly loaded `index.html` on default tab with clean viewport and error traps."""
    chrome_page.set_viewport(1280, 900)
    chrome_page.open_url(f"{http_server.base_url}/index.html")
    chrome_page.clear_errors()
    yield chrome_page
    chrome_page.assert_no_errors()


@pytest.fixture()
def lookup_page(chrome_page: CDPPage, http_server: LocalStaticServer):
    """Freshly loaded `index.html` switched to `#tab-lookup` with strict error assertion."""
    chrome_page.set_viewport(1280, 900)
    chrome_page.open_url(f"{http_server.base_url}/index.html")
    chrome_page.clear_errors()
    chrome_page.open_lookup_tab()
    yield chrome_page
    chrome_page.assert_no_errors()
