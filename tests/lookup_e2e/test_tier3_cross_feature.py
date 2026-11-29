"""Tier 3: Pairwise cross-feature interaction tests (16 tests)."""

from __future__ import annotations

import pytest

from cdp_harness import CDPPage

pytestmark = pytest.mark.tier3


def test_t3_01_preset_plus_single_year_2025(lookup_page: CDPPage) -> None:
    lookup_page.select_preset(name_substr="Mumbai")
    lookup_page.set_mode("single")
    lookup_page.set_year(2025)
    lookup_page.wait_for_lookup_settled()
    rows = lookup_page.get_all_param_rows()

    for active in ("thetao", "so", "ph", "nppv", "cmip6_npp"):
        assert not rows[active]["is_na"], f"{active} should be active in 2025"
    for inactive in ("no3", "po4", "sat_pp", "orca_npp", "en4_temp", "en4_sal"):
        assert rows[inactive]["is_na"], f"{inactive} should be N/A in 2025"


def test_t3_02_preset_plus_complete_mean(lookup_page: CDPPage) -> None:
    lookup_page.select_preset(name_substr=("Paradip", "Paradeep", "20.25"))
    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    rows = lookup_page.get_all_param_rows()
    for k, r in rows.items():
        assert not r["is_na"], f"{k} should be finite in Complete Mean"
        assert r["span"] != "" and r["source"] != ""


def test_t3_03_inland_snap_plus_map_marker_plus_readout(lookup_page: CDPPage) -> None:
    initial_hash = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.query_lookup(28.6139, 77.2090, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["distance_km"] > 600.0
    assert 5.0 <= info["snapped_lat"] <= 25.0
    assert 65.0 <= info["snapped_lon"] <= 90.0
    assert lookup_page.get_map_canvas_stats()["hash"] != initial_hash
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t3_04_mode_switch_roundtrip_preserves_snap(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(12.9716, 77.5946, mode="single", year=2020)
    snap_1 = lookup_page.get_snap_info()
    t_single_1 = lookup_page.get_param_row("thetao")["numeric_value"]

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    snap_mean = lookup_page.get_snap_info()
    t_mean = lookup_page.get_param_row("thetao")["numeric_value"]

    lookup_page.set_mode("single")
    lookup_page.wait_for_lookup_settled()
    snap_2 = lookup_page.get_snap_info()
    t_single_2 = lookup_page.get_param_row("thetao")["numeric_value"]

    assert snap_1["snapped_lat"] == pytest.approx(snap_mean["snapped_lat"], abs=1e-4)
    assert snap_1["snapped_lon"] == pytest.approx(snap_mean["snapped_lon"], abs=1e-4)
    assert snap_2["snapped_lat"] == pytest.approx(snap_1["snapped_lat"], abs=1e-4)
    assert t_single_1 != t_mean
    assert t_single_2 == pytest.approx(t_single_1, abs=1e-6)


def test_t3_05_year_sweep_1965_to_2024(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=1965)
    r65 = lookup_page.get_all_param_rows()
    assert not r65["en4_temp"]["is_na"] and not r65["cmip6_npp"]["is_na"]
    assert r65["thetao"]["is_na"] and r65["sat_pp"]["is_na"]

    lookup_page.set_year(2012)
    lookup_page.wait_for_lookup_settled()
    r12 = lookup_page.get_all_param_rows()
    assert not r12["sat_pp"]["is_na"] and not r12["orca_npp"]["is_na"]
    assert not r12["en4_temp"]["is_na"] and r12["cmip6_npp"]["is_na"]

    lookup_page.set_year(2024)
    lookup_page.wait_for_lookup_settled()
    r24 = lookup_page.get_all_param_rows()
    assert not r24["thetao"]["is_na"] and not r24["orca_npp"]["is_na"]
    assert not r24["cmip6_npp"]["is_na"]
    assert r24["sat_pp"]["is_na"] and r24["en4_temp"]["is_na"]


def test_t3_06_map_click_plus_mode_toggle_plus_theme(lookup_page: CDPPage) -> None:
    lookup_page.click_map_relative(0.42, 0.48)
    snap_before = lookup_page.get_snap_info()

    lookup_page.set_mode("mean")
    lookup_page.wait_for_lookup_settled()
    snap_after_mode = lookup_page.get_snap_info()
    assert snap_after_mode["snapped_lat"] == pytest.approx(snap_before["snapped_lat"], abs=1e-4)

    hash_light = lookup_page.get_map_canvas_stats()["hash"]
    theme = lookup_page.toggle_theme()
    assert theme == "dark"
    hash_dark = lookup_page.get_map_canvas_stats()["hash"]
    assert hash_dark != hash_light


def test_t3_07_invalid_query_then_preset_recovery(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(999, 72.75, expect_error=True)
    assert len(lookup_page.get_error_text()) > 0

    lookup_page.select_preset(name_substr="Kochi")
    assert lookup_page.get_error_text() == ""
    assert not lookup_page.get_param_row("thetao")["is_na"]


def test_t3_08_multi_grid_resolution_contrast_mumbai(lookup_page: CDPPage) -> None:
    dists = lookup_page.eval(
        """(async () => {
            const grids = ['sat_0042', 'phy_0083', 'bgc_025', 'en4_100'];
            const out = {};
            for (const g of grids) {
                const c = await fetch(`lookup_data/coords_${g}.json`).then(r => r.json());
                out[g] = window.CoastalLookup.findNearestIndex(18.92, 72.75, c).distanceKm;
            }
            return out;
        })()"""
    )
    assert dists["sat_0042"] < dists["bgc_025"]
    assert dists["phy_0083"] < dists["bgc_025"]
    assert dists["bgc_025"] < dists["en4_100"]


def test_t3_09_cmip6_2012_gap_vs_orca_2012_start(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(9.93, 76.00, mode="single", year=2012)
    assert not lookup_page.get_param_row("orca_npp")["is_na"]
    assert lookup_page.get_param_row("cmip6_npp")["is_na"]


def test_t3_10_2025_partial_coverage_matrix(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(20.25, 86.75, mode="single", year=2025)
    rows = lookup_page.get_all_param_rows()
    active = {"thetao", "so", "ph", "nppv", "cmip6_npp"}
    inactive = {"no3", "po4", "sat_pp", "orca_npp", "en4_temp", "en4_sal"}
    for k in active:
        assert not rows[k]["is_na"], f"{k} expected active in 2025"
    for k in inactive:
        assert rows[k]["is_na"], f"{k} expected N/A in 2025"


def test_t3_11_map_zoom_pan_click_reset(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    before_zoom_hash = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.wheel_map(-240.0)
    zoomed_hash = lookup_page.get_map_canvas_stats()["hash"]
    assert zoomed_hash != before_zoom_hash
    lookup_page.click_map_relative(0.55, 0.55)
    after_click = lookup_page.get_snap_info()
    after_click_hash = lookup_page.get_map_canvas_stats()["hash"]
    lookup_page.reset_map()
    after_reset = lookup_page.get_snap_info()
    reset_hash = lookup_page.get_map_canvas_stats()["hash"]
    assert after_reset["snapped_lat"] == pytest.approx(after_click["snapped_lat"], abs=1e-4)
    assert reset_hash != after_click_hash
    assert lookup_page.get_map_canvas_stats()["distinctColors"] > 2


def test_t3_12_trends_to_lookup_to_stations_state_isolation(baseline_page: CDPPage) -> None:
    baseline_page.eval(
        """(() => {
            const era = document.getElementById('eraSelect');
            era.value = 'mod';
            era.dispatchEvent(new Event('change'));
        })()"""
    )
    baseline_page.open_lookup_tab()
    baseline_page.query_lookup(18.92, 72.75, mode="mean")
    assert not baseline_page.get_param_row("thetao")["is_na"]

    baseline_page.click_tab("stations")
    baseline_page.eval(
        """(() => {
            const sel = document.getElementById('stationSelect');
            sel.selectedIndex = 3;
            sel.dispatchEvent(new Event('change'));
        })()"""
    )
    assert baseline_page.eval("document.getElementById('stationStats').textContent.length > 0")

    baseline_page.click_tab("trends")
    assert baseline_page.eval("document.getElementById('eraSelect').value") == "mod"


def test_t3_13_tables_csv_and_excel_links_preserved(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    lookup_page.click_tab("tables")
    assert lookup_page.eval("document.querySelectorAll('#fullBody tr').length") == 76
    hrefs = lookup_page.eval(
        "Array.from(document.querySelectorAll('#tab-tables a[download]')).map(a => a.getAttribute('href'))"
    )
    assert len(hrefs) == 3
    assert all(h.endswith(".xlsx") for h in hrefs)
    assert lookup_page.eval("Boolean(document.getElementById('csvBtn'))") is True


def test_t3_14_dark_theme_from_start_through_lookup(baseline_page: CDPPage) -> None:
    theme = baseline_page.toggle_theme()
    assert theme == "dark"
    baseline_page.open_lookup_tab()
    baseline_page.query_lookup(18.92, 72.75, mode="mean")
    assert baseline_page.eval("document.documentElement.getAttribute('data-theme')") == "dark"
    stats = baseline_page.get_map_canvas_stats()
    assert stats["distinctColors"] > 2
    assert not baseline_page.get_param_row("thetao")["is_na"]


def test_t3_15_lazy_tile_cache_hit_on_nearby_queries(lookup_page: CDPPage) -> None:
    lookup_page.query_lookup(18.92, 72.75, mode="mean")
    lookup_page.query_lookup(18.95, 72.78, mode="mean")
    info = lookup_page.get_snap_info()
    assert info["entered_lat"] == pytest.approx(18.95, abs=0.02)
    assert not lookup_page.get_param_row("thetao")["is_na"]
    lookup_page.assert_no_errors()


def test_t3_16_full_session_console_and_exception_audit(baseline_page: CDPPage) -> None:
    baseline_page.click_tab("trends")
    baseline_page.click_tab("stations")
    baseline_page.open_lookup_tab()
    baseline_page.select_preset(index=0)
    baseline_page.set_mode("single")
    baseline_page.set_year(2020)
    baseline_page.wait_for_lookup_settled()
    baseline_page.query_lookup("bad", "72.75", expect_error=True)
    baseline_page.query_lookup(28.6139, 77.2090, mode="mean")
    baseline_page.click_map_relative(0.45, 0.5)
    baseline_page.toggle_theme()
    baseline_page.click_tab("tables")
    baseline_page.click_tab("methods")
    baseline_page.assert_no_errors()
