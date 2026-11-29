"""Pre-M1/M2 infrastructure self-tests verifying HTTP, Chrome CDP, NetCDF oracle, and Haversine."""

from __future__ import annotations

import time
import urllib.request
from pathlib import Path

import pytest

from cdp_harness import CDPPage, LocalStaticServer
from raw_oracle import RAW_NC_FILES, RawOracle, haversine_km

pytestmark = pytest.mark.selftest


def test_selftest_http_server_serves_index(http_server: LocalStaticServer) -> None:
    with urllib.request.urlopen(f"{http_server.base_url}/index.html", timeout=5.0) as resp:
        assert resp.status == 200
        html = resp.read().decode("utf-8")
    assert "Coastal India" in html
    assert "site_data.js" in html

    with urllib.request.urlopen(f"{http_server.base_url}/site_data.js", timeout=5.0) as resp:
        assert resp.status == 200
        js = resp.read().decode("utf-8")
    assert "window.OCEAN_DATA" in js
    assert len(js) > 10000


def test_selftest_chrome_cdp_websocket_and_console(
    chrome_page: CDPPage, http_server: LocalStaticServer
) -> None:
    chrome_page.open_url(f"{http_server.base_url}/index.html")
    chrome_page.clear_errors()
    assert chrome_page.eval("1 + 1") == 2

    # Positive control: verify CDP listener actually captures console.error, uncaught exceptions, and 404s
    chrome_page.eval('console.error("selftest-console-trap")')
    chrome_page.eval('setTimeout(() => { throw new Error("selftest-exception-trap"); }, 0)')
    chrome_page.eval('fetch("/__nonexistent_selftest_404__.json").catch(() => {})')
    time.sleep(0.2)
    chrome_page.drain_events(0.15)

    try:
        assert any("selftest-console-trap" in e for e in chrome_page.console_errors), (
            f"Expected console.error trap to capture message, got: {chrome_page.console_errors}"
        )
        assert any("selftest-exception-trap" in e for e in chrome_page.page_exceptions), (
            f"Expected Runtime.exceptionThrown trap to capture error, got: {chrome_page.page_exceptions}"
        )
        assert any(e.get("status") == 404 for e in chrome_page.http_errors), (
            f"Expected HTTP 404 trap to capture missing asset, got: {chrome_page.http_errors}"
        )
    finally:
        chrome_page.clear_errors()


def test_selftest_baseline_4tabs_smoke(baseline_page: CDPPage) -> None:
    kpi_west = baseline_page.eval("document.getElementById('kpiWest').textContent")
    assert "°C" in kpi_west

    param_count = baseline_page.eval("window.OCEAN_DATA.params.length")
    assert param_count == 12
    station_count = baseline_page.eval("window.OCEAN_DATA.stations.length")
    assert station_count == 38

    for tab in ("trends", "stations", "tables", "methods"):
        baseline_page.click_tab(tab)

    baseline_page.click_tab("trends")
    main_dims = baseline_page.eval(
        "(() => { const c = document.getElementById('mainCanvas'); return [c.width, c.height]; })()"
    )
    assert main_dims[0] > 0 and main_dims[1] > 0

    baseline_page.click_tab("stations")
    map_dims = baseline_page.eval(
        "(() => { const c = document.getElementById('stationMapCanvas'); return [c.width, c.height]; })()"
    )
    assert map_dims[0] > 0 and map_dims[1] > 0

    baseline_page.click_tab("tables")
    row_count = baseline_page.eval("document.querySelectorAll('#fullBody tr').length")
    assert row_count == 76


def test_selftest_raw_netcdf_oracle_reader(raw_oracle: RawOracle) -> None:
    q_thetao = raw_oracle.query("thetao", 18.92, 72.75)
    assert 22.0 <= q_thetao["by_year"][2025] <= 32.0
    assert q_thetao["distance_km"] < 1.0

    q_ph = raw_oracle.query("ph", 18.92, 72.75)
    assert 7.8 <= q_ph["by_year"][2025] <= 8.3

    q_sat = raw_oracle.query("sat_pp", 18.92, 72.75)
    assert 100.0 <= q_sat["by_year"][2020] <= 10000.0

    q_en4 = raw_oracle.query("en4_temp", 18.92, 72.75)
    assert 22.0 <= q_en4["by_year"][1965] <= 32.0

    years, lats, _, _ = raw_oracle.load_parameter("cmip6_npp")
    assert len(lats) == 351
    assert 2010 not in set(years.tolist())
    q_cmip6 = raw_oracle.query("cmip6_npp", 18.92, 72.75)
    assert 0.5 <= q_cmip6["by_year"][1965] <= 100.0


def test_selftest_haversine_reference_math() -> None:
    assert haversine_km(0.0, 0.0, 0.0, 0.0) == pytest.approx(0.0, abs=1e-9)
    assert haversine_km(0.0, 0.0, 1.0, 0.0) == pytest.approx(111.1949, abs=0.01)
    assert haversine_km(18.92, 72.75, 28.6139, 77.2090) == pytest.approx(1169.1907, abs=0.01)
    assert haversine_km(18.92, 72.75, 18.916666, 72.75) == pytest.approx(0.3707, abs=0.05)


def test_selftest_raw_source_files_present(workspace_root: Path) -> None:
    for fname in RAW_NC_FILES:
        fpath = workspace_root / fname
        assert fpath.exists(), f"Missing raw NetCDF dataset: {fpath}"
        assert fpath.stat().st_size > 100_000, f"Unexpectedly small NetCDF file: {fpath}"
