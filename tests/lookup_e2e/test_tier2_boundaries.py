"""Tier 2: Boundary, edge-case, and error-handling tests (55 tests: 5 per feature F1-F11)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cdp_harness import ALL_PARAM_KEYS, CDPPage
from conftest import (
    FIVE_MIB,
    load_coords,
    load_manifest,
    load_tile,
    snap_in_json_grid,
)
from raw_oracle import RawOracle, haversine_km_vec

pytestmark = pytest.mark.tier2


# ---------------------------------------------------------------------------
# F1 Boundaries: CMEMS Physics (1993-2025)
# ---------------------------------------------------------------------------
def test_t2_f1_01_phy_start_1993_and_1992_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1993)
    t93 = lookup_page.get_param_row("thetao")
    s93 = lookup_page.get_param_row("so")
    assert not t93["is_na"] and 20.0 <= t93["numeric_value"] <= 34.0
    assert not s93["is_na"] and 28.0 <= s93["numeric_value"] <= 38.0

    lookup_page.set_year(1992)
    lookup_page.wait_for_lookup_settled()
    t92 = lookup_page.get_param_row("thetao")
    s92 = lookup_page.get_param_row("so")
    assert t92["is_na"] and "1993" in t92["span"]
    assert s92["is_na"] and "1993" in s92["span"]


def test_t2_f1_02_phy_end_2025_distinct_from_2023(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    years = {p["key"]: p for p in manifest["parameters"]}["thetao"]["years"]
    i23, i25 = years.index(2023), years.index(2025)
    diffs = []
    for lat, lon in ((18.92, 72.75), (9.93, 76.00), (20.25, 86.75)):
        pt = snap_in_json_grid(lookup_data_dir, "phy_0083", lat, lon)
        v23 = pt["series_map"]["thetao"][i23]
        v25 = pt["series_map"]["thetao"][i25]
        assert v23 is not None and v25 is not None
        diffs.append(abs(float(v25) - float(v23)))
    assert any(d > 0.01 for d in diffs), f"2025 thetao appears cloned from 2023: {diffs}"


def test_t2_f1_03_phy_exact_grid_hit(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.5, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["distance_km"] is not None and info["distance_km"] < 0.05
    assert "exact" in info["match_type"].lower()


def test_t2_f1_04_phy_between_cells_midpoint(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.5416, 72.5416, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["distance_km"] is not None and 0.5 < info["distance_km"] <= 6.6
    assert "snap" in info["match_type"].lower()


def test_t2_f1_05_phy_inland_points_excluded(
    lookup_data_dir: Path, lookup_page: CDPPage
) -> None:
    coords = load_coords(lookup_data_dir, "phy_0083")
    lats = np.asarray(coords["lats"], dtype=np.float64)
    lons = np.asarray(coords["lons"], dtype=np.float64)
    for city_lat, city_lon in ((21.1458, 79.0882), (23.2599, 77.4126)):
        min_d = float(np.min(haversine_km_vec(city_lat, city_lon, lats, lons)))
        assert min_d > 100.0
        lookup_page.query_lookup(city_lat, city_lon, mode="mean")
        info = lookup_page.get_snap_info()
        assert info["distance_km"] > 100.0


# ---------------------------------------------------------------------------
# F2 Boundaries: CMEMS BGC (ph, nppv, no3, po4)
# ---------------------------------------------------------------------------
def test_t2_f2_01_bgc_2025_no3_po4_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2025)
    assert not lookup_page.get_param_row("ph")["is_na"]
    nppv = lookup_page.get_param_row("nppv")
    assert not nppv["is_na"] and nppv["numeric_value"] > 0.0
    assert lookup_page.get_param_row("no3")["is_na"]
    assert lookup_page.get_param_row("po4")["is_na"]
    assert "2010" in lookup_page.get_param_row("no3")["span"]


def test_t2_f2_02_bgc_2009_no3_po4_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2009)
    assert not lookup_page.get_param_row("ph")["is_na"]
    assert not lookup_page.get_param_row("nppv")["is_na"]
    assert lookup_page.get_param_row("no3")["is_na"]
    assert lookup_page.get_param_row("po4")["is_na"]


def test_t2_f2_03_bgc_1965_all_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1965)
    for k in ("ph", "nppv", "no3", "po4"):
        row = lookup_page.get_param_row(k)
        assert row["is_na"]
        assert row["span"] != ""


def test_t2_f2_04_bgc_no3_po4_15yr_divisor(
    lookup_data_dir: Path, lookup_page: CDPPage
) -> None:
    pt = snap_in_json_grid(lookup_data_dir, "bgc_025", 20.25, 86.75)
    no3_vals = [v for v in pt["series_map"]["no3"] if v is not None]
    assert 1 <= len(no3_vals) <= 15
    expected_mean = float(np.mean(no3_vals))

    lookup_page.query_lookup(20.25, 86.75, mode="mean")
    ui_no3 = lookup_page.get_param_row("no3")["numeric_value"]
    assert abs(ui_no3 - expected_mean) <= 0.02
    assert abs(ui_no3 - (sum(no3_vals) / 126.0)) > 0.5


def test_t2_f2_05_bgc_near_coast_mask_boundary(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(21.50, 88.25, mode="mean")
    for k in ("ph", "nppv", "no3", "po4"):
        row = lookup_page.get_param_row(k)
        assert not row["is_na"] and row["numeric_value"] is not None


# ---------------------------------------------------------------------------
# F3 Boundaries: CMEMS 4 km Satellite NPP (1998-2023)
# ---------------------------------------------------------------------------
def test_t2_f3_01_sat_1997_na_1998_valid(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=1997)
    r97 = lookup_page.get_param_row("sat_pp")
    assert r97["is_na"] and "1998" in r97["span"]

    lookup_page.set_year(1998)
    lookup_page.wait_for_lookup_settled()
    r98 = lookup_page.get_param_row("sat_pp")
    assert not r98["is_na"] and r98["numeric_value"] > 50.0


def test_t2_f3_02_sat_2024_2025_na_2023_valid(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2023)
    assert not lookup_page.get_param_row("sat_pp")["is_na"]
    for yr in (2024, 2025):
        lookup_page.set_year(yr)
        lookup_page.wait_for_lookup_settled()
        row = lookup_page.get_param_row("sat_pp")
        assert row["is_na"] and "1998" in row["span"] and "2023" in row["span"]


def test_t2_f3_03_sat_half_cell_center_offset(lookup_data_dir: Path) -> None:
    pt = snap_in_json_grid(lookup_data_dir, "sat_0042", 10.0, 76.0)
    assert 2.0 <= pt["distance_km"] <= 4.0


def test_t2_f3_04_sat_partial_null_cloud_mean(lookup_page: CDPPage) -> None:
    res = lookup_page.eval(
        "window.CoastalLookup.computeCompleteRangeMean([500, null, 700, 900], [1998, 1999, 2000, 2001])"
    )
    assert res["mean"] == pytest.approx(700.0, abs=1e-9)
    assert res["validCount"] == 3


def test_t2_f3_05_sat_tiles_under_5mb(lookup_data_dir: Path) -> None:
    coords_file = lookup_data_dir / "coords_sat_0042.json"
    assert coords_file.stat().st_size < FIVE_MIB
    sat_tiles = list((lookup_data_dir / "tiles" / "sat_0042").glob("*.json"))
    assert len(sat_tiles) >= 10
    for p in sat_tiles:
        assert p.stat().st_size < FIVE_MIB


# ---------------------------------------------------------------------------
# F4 Boundaries: OSU CAFE VIIRS NPP (2012-2024)
# ---------------------------------------------------------------------------
def test_t2_f4_01_orca_2011_and_2025_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2011)
    assert lookup_page.get_param_row("orca_npp")["is_na"]
    lookup_page.set_year(2025)
    lookup_page.wait_for_lookup_settled()
    r25 = lookup_page.get_param_row("orca_npp")
    assert r25["is_na"] and "2012" in r25["span"] and "2024" in r25["span"]


def test_t2_f4_02_orca_2024_q1_caveat(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2024)
    row = lookup_page.get_param_row("orca_npp")
    assert not row["is_na"] and row["numeric_value"] > 0.0
    assert "q1" in row["raw_text"].lower() or "2024" in row["source"].lower()


def test_t2_f4_03_orca_partial_null_divisor(
    lookup_data_dir: Path, lookup_page: CDPPage
) -> None:
    # Paradip's snapped orca_0167 cell is missing 2024 Q1 (12 valid years out of 13)
    pt = snap_in_json_grid(lookup_data_dir, "orca_0167", 20.25, 86.75)
    vals = [v for v in pt["series_map"]["orca_npp"] if v is not None]
    assert len(vals) == 12
    expected_mean = float(np.mean(vals))

    lookup_page.query_lookup(20.25, 86.75, mode="mean")
    ui_val = lookup_page.get_param_row("orca_npp")["numeric_value"]
    assert abs(ui_val - expected_mean) <= 0.1
    assert abs(ui_val - (sum(vals) / 13.0)) > 5.0


def test_t2_f4_04_orca_positive_physical_bounds(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="mean")
    val = lookup_page.get_param_row("orca_npp")["numeric_value"]
    assert 0.0 < val < 20000.0


def test_t2_f4_05_orca_zero_all_null_coords(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "orca_0167")
    assert len(coords["lats"]) == 11814
    tiles_cache: dict[str, dict] = {}
    for idx, tk in enumerate(coords["tiles"]):
        tk_s = str(tk)
        if tk_s not in tiles_cache:
            tiles_cache[tk_s] = load_tile(lookup_data_dir, "orca_0167", tk_s)["points"]
        series = tiles_cache[tk_s][str(idx)]["orca_npp"]
        assert any(v is not None for v in series), f"All-null orca point at index {idx}"


# ---------------------------------------------------------------------------
# F5 Boundaries: Historical EN4 Physics (1900-2021)
# ---------------------------------------------------------------------------
def test_t2_f5_01_en4_earliest_1900_boundary(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1900)
    t = lookup_page.get_param_row("en4_temp")
    s = lookup_page.get_param_row("en4_sal")
    assert not t["is_na"] and 15.0 <= t["numeric_value"] <= 35.0
    assert not s["is_na"] and 25.0 <= s["numeric_value"] <= 38.0


def test_t2_f5_02_en4_2022_2025_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2022)
    for k in ("en4_temp", "en4_sal"):
        row = lookup_page.get_param_row(k)
        assert row["is_na"] and "1900" in row["span"] and "2021" in row["span"]

    lookup_page.set_year(2025)
    lookup_page.wait_for_lookup_settled()
    assert lookup_page.get_param_row("en4_temp")["is_na"]
    assert lookup_page.get_param_row("en4_sal")["is_na"]


def test_t2_f5_03_en4_1deg_snapping_bounds(lookup_data_dir: Path) -> None:
    phy = snap_in_json_grid(lookup_data_dir, "phy_0083", 18.92, 72.75)
    en4 = snap_in_json_grid(lookup_data_dir, "en4_100", 18.92, 72.75)
    assert phy["distance_km"] <= 10.0
    assert en4["distance_km"] <= 80.0


def test_t2_f5_04_en4_temp_never_kelvin_anywhere(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "en4_100")
    tiles_cache: dict[str, dict] = {}
    for idx, tk in enumerate(coords["tiles"]):
        tk_s = str(tk)
        if tk_s not in tiles_cache:
            tiles_cache[tk_s] = load_tile(lookup_data_dir, "en4_100", tk_s)["points"]
        for v in tiles_cache[tk_s][str(idx)]["en4_temp"]:
            if v is not None:
                assert 15.0 < float(v) < 45.0, f"Suspected Kelvin value {v} at en4 index {idx}"


def test_t2_f5_05_en4_156_land_cells_excluded(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "en4_100")
    assert len(coords["lats"]) == 390
    pt_set = {(round(float(la), 3), round(float(lo), 3)) for la, lo in zip(coords["lats"], coords["lons"])}
    assert (21.0, 79.0) not in pt_set
    assert (24.0, 75.0) not in pt_set


# ---------------------------------------------------------------------------
# F6 Boundaries: CMIP6 Ensemble NPP (1950-2025, gap 2010-2014)
# ---------------------------------------------------------------------------
def test_t2_f6_01_cmip6_gap_2010_2014_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=2010)
    assert lookup_page.get_param_row("cmip6_npp")["is_na"]
    for yr in (2012, 2014):
        lookup_page.set_year(yr)
        lookup_page.wait_for_lookup_settled()
        assert lookup_page.get_param_row("cmip6_npp")["is_na"]


def test_t2_f6_02_cmip6_mean_divisor_71_not_76(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    ora = raw_oracle.query("cmip6_npp", 15.0, 72.0)
    assert ora["valid_count"] == 71
    expected_71 = ora["mean"]
    wrong_76 = expected_71 * (71.0 / 76.0)

    lookup_page.query_lookup(15.0, 72.0, mode="mean")
    ui_val = lookup_page.get_param_row("cmip6_npp")["numeric_value"]
    assert abs(ui_val - expected_71) <= 0.05
    assert abs(ui_val - wrong_76) > 0.1


def test_t2_f6_03_cmip6_195_land_cells_masked(lookup_data_dir: Path) -> None:
    coords = load_coords(lookup_data_dir, "cmip6_100")
    assert len(coords["lats"]) == 351
    pt_set = {(round(float(la), 3), round(float(lo), 3)) for la, lo in zip(coords["lats"], coords["lons"])}
    for land_lat, land_lon in ((21.0, 79.0), (22.0, 77.0), (24.0, 80.0)):
        assert (land_lat, land_lon) not in pt_set


def test_t2_f6_04_cmip6_1949_na(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1949)
    assert lookup_page.get_param_row("cmip6_npp")["is_na"]
    assert not lookup_page.get_param_row("en4_temp")["is_na"]
    assert not lookup_page.get_param_row("en4_sal")["is_na"]


def test_t2_f6_05_cmip6_x10_magnitude(lookup_data_dir: Path) -> None:
    for lat, lon in ((15.0, 72.0), (18.92, 72.75), (20.25, 86.75)):
        pt = snap_in_json_grid(lookup_data_dir, "cmip6_100", lat, lon)
        vals = [v for v in pt["series_map"]["cmip6_npp"] if v is not None]
        assert len(vals) == 71
        assert all(0.01 < float(v) < 200.0 for v in vals)


# ---------------------------------------------------------------------------
# F7 Boundaries: Static Packaging & Tile Integrity
# ---------------------------------------------------------------------------
def test_t2_f7_01_tile_key_index_integrity(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    for grid_id in manifest["grids"]:
        coords = load_coords(lookup_data_dir, grid_id)
        tiles_cache: dict[str, dict] = {}
        # Check every tile exists and every point index resolves inside its tile
        for idx, tk in enumerate(coords["tiles"]):
            tk_s = str(tk)
            if tk_s not in tiles_cache:
                tiles_cache[tk_s] = load_tile(lookup_data_dir, grid_id, tk_s)["points"]
            assert str(idx) in tiles_cache[tk_s], f"Point {idx} missing from {grid_id}/{tk_s}"


def test_t2_f7_02_zero_all_null_points_all_grids(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    for grid_id in manifest["grids"]:
        coords = load_coords(lookup_data_dir, grid_id)
        tiles_cache: dict[str, dict] = {}
        for idx, tk in enumerate(coords["tiles"]):
            tk_s = str(tk)
            if tk_s not in tiles_cache:
                tiles_cache[tk_s] = load_tile(lookup_data_dir, grid_id, tk_s)["points"]
            pt = tiles_cache[tk_s][str(idx)]
            has_any = any(v is not None for series in pt.values() for v in series)
            assert has_any, f"All-null ocean point {idx} found in {grid_id}"


def test_t2_f7_03_missing_year_null_not_zero(lookup_data_dir: Path) -> None:
    manifest = load_manifest(lookup_data_dir)
    params = {p["key"]: p for p in manifest["parameters"]}

    cmip6_years = params["cmip6_npp"]["years"]
    cmip6_pt = snap_in_json_grid(lookup_data_dir, "cmip6_100", 15.0, 72.0)
    cmip6_series = cmip6_pt["series_map"]["cmip6_npp"]
    assert len(cmip6_series) == len(cmip6_years)
    for gap_yr in range(2010, 2015):
        if gap_yr in cmip6_years:
            assert cmip6_series[cmip6_years.index(gap_yr)] is None

    orca_years = params["orca_npp"]["years"]
    assert 2024 in orca_years, "2024 must be present in orca_npp years"
    orca_pt = snap_in_json_grid(lookup_data_dir, "orca_0167", 20.25, 86.75)
    orca_series = orca_pt["series_map"]["orca_npp"]
    assert len(orca_series) == len(orca_years)
    assert orca_series[orca_years.index(2024)] is None, (
        "Paradip orca_npp 2024 (missing 2024 Q1) must be JSON null, not 0"
    )


def test_t2_f7_04_2_5_deg_tile_boundary_coords(lookup_page: CDPPage) -> None:
    for lat, lon in ((15.0, 72.5), (25.0, 90.0)):
        lookup_page.query_lookup(lat, lon, mode="mean")
        assert lookup_page.get_error_text() == ""
        assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t2_f7_05_zero_404_asset_requests(lookup_page: CDPPage) -> None:
    for lat, lon in ((18.92, 72.75), (9.93, 76.00), (20.25, 86.75), (28.6139, 77.2090)):
        lookup_page.query_lookup(lat, lon, mode="mean")
    lookup_page.assert_no_errors()


# ---------------------------------------------------------------------------
# F8 Boundaries: Coordinate Input & Validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "lat_in,lon_in",
    [("", "72.75"), ("18.92", ""), ("", "")],
)
def test_t2_f8_01_empty_lat_or_lon_rejected(
    lookup_page: CDPPage, lat_in: str, lon_in: str
) -> None:
    lookup_page.query_lookup(lat_in, lon_in, expect_error=True)
    assert len(lookup_page.get_error_text()) > 0


def test_t2_f8_02_non_numeric_nan_inf_rejected(lookup_page: CDPPage) -> None:
    for bad_lat, bad_lon in (
        ("abc", "72.75"),
        ("NaN", "72.75"),
        ("Infinity", "72.75"),
        ("18.92", "-Infinity"),
        ("18.9N", "72.75"),
    ):
        res = lookup_page.eval(
            f"window.CoastalLookup.validateCoords({bad_lat!r}, {bad_lon!r})"
        )
        assert res["ok"] is False
    lookup_page.query_lookup("abc", "72.75", expect_error=True)
    assert len(lookup_page.get_error_text()) > 0


def test_t2_f8_03_lat_range_boundary_90(lookup_page: CDPPage) -> None:
    for valid_lat in (90.0, -90.0):
        lookup_page.query_lookup(valid_lat, 72.75, mode="mean")
        assert lookup_page.get_error_text() == ""
    for invalid_lat in (90.0001, -90.0001):
        lookup_page.query_lookup(invalid_lat, 72.75, expect_error=True)
        assert len(lookup_page.get_error_text()) > 0


def test_t2_f8_04_lon_range_boundary_180(lookup_page: CDPPage) -> None:
    for valid_lon in (180.0, -180.0):
        lookup_page.query_lookup(15.0, valid_lon, mode="mean")
        assert lookup_page.get_error_text() == ""
    for invalid_lon in (180.0001, -180.0001):
        lookup_page.query_lookup(15.0, invalid_lon, expect_error=True)
        assert len(lookup_page.get_error_text()) > 0


def test_t2_f8_05_error_clears_after_valid_query(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(999, 72.75, expect_error=True)
    assert len(lookup_page.get_error_text()) > 0

    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    assert lookup_page.get_error_text() == ""
    assert not lookup_page.get_param_row("thetao")["is_na"]


# ---------------------------------------------------------------------------
# F9 Boundaries: Nearest-Valid-Ocean Snapping
# ---------------------------------------------------------------------------
def test_t2_f9_01_inland_bengaluru_nagpur(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    for lat, lon in ((12.9716, 77.5946), (21.1458, 79.0882)):
        ora = raw_oracle.query("thetao", lat, lon)
        lookup_page.query_lookup(lat, lon, mode="mean")
        info = lookup_page.get_snap_info()
        assert abs(info["distance_km"] - ora["distance_km"]) <= 0.5
        assert abs(info["snapped_lat"] - ora["snapped_lat"]) <= 0.05
        assert abs(info["snapped_lon"] - ora["snapped_lon"]) <= 0.05


def test_t2_f9_02_far_bounds_origin_london_sydney(
    lookup_page: CDPPage, raw_oracle: RawOracle
) -> None:
    for lat, lon in ((0.0, 0.0), (51.5074, -0.1278), (-33.8688, 151.2093)):
        ora = raw_oracle.query("thetao", lat, lon)
        lookup_page.query_lookup(lat, lon, mode="mean")
        info = lookup_page.get_snap_info()
        assert abs(info["snapped_lat"] - ora["snapped_lat"]) <= 0.1
        assert abs(info["snapped_lon"] - ora["snapped_lon"]) <= 0.1
        assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t2_f9_03_exact_grid_hit_zero_dist(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(15.0, 72.5, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["distance_km"] < 0.05
    assert "exact" in info["match_type"].lower()


def test_t2_f9_04_multi_grid_coastal_boundary(lookup_page: CDPPage) -> None:
    for lat, lon in ((21.6, 72.4), (9.3, 79.2)):
        lookup_page.query_lookup(lat, lon, mode="mean")
        rows = lookup_page.get_all_param_rows()
        for key in ALL_PARAM_KEYS:
            assert not rows[key]["is_na"], f"{key} returned N/A in mean mode at ({lat}, {lon})"


def test_t2_f9_05_snapped_point_always_ocean(
    lookup_data_dir: Path, lookup_page: CDPPage
) -> None:
    coords = load_coords(lookup_data_dir, "phy_0083")
    ocean_pts = np.column_stack([coords["lats"], coords["lons"]])
    for lat, lon in (
        (28.6139, 77.2090),
        (12.9716, 77.5946),
        (21.1458, 79.0882),
        (17.3850, 78.4867),
        (23.2599, 77.4126),
    ):
        lookup_page.query_lookup(lat, lon, mode="mean")
        info = lookup_page.get_snap_info()
        diffs = np.abs(ocean_pts - np.array([info["snapped_lat"], info["snapped_lon"]]))
        min_deg_err = float(np.min(np.max(diffs, axis=1)))
        assert min_deg_err < 0.02


# ---------------------------------------------------------------------------
# F10 Boundaries: Time Modes & Availability
# ---------------------------------------------------------------------------
def test_t2_f10_01_all_null_mean_returns_null(lookup_page: CDPPage) -> None:
    res = lookup_page.eval(
        "window.CoastalLookup.computeCompleteRangeMean([null, null, null], [2020, 2021, 2022])"
    )
    assert res is None or res.get("validCount") == 0


def test_t2_f10_02_partial_null_mean_excludes_nulls(lookup_page: CDPPage) -> None:
    res = lookup_page.eval(
        "window.CoastalLookup.computeCompleteRangeMean([10, null, 30, null], [2020, 2021, 2022, 2023])"
    )
    assert res["mean"] == pytest.approx(20.0, abs=1e-9)
    assert res["validCount"] == 2
    assert res["totalYears"] == 4


def test_t2_f10_03_year_1965_mixed_na_and_values(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(21.50, 88.25, mode="single", year=1965)
    rows = lookup_page.get_all_param_rows()
    for active in ("en4_temp", "en4_sal", "cmip6_npp"):
        assert not rows[active]["is_na"]
    for na_key in ("thetao", "so", "ph", "nppv", "no3", "po4", "sat_pp", "orca_npp"):
        assert rows[na_key]["is_na"]
        assert rows[na_key]["span"] != ""


def test_t2_f10_04_year_1900_only_en4_numeric(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="single", year=1900)
    rows = lookup_page.get_all_param_rows()
    assert not rows["en4_temp"]["is_na"]
    assert not rows["en4_sal"]["is_na"]
    for na_key in ("thetao", "so", "ph", "nppv", "no3", "po4", "sat_pp", "orca_npp", "cmip6_npp"):
        assert rows[na_key]["is_na"]


def test_t2_f10_05_year_dropdown_1900_to_2025(lookup_page: CDPPage) -> None:
    years = lookup_page.get_year_options()
    assert min(years) == 1900 and max(years) == 2025
    assert len(set(years)) == 126


# ---------------------------------------------------------------------------
# F11 Boundaries: Interactive Map, Theme, Viewport & Integration
# ---------------------------------------------------------------------------
def test_t2_f11_01_theme_toggle_updates_map_palette(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    light_hash = lookup_page.get_map_canvas_stats()["hash"]
    light_val = lookup_page.get_param_row("thetao")["numeric_value"]

    theme = lookup_page.toggle_theme()
    assert theme == "dark"
    dark_hash = lookup_page.get_map_canvas_stats()["hash"]
    dark_val = lookup_page.get_param_row("thetao")["numeric_value"]
    assert dark_hash != light_hash
    assert dark_val == light_val


def test_t2_f11_02_viewport_resize_mobile_desktop(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    lookup_page.set_viewport(390, 844)
    mob_stats = lookup_page.get_map_canvas_stats()
    assert mob_stats["cssWidth"] >= 250 and mob_stats["cssHeight"] >= 180
    assert not lookup_page.get_param_row("thetao")["is_na"]

    lookup_page.set_viewport(1280, 900)
    desk_stats = lookup_page.get_map_canvas_stats()
    assert desk_stats["cssWidth"] >= 300


def test_t2_f11_03_map_click_to_query_ocean(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    before = lookup_page.get_snap_info()
    # (0.28, 0.55) lies over the Arabian Sea (~14 deg N, ~72 deg E) in 5..25N, 65..90E framing
    lookup_page.click_map_relative(0.28, 0.55)
    info = lookup_page.get_snap_info()
    assert info["entered_lat"] is not None and info["entered_lon"] is not None
    assert -90.0 <= info["entered_lat"] <= 90.0
    assert -180.0 <= info["entered_lon"] <= 180.0
    assert (
        abs(info["entered_lat"] - before["entered_lat"]) > 0.1
        or abs(info["entered_lon"] - before["entered_lon"]) > 0.1
    ), f"Map click did not change entered coords from ({before['entered_lat']}, {before['entered_lon']})"
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t2_f11_04_off_map_entered_coord_safe_render(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(51.5074, -0.1278, mode="mean")
    stats = lookup_page.get_map_canvas_stats()
    assert stats["distinctColors"] > 2
    info = lookup_page.get_snap_info()
    assert 5.0 <= info["snapped_lat"] <= 25.0
    assert 65.0 <= info["snapped_lon"] <= 90.0


def test_t2_f11_05_rapid_tab_cycling_clean(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    for _ in range(3):
        for tab in ("trends", "stations", "tables", "methods", "lookup"):
            lookup_page.click_tab(tab)
            assert (
                lookup_page.eval(
                    f"document.getElementById('tab-{tab}').classList.contains('active')"
                )
                is True
            )
