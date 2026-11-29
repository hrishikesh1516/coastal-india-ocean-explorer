"""Tier 1: Per-feature coverage tests (55 tests: 5 per feature F1-F11)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from cdp_harness import ALL_PARAM_KEYS, CDPPage
from conftest import (
    FIVE_MIB,
    load_coords,
    load_json_strict,
    load_manifest,
    load_tile,
    snap_in_json_grid,
)
from raw_oracle import RawOracle, haversine_km

pytestmark = pytest.mark.tier1


# ---------------------------------------------------------------------------
# F1: CMEMS High-Res Physics (thetao, so, 1993-2025)
# ---------------------------------------------------------------------------
def test_t1_f1_01_manifest_phy_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["phy_0083"]
    assert 46755 <= grid["point_count"] <= 46763
    assert math.isclose(grid["resolution_deg"], 1.0 / 12.0, abs_tol=1e-3)

    params = {p["key"]: p for p in manifest["parameters"]}
    for key, unit in (("thetao", "°C"), ("so", "PSU")):
        p = params[key]
        assert p["grid_id"] == "phy_0083"
        assert p["start_year"] == 1993
        assert p["end_year"] == 2025
        assert p["years"] == list(range(1993, 2026))
        assert unit.lower() in p["unit"].lower()
        assert "cmems" in p["source"].lower() or "copernicus" in p["source"].lower()


def test_t1_f1_02_coords_phy_ocean_count(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "phy_0083")
    lats = np.asarray(coords["lats"], dtype=np.float64)
    lons = np.asarray(coords["lons"], dtype=np.float64)
    tiles = coords["tiles"]
    assert 46755 <= len(lats) <= 46763
    assert len(lons) == len(lats) == len(tiles)
    assert np.all((lats >= 5.0 - 1e-4) & (lats <= 25.0 + 1e-4))
    assert np.all((lons >= 65.0 - 1e-4) & (lons <= 90.0 + 1e-4))
    sample_tile = load_tile(lookup_data_dir, "phy_0083", str(tiles[0]))
    assert "points" in sample_tile and str(0) in sample_tile["points"]


def test_t1_f1_03_single_year_2025_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2025)
    t_row = lookup_page.get_param_row("thetao")
    s_row = lookup_page.get_param_row("so")
    assert not t_row["is_na"] and 20.0 <= t_row["numeric_value"] <= 34.0
    assert not s_row["is_na"] and 28.0 <= s_row["numeric_value"] <= 38.0
    assert "1993" in t_row["span"] and "2025" in t_row["span"]
    assert len(t_row["source"]) > 3


def test_t1_f1_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    t_row = lookup_page.get_param_row("thetao")
    s_row = lookup_page.get_param_row("so")
    assert not t_row["is_na"] and 20.0 <= t_row["numeric_value"] <= 34.0
    assert not s_row["is_na"] and 28.0 <= s_row["numeric_value"] <= 38.0
    assert "1993" in t_row["span"] and "2025" in t_row["span"]


def test_t1_f1_05_voronoi_2024_2025_alignment(
    lookup_data_dir: Path, raw_oracle: RawOracle
) -> None:
    manifest = load_manifest(lookup_data_dir)
    params = {p["key"]: p for p in manifest["parameters"]}
    pt = snap_in_json_grid(lookup_data_dir, "phy_0083", 18.92, 72.75)

    for key in ("thetao", "so"):
        years = params[key]["years"]
        series = pt["series_map"][key]
        ora = raw_oracle.query(key, 18.92, 72.75)
        assert abs(pt["lat"] - ora["snapped_lat"]) < 0.01
        assert abs(pt["lon"] - ora["snapped_lon"]) < 0.01
        for yr in (2024, 2025):
            idx = years.index(yr)
            assert series[idx] is not None
            assert abs(float(series[idx]) - ora["by_year"][yr]) <= 0.0051


# ---------------------------------------------------------------------------
# F2: CMEMS Biogeochemistry (ph, nppv, no3, po4)
# ---------------------------------------------------------------------------
def test_t1_f2_01_manifest_bgc_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["bgc_025"]
    assert grid["point_count"] == 5254
    assert math.isclose(grid["resolution_deg"], 0.25, abs_tol=1e-4)

    params = {p["key"]: p for p in manifest["parameters"]}
    assert params["ph"]["start_year"] == 1993 and params["ph"]["end_year"] == 2025
    assert params["nppv"]["start_year"] == 1993 and params["nppv"]["end_year"] == 2025
    assert params["no3"]["start_year"] == 2010 and params["no3"]["end_year"] == 2024
    assert params["po4"]["start_year"] == 2010 and params["po4"]["end_year"] == 2024
    assert "biotic-abiotic" in (params["no3"]["source"] + params["no3"].get("caveat", "")).lower()


def test_t1_f2_02_coords_bgc_count(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "bgc_025")
    assert len(coords["lats"]) == 5254
    assert len(coords["lons"]) == 5254
    tile = load_tile(lookup_data_dir, "bgc_025", str(coords["tiles"][0]))
    assert str(0) in tile["points"]


def test_t1_f2_03_single_year_2024_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2024)
    ph = lookup_page.get_param_row("ph")
    nppv = lookup_page.get_param_row("nppv")
    no3 = lookup_page.get_param_row("no3")
    po4 = lookup_page.get_param_row("po4")
    assert not ph["is_na"] and 7.7 <= ph["numeric_value"] <= 8.3
    assert not nppv["is_na"] and nppv["numeric_value"] > 0.0
    assert not no3["is_na"] and no3["numeric_value"] >= 0.0
    assert not po4["is_na"] and po4["numeric_value"] >= 0.0


def test_t1_f2_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    for key, s_yr, e_yr in (
        ("ph", "1993", "2025"),
        ("nppv", "1993", "2025"),
        ("no3", "2010", "2024"),
        ("po4", "2010", "2024"),
    ):
        row = lookup_page.get_param_row(key)
        assert not row["is_na"] and row["numeric_value"] is not None
        assert s_yr in row["span"] and e_yr in row["span"]


def test_t1_f2_05_nppv_1993_2025_continuity(
    lookup_data_dir: Path, raw_oracle: RawOracle
) -> None:
    manifest = load_manifest(lookup_data_dir)
    nppv_meta = {p["key"]: p for p in manifest["parameters"]}["nppv"]
    assert len(nppv_meta["years"]) == 33
    pt = snap_in_json_grid(lookup_data_dir, "bgc_025", 15.0, 72.0)
    ora = raw_oracle.query("nppv", 15.0, 72.0)
    for yr in (1993, 2020, 2023, 2024, 2025):
        idx = nppv_meta["years"].index(yr)
        val = pt["series_map"]["nppv"][idx]
        assert val is not None
        assert abs(float(val) - ora["by_year"][yr]) <= 0.0051


# ---------------------------------------------------------------------------
# F3: CMEMS 4 km Satellite NPP (sat_pp, 1998-2023)
# ---------------------------------------------------------------------------
def test_t1_f3_01_manifest_sat_pp_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["sat_0042"]
    assert grid["point_count"] == 185081
    assert math.isclose(grid["resolution_deg"], 1.0 / 24.0, abs_tol=1e-3)
    sat = {p["key"]: p for p in manifest["parameters"]}["sat_pp"]
    assert sat["grid_id"] == "sat_0042"
    assert sat["years"] == list(range(1998, 2024))
    assert sat["start_year"] == 1998 and sat["end_year"] == 2023


def test_t1_f3_02_coords_sat_185081(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "sat_0042")
    lats = np.asarray(coords["lats"], dtype=np.float64)
    lons = np.asarray(coords["lons"], dtype=np.float64)
    assert len(lats) == 185081
    assert np.all((lats >= 5.0) & (lats <= 25.0))
    assert np.all((lons >= 65.0) & (lons <= 90.0))


def test_t1_f3_03_single_year_2020_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2020)
    row = lookup_page.get_param_row("sat_pp")
    assert not row["is_na"] and row["numeric_value"] > 100.0
    assert "1998" in row["span"] and "2023" in row["span"]


def test_t1_f3_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="mean")
    row = lookup_page.get_param_row("sat_pp")
    assert not row["is_na"] and row["numeric_value"] > 100.0
    assert "1998" in row["span"] and "2023" in row["span"]


def test_t1_f3_05_high_res_snap_precision(lookup_data_dir: Path) -> None:
    pt = snap_in_json_grid(lookup_data_dir, "sat_0042", 18.92, 72.75)
    assert pt["distance_km"] <= 3.5


# ---------------------------------------------------------------------------
# F4: OSU CAFE VIIRS Satellite NPP (orca_npp, 2012-2024)
# ---------------------------------------------------------------------------
def test_t1_f4_01_manifest_orca_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["orca_0167"]
    assert grid["point_count"] == 11814
    orca = {p["key"]: p for p in manifest["parameters"]}["orca_npp"]
    assert orca["grid_id"] == "orca_0167"
    assert orca["years"] == list(range(2012, 2025))
    assert orca["start_year"] == 2012 and orca["end_year"] == 2024
    combined_meta = (orca["source"] + " " + orca.get("caveat", "")).lower()
    assert "q1" in combined_meta or "2024" in combined_meta


def test_t1_f4_02_coords_orca_11814(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "orca_0167")
    assert len(coords["lats"]) == 11814
    tile = load_tile(lookup_data_dir, "orca_0167", str(coords["tiles"][0]))
    assert str(0) in tile["points"]


def test_t1_f4_03_single_year_2023_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2023)
    row = lookup_page.get_param_row("orca_npp")
    assert not row["is_na"] and row["numeric_value"] > 0.0
    assert "2012" in row["span"] and "2024" in row["span"]


def test_t1_f4_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="mean")
    row = lookup_page.get_param_row("orca_npp")
    assert not row["is_na"] and row["numeric_value"] > 0.0
    assert "2012" in row["span"] and "2024" in row["span"]


def test_t1_f4_05_orca_tile_non_empty_values(
    lookup_data_dir: Path, raw_oracle: RawOracle
) -> None:
    pt = snap_in_json_grid(lookup_data_dir, "orca_0167", 9.93, 76.00)
    ora = raw_oracle.query("orca_npp", 9.93, 76.00)
    vals = [v for v in pt["series_map"]["orca_npp"] if v is not None]
    assert len(vals) == 13
    assert all(10.0 <= v <= 10000.0 for v in vals)
    assert abs(float(np.mean(vals)) - ora["mean"]) <= 0.051


# ---------------------------------------------------------------------------
# F5: Historical EN4 Physics (en4_temp, en4_sal, 1900-2021)
# ---------------------------------------------------------------------------
def test_t1_f5_01_manifest_en4_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["en4_100"]
    assert grid["point_count"] == 390
    assert math.isclose(grid["resolution_deg"], 1.0, abs_tol=1e-4)
    params = {p["key"]: p for p in manifest["parameters"]}
    assert params["en4_temp"]["years"] == list(range(1900, 2022))
    assert params["en4_sal"]["years"] == list(range(1900, 2022))
    assert "°C" in params["en4_temp"]["unit"]


def test_t1_f5_02_coords_en4_390(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "en4_100")
    lats = np.asarray(coords["lats"], dtype=np.float64)
    lons = np.asarray(coords["lons"], dtype=np.float64)
    assert len(lats) == 390
    assert np.allclose(lats, np.round(lats))
    assert np.allclose(lons, np.round(lons))


def test_t1_f5_03_single_year_1965_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1965)
    temp = lookup_page.get_param_row("en4_temp")
    sal = lookup_page.get_param_row("en4_sal")
    assert not temp["is_na"] and 20.0 <= temp["numeric_value"] <= 34.0
    assert not sal["is_na"] and 28.0 <= sal["numeric_value"] <= 38.0


def test_t1_f5_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    temp = lookup_page.get_param_row("en4_temp")
    sal = lookup_page.get_param_row("en4_sal")
    assert not temp["is_na"] and 20.0 <= temp["numeric_value"] <= 34.0
    assert not sal["is_na"] and 28.0 <= sal["numeric_value"] <= 38.0
    assert "1900" in temp["span"] and "2021" in temp["span"]


def test_t1_f5_05_kelvin_to_celsius_oracle(
    lookup_data_dir: Path, raw_oracle: RawOracle
) -> None:
    manifest = load_manifest(lookup_data_dir)
    en4_years = {p["key"]: p for p in manifest["parameters"]}["en4_temp"]["years"]
    pt = snap_in_json_grid(lookup_data_dir, "en4_100", 15.0, 72.0)
    ora = raw_oracle.query("en4_temp", 15.0, 72.0)
    for yr in (1900, 1965, 2020, 2021):
        val = pt["series_map"]["en4_temp"][en4_years.index(yr)]
        assert val is not None
        assert abs(float(val) - ora["by_year"][yr]) <= 0.0051


# ---------------------------------------------------------------------------
# F6: CMIP6 Ensemble NPP (cmip6_npp, 1950-2025)
# ---------------------------------------------------------------------------
def test_t1_f6_01_manifest_cmip6_schema(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    grid = manifest["grids"]["cmip6_100"]
    assert grid["point_count"] == 351
    p = {p["key"]: p for p in manifest["parameters"]}["cmip6_npp"]
    assert p["start_year"] == 1950 and p["end_year"] == 2025
    combined = (p["source"] + " " + p.get("caveat", "")).lower()
    assert "2010" in combined or "2014" in combined or "gap" in combined


def test_t1_f6_02_coords_cmip6_351(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "cmip6_100")
    assert len(coords["lats"]) == 351


def test_t1_f6_03_single_year_1950_2025_ui(lookup_page: CDPPage) -> None:
    for yr in (1950, 2025):
        lookup_page.query_lookup(18.92, 72.75, mode="single", year=yr)
        row = lookup_page.get_param_row("cmip6_npp")
        assert not row["is_na"] and row["numeric_value"] > 0.0


def test_t1_f6_04_complete_mean_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    row = lookup_page.get_param_row("cmip6_npp")
    assert not row["is_na"] and row["numeric_value"] > 0.0
    assert "1950" in row["span"] and "2025" in row["span"]


def test_t1_f6_05_intpp_x10_voronoi_oracle(
    lookup_data_dir: Path, raw_oracle: RawOracle
) -> None:
    manifest = load_manifest(lookup_data_dir)
    years = {p["key"]: p for p in manifest["parameters"]}["cmip6_npp"]["years"]
    pt = snap_in_json_grid(lookup_data_dir, "cmip6_100", 15.0, 72.0)
    ora = raw_oracle.query("cmip6_npp", 15.0, 72.0)
    for yr in (1950, 1985, 2020, 2025):
        val = pt["series_map"]["cmip6_npp"][years.index(yr)]
        assert val is not None
        assert abs(float(val) - ora["by_year"][yr]) <= 5e-4


# ---------------------------------------------------------------------------
# F7: Static Spatial-Tiled Packaging & Size Limits
# ---------------------------------------------------------------------------
def test_t1_f7_01_manifest_complete_structure(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    assert manifest["region"]["lat_min"] == 5.0 and manifest["region"]["lat_max"] == 25.0
    assert manifest["region"]["lon_min"] == 65.0 and manifest["region"]["lon_max"] == 90.0
    assert manifest["tile_deg"] == 2.5
    assert manifest["primary_grid"] == "phy_0083"
    assert manifest["all_years"] == list(range(1900, 2026))
    assert set(manifest["grids"].keys()) == {
        "phy_0083",
        "bgc_025",
        "sat_0042",
        "orca_0167",
        "en4_100",
        "cmip6_100",
    }
    param_keys = {p["key"] for p in manifest["parameters"]}
    assert param_keys == set(ALL_PARAM_KEYS)
    assert len(manifest.get("presets", [])) >= 3


def test_t1_f7_02_all_files_under_5mb(lookup_data_dir: Path) -> None:
    assert lookup_data_dir.is_dir(), f"Missing {lookup_data_dir}"
    files = [p for p in lookup_data_dir.rglob("*") if p.is_file()]
    assert len(files) >= 10
    total_bytes = 0
    for fpath in files:
        size = fpath.stat().st_size
        assert 0 < size < FIVE_MIB, f"Asset {fpath} violates < 5 MiB limit: {size} bytes"
        total_bytes += size
    assert total_bytes < 250 * 1024 * 1024, (
        f"Total lookup_data/ payload {total_bytes} bytes exceeds 250 MiB GitHub Pages limit"
    )


def test_t1_f7_03_zero_git_lfs_pointers(
    workspace_root: Path, lookup_data_dir: Path
) -> None:
    targets = [workspace_root / "index.html", workspace_root / "lookup_engine.js"]
    targets.extend(p for p in lookup_data_dir.rglob("*") if p.is_file())
    for fpath in targets:
        assert fpath.exists(), f"Missing static asset: {fpath}"
        head = fpath.read_bytes()[:64]
        assert not head.startswith(
            b"version https://git-lfs.github.com/spec/v1"
        ), f"Git LFS pointer detected in {fpath}"


def test_t1_f7_04_strict_json_no_nan(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    for grid_id in manifest["grids"]:
        coords = load_coords(lookup_data_dir, grid_id)
        seen_tiles = list(dict.fromkeys(coords["tiles"]))[:5]
        for tk in seen_tiles:
            tile = load_tile(lookup_data_dir, grid_id, str(tk))
            assert tile["grid_id"] == grid_id


def test_t1_f7_05_browser_lazy_tile_fetch(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    fetched = lookup_page.eval(
        "performance.getEntriesByType('resource').map(e => e.name).filter(n => n.includes('lookup_data/'))"
    )
    assert any("manifest.json" in u for u in fetched)
    tile_fetches = [u for u in fetched if "/tiles/" in u]
    assert 1 <= len(tile_fetches) < 20, f"Expected lazy tile fetch (<20 tiles), got {len(tile_fetches)}"


# ---------------------------------------------------------------------------
# F8: Coordinate Input, Validation & Coastal Presets
# ---------------------------------------------------------------------------
def test_t1_f8_01_valid_decimal_lookup(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    assert lookup_page.get_error_text() == ""
    rows = lookup_page.get_all_param_rows()
    assert set(rows.keys()) == set(ALL_PARAM_KEYS)


def test_t1_f8_02_preset_triggers_lookup(lookup_page: CDPPage) -> None:
    lookup_page.select_preset(index=0)
    assert lookup_page.get_error_text() == ""
    rows = lookup_page.get_all_param_rows()
    assert not rows["thetao"]["is_na"]


def test_t1_f8_03_whitespace_trimmed_coords(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup("  18.92  ", "  72.75  ", mode="mean")
    assert lookup_page.get_error_text() == ""
    rows = lookup_page.get_all_param_rows()
    assert not rows["thetao"]["is_na"]


def test_t1_f8_04_keyboard_or_submit_clean(lookup_page: CDPPage) -> None:
    lookup_page.set_mode("single")
    lookup_page.set_year(2020)
    lookup_page.set_coords("15.0", "72.0")
    lookup_page.eval(
        """(() => {
            const lon = document.querySelector('[data-testid="lookup-lon"]') || document.getElementById('lookupLon');
            lon.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
            const form = lon.closest('form');
            if (form) form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
        })()"""
    )
    lookup_page.submit_lookup()
    lookup_page.wait_for(
        """(() => {
            const ec = document.querySelector('[data-testid="lookup-entered-coords"]');
            return ec && /15(\\.0+)?/.test(ec.textContent || '') && /72(\\.0+)?/.test(ec.textContent || '');
        })()""",
        timeout=8.0,
    )
    lookup_page.wait_for_lookup_settled()
    assert lookup_page.get_error_text() == ""
    info = lookup_page.get_snap_info()
    assert info["entered_lat"] is not None and abs(info["entered_lat"] - 15.0) < 0.02
    assert info["entered_lon"] is not None and abs(info["entered_lon"] - 72.0) < 0.02
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t1_f8_05_js_validateCoords_api(lookup_page: CDPPage) -> None:
    ok_res = lookup_page.eval("window.CoastalLookup.validateCoords(18.92, 72.75)")
    assert ok_res["ok"] is True
    assert abs(ok_res["lat"] - 18.92) < 1e-9
    assert abs(ok_res["lon"] - 72.75) < 1e-9

    bad_res = lookup_page.eval("window.CoastalLookup.validateCoords('abc', 72.75)")
    assert bad_res["ok"] is False
    assert isinstance(bad_res["error"], str) and len(bad_res["error"]) > 0


# ---------------------------------------------------------------------------
# F9: Nearest-Valid-Ocean Fallback & Haversine Snapping
# ---------------------------------------------------------------------------
def test_t1_f9_01_haversine_oracle_match(lookup_page: CDPPage) -> None:
    pairs = [
        (18.92, 72.75, 28.6139, 77.2090),
        (5.0, 65.0, 25.0, 90.0),
        (9.93, 76.0, 9.916667, 76.0),
    ]
    for a1, o1, a2, o2 in pairs:
        js_d = lookup_page.eval(f"window.CoastalLookup.haversineKm({a1}, {o1}, {a2}, {o2})")
        py_d = haversine_km(a1, o1, a2, o2)
        assert abs(float(js_d) - py_d) < 1e-4


def test_t1_f9_02_snapped_coords_and_distance_ui(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["entered"] != "" and info["snapped"] != ""
    assert info["distance_km"] is not None and info["distance_km"] < 1.0
    assert "snap" in info["match_type"].lower() or "exact" in info["match_type"].lower()


def test_t1_f9_03_inland_delhi_fallback(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(28.6139, 77.2090, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["distance_km"] is not None and info["distance_km"] > 600.0
    assert 5.0 <= info["snapped_lat"] <= 25.0
    assert 65.0 <= info["snapped_lon"] <= 90.0
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t1_f9_04_far_out_of_bounds_fallback(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(0.0, 0.0, mode="mean")
    info = lookup_page.get_snap_info()
    assert 5.0 <= info["snapped_lat"] <= 25.0
    assert 65.0 <= info["snapped_lon"] <= 90.0
    assert info["distance_km"] > 7000.0
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t1_f9_05_independent_per_grid_snap(lookup_page: CDPPage) -> None:
    res = lookup_page.eval(
        """(async () => {
            const phy = await fetch('lookup_data/coords_phy_0083.json').then(r => r.json());
            const en4 = await fetch('lookup_data/coords_en4_100.json').then(r => r.json());
            return {
                phy: window.CoastalLookup.findNearestIndex(18.92, 72.75, phy),
                en4: window.CoastalLookup.findNearestIndex(18.92, 72.75, en4)
            };
        })()"""
    )
    assert res["phy"]["distanceKm"] <= 10.0
    assert res["en4"]["distanceKm"] <= 80.0


# ---------------------------------------------------------------------------
# F10: Single-Year & Complete Time-Range Mean Modes
# ---------------------------------------------------------------------------
def test_t1_f10_01_single_year_mode_display(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.0, mode="single", year=2020)
    rows = lookup_page.get_all_param_rows()
    for key in ALL_PARAM_KEYS:
        assert not rows[key]["is_na"]
        assert rows[key]["unit"] != ""
        assert rows[key]["span"] != ""
        assert rows[key]["source"] != ""


def test_t1_f10_02_complete_mean_mode_display(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.0, mode="mean")
    rows = lookup_page.get_all_param_rows()
    for key in ALL_PARAM_KEYS:
        assert not rows[key]["is_na"]
        assert rows[key]["numeric_value"] is not None
        assert rows[key]["span"] != ""


def test_t1_f10_03_mode_switch_preserves_coords(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2020)
    snap_single = lookup_page.get_snap_info()
    thetao_single = lookup_page.get_param_row("thetao")["numeric_value"]

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    snap_mean = lookup_page.get_snap_info()
    thetao_mean = lookup_page.get_param_row("thetao")["numeric_value"]

    assert snap_single["snapped_lat"] == pytest.approx(snap_mean["snapped_lat"], abs=1e-4)
    assert snap_single["snapped_lon"] == pytest.approx(snap_mean["snapped_lon"], abs=1e-4)
    assert thetao_single != thetao_mean


def test_t1_f10_04_year_change_updates_values(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.0, mode="single", year=2020)
    t2020 = lookup_page.get_param_row("thetao")["numeric_value"]
    lookup_page.set_year(2015)
    lookup_page.wait_for_lookup_settled()
    t2015 = lookup_page.get_param_row("thetao")["numeric_value"]
    assert abs(t2020 - t2015) > 0.01


def test_t1_f10_05_js_mean_and_single_api(lookup_page: CDPPage) -> None:
    res = lookup_page.eval(
        """(() => {
            const m = window.CoastalLookup.computeCompleteRangeMean([10, null, 20, 30], [2020, 2021, 2022, 2023]);
            const sOk = window.CoastalLookup.getSingleYearValue([10, null, 20, 30], [2020, 2021, 2022, 2023], 2022);
            const sNa = window.CoastalLookup.getSingleYearValue([10, null, 20, 30], [2020, 2021, 2022, 2023], 2021);
            return { m, sOk, sNa };
        })()"""
    )
    assert res["m"]["mean"] == pytest.approx(20.0, abs=1e-9)
    assert res["m"]["validCount"] == 3
    assert res["m"]["totalYears"] == 4
    assert res["sOk"]["available"] is True and res["sOk"]["value"] == 20
    assert res["sNa"]["available"] is False


# ---------------------------------------------------------------------------
# F11: Interactive Map & Tabbed Site Integration
# ---------------------------------------------------------------------------
def test_t1_f11_01_lookup_tab_activates(baseline_page: CDPPage) -> None:
    baseline_page.open_lookup_tab()
    active = baseline_page.eval(
        "document.getElementById('tab-lookup').classList.contains('active')"
    )
    assert active is True


def test_t1_f11_02_map_canvas_non_blank(lookup_page: CDPPage) -> None:
    stats = lookup_page.get_map_canvas_stats()
    assert stats["cssWidth"] >= 300 and stats["cssHeight"] >= 250
    assert stats["distinctColors"] > 2


def test_t1_f11_03_map_markers_update_on_query(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.0, mode="mean")
    before = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.query_lookup(28.6139, 77.2090, mode="mean")
    after = lookup_page.get_map_canvas_stats()["hash"]
    assert before != after


def test_t1_f11_04_map_zoom_and_reset(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    before_hash = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.wheel_map(-240.0)
    zoomed_hash = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.reset_map()
    reset_hash = lookup_page.get_map_canvas_stats()["hash"]
    assert zoomed_hash != before_hash
    assert reset_hash != zoomed_hash
    assert reset_hash == before_hash
    # Verify reset restored state cleanly with non-blank canvas
    assert lookup_page.get_map_canvas_stats()["distinctColors"] > 2


def test_t1_f11_05_existing_4_tabs_non_regression(lookup_page: CDPPage) -> None:
    assert lookup_page.eval("window.OCEAN_DATA.params.length") == 12
    lookup_page.click_tab("trends")
    assert "°C" in lookup_page.eval("document.getElementById('kpiWest').textContent")
    assert lookup_page.eval("document.getElementById('mainCanvas').width") > 0

    lookup_page.click_tab("stations")
    assert lookup_page.eval("document.getElementById('stationMapCanvas').width") > 0

    lookup_page.click_tab("tables")
    assert lookup_page.eval("document.querySelectorAll('#fullBody tr').length") == 76

    lookup_page.click_tab("methods")
    assert lookup_page.eval("document.getElementById('tab-methods').classList.contains('active')") is True
