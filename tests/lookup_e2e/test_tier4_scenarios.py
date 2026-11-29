"""Tier 4: Real-world coastal India application scenarios verified in Chrome CDP against raw NetCDF/CSV sources."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from cdp_harness import ALL_PARAM_KEYS, CDPPage
from conftest import FIVE_MIB, load_manifest
from raw_oracle import RawOracle

pytestmark = pytest.mark.tier4


def _ui_tol(value_text: str) -> float:
    m = re.search(r"\.(\d+)", value_text)
    decimals = len(m.group(1)) if m else 0
    return 0.5 * (10.0 ** (-decimals)) + 0.05


def _assert_ui_matches_oracle(
    page: CDPPage,
    oracle: RawOracle,
    param_key: str,
    lat: float,
    lon: float,
    year: int | None = None,
) -> None:
    row = page.get_param_row(param_key)
    ora = oracle.query(param_key, lat, lon)
    expected = ora["mean"] if year is None else ora["by_year"].get(year)
    if expected is None:
        assert row["is_na"], f"{param_key} at ({lat},{lon}) year={year} expected N/A, got {row['value_text']}"
        return
    assert not row["is_na"], f"{param_key} at ({lat},{lon}) year={year} unexpectedly N/A"
    tol = _ui_tol(row["value_text"])
    assert abs(row["numeric_value"] - expected) <= tol, (
        f"{param_key} at ({lat},{lon}) year={year}: UI={row['numeric_value']} vs raw={expected:.6f} (tol={tol})"
    )


def test_t4_01_mumbai_arabian_sea_upwelling_and_warming(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    lat, lon = 18.92, 72.75
    lookup_page.query_lookup(lat, lon, mode="single", year=2025)
    for k in ("thetao", "so", "ph", "nppv", "cmip6_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2025)

    lookup_page.set_year(2020)
    lookup_page.wait_for_lookup_settled()
    for k in ("thetao", "so", "ph", "no3", "po4", "sat_pp", "orca_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2020)

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    for k in ("thetao", "so", "ph", "sat_pp", "en4_temp", "en4_sal", "cmip6_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=None)


def test_t4_02_paradip_bay_of_bengal_river_plume(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    lat, lon = 20.3, 86.8
    lookup_page.query_lookup(lat, lon, mode="single", year=2024)
    so_val = lookup_page.get_param_row("so")["numeric_value"]
    assert so_val < 34.5, f"Expected Bay of Bengal freshwater plume salinity < 34.5, got {so_val}"
    for k in ("thetao", "so", "ph", "nppv", "no3", "po4", "orca_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2024)

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    for k in ALL_PARAM_KEYS:
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=None)


def test_t4_03_kochi_sw_monsoon_productivity(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    lat, lon = 9.93, 76.00
    lookup_page.query_lookup(lat, lon, mode="single", year=2023)
    for k in ("thetao", "ph", "nppv", "sat_pp", "orca_npp", "cmip6_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2023)

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    for k in ("nppv", "sat_pp", "orca_npp", "cmip6_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=None)


def test_t4_04_gulf_of_mannar_coral_reef_stress(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    lat, lon = 9.00, 79.00
    lookup_page.query_lookup(lat, lon, mode="single", year=2025)
    info = lookup_page.get_snap_info()
    assert info["distance_km"] <= 1.0
    for k in ("thetao", "so", "ph"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2025)

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    assert lookup_page.get_param_row("thetao")["numeric_value"] > 27.5
    for k in ("thetao", "ph", "sat_pp", "orca_npp", "en4_temp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=None)


def test_t4_05_sundarbans_estuary_multidecadal(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    lat, lon = 21.50, 88.25
    lookup_page.query_lookup(lat, lon, mode="single", year=1965)
    for k in ("en4_temp", "en4_sal", "cmip6_npp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=1965)
    for na_k in ("thetao", "so", "ph", "nppv", "sat_pp", "orca_npp"):
        assert lookup_page.get_param_row(na_k)["is_na"]

    lookup_page.set_year(2025)
    lookup_page.wait_for_lookup_settled()
    assert lookup_page.get_param_row("so")["numeric_value"] < 25.0
    for k in ("thetao", "so", "ph", "nppv"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=2025)

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    for k in ("thetao", "so", "ph", "nppv", "no3", "en4_temp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, lat, lon, year=None)


def test_t4_06_andaman_boundary_and_delhi_inland_fallback(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    # 1) Port Blair (92.73 E > 90 E eastern boundary)
    pb_lat, pb_lon = 11.62, 92.73
    ora_pb = raw_oracle.query("thetao", pb_lat, pb_lon)
    lookup_page.query_lookup(pb_lat, pb_lon, mode="mean")
    info_pb = lookup_page.get_snap_info()
    assert abs(info_pb["snapped_lon"] - 90.0) <= 0.1
    assert abs(info_pb["distance_km"] - ora_pb["distance_km"]) <= 0.5
    assert lookup_page.get_map_canvas_stats()["distinctColors"] > 2
    for k in ("thetao", "ph", "en4_temp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, pb_lat, pb_lon, year=None)

    # 2) New Delhi inland fallback
    dl_lat, dl_lon = 28.6139, 77.2090
    ora_dl = raw_oracle.query("thetao", dl_lat, dl_lon)
    lookup_page.query_lookup(dl_lat, dl_lon, mode="mean")
    info_dl = lookup_page.get_snap_info()
    assert abs(info_dl["snapped_lat"] - ora_dl["snapped_lat"]) <= 0.1
    assert abs(info_dl["snapped_lon"] - ora_dl["snapped_lon"]) <= 0.1
    assert abs(info_dl["distance_km"] - ora_dl["distance_km"]) <= 0.5
    for k in ("thetao", "ph", "en4_temp"):
        _assert_ui_matches_oracle(lookup_page, raw_oracle, k, dl_lat, dl_lon, year=None)


def test_t4_07_static_repo_limits_and_multi_tab_integrity(
    workspace_root: Path, lookup_data_dir: Path, lookup_page: CDPPage
) -> None:
    manifest = load_manifest(lookup_data_dir)
    assert set(manifest["grids"].keys()) == {
        "phy_0083",
        "bgc_025",
        "sat_0042",
        "orca_0167",
        "en4_100",
        "cmip6_100",
    }
    total_bytes = 0
    for fpath in lookup_data_dir.rglob("*"):
        if fpath.is_file():
            size = fpath.stat().st_size
            assert 0 < size < FIVE_MIB
            total_bytes += size
            assert not fpath.read_bytes().startswith(b"version https://git-lfs.github.com/spec/v1")
    assert total_bytes < 250 * 1024 * 1024, (
        f"Total lookup_data/ payload {total_bytes} bytes exceeds 250 MiB GitHub Pages limit"
    )

    assert (workspace_root / "lookup_engine.js").exists()
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    assert not lookup_page.get_param_row("thetao")["is_na"]

    for tab in ("trends", "stations", "tables", "methods", "lookup"):
        lookup_page.click_tab(tab)
    lookup_page.assert_no_errors()
