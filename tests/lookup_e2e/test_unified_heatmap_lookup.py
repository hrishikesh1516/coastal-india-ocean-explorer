"""Fast Chrome CDP E2E test for the unified 14-parameter India Heatmap & Lat/Lon Lookup."""

from __future__ import annotations

import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cdp_harness import CDPPage

EXPECTED_14_KEYS = [
    "temperature", "salinity", "npp", "ph", "no3", "po4",
    "wave_energy", "wind_stress", "current_ke", "alt_eke",
    "par0", "kd490", "zeu", "par_5_50",
]


def test_unified_heatmap_and_lookup_e2e(lookup_page: CDPPage) -> None:
    page = lookup_page
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline:
        ready = page.eval(
            "document.querySelectorAll('#lookupResultsBody tr[data-param]').length === 14 && "
            "document.getElementById('lookupHeatmapTitle')?.textContent.includes('Sea Water Temperature')"
        )
        if ready:
            break
        time.sleep(0.25)

    keys = page.eval(
        "Array.from(document.querySelectorAll('#lookupResultsBody tr[data-param]')).map(r => r.getAttribute('data-param'))"
    )
    assert keys == EXPECTED_14_KEYS, f"Expected 14 unified keys, got {keys}"

    # Verify canvas has non-uniform colored heatmap pixels
    distinct_colors = page.eval("""(() => {
        const c = document.getElementById('lookupMapCanvas');
        const ctx = c.getContext('2d');
        const d = ctx.getImageData(80, 60, 260, 260).data;
        const seen = new Set();
        for (let i = 0; i < d.length; i += 400) seen.add(d[i]+','+d[i+1]+','+d[i+2]);
        return seen.size;
    })()""")
    assert distinct_colors >= 12, f"Heatmap looks blank/flat: only {distinct_colors} sampled colors"

    # Switch heatmap layer to Coastal Wave Energy Flux & verify
    page.eval("""(() => {
        const sel = document.getElementById('heatmapParamSelect');
        sel.value = 'wave_energy';
        sel.dispatchEvent(new Event('change', { bubbles: true }));
    })()""")
    deadline = time.monotonic() + 12.0
    while time.monotonic() < deadline:
        if page.eval("document.getElementById('lookupHeatmapTitle')?.textContent.includes('Wave Energy Flux')"):
            break
        time.sleep(0.2)
    assert "Wave Energy Flux" in page.eval("document.getElementById('lookupHeatmapTitle').textContent")

    # Verify wave_energy has finite value in Complete Mean and Single Year 2025
    val_mean = page.get_param_row("wave_energy")
    assert not val_mean["is_na"] and 4.5 <= val_mean["numeric_value"] <= 18.0

    page.set_mode("single")
    page.set_year(2025)
    page.wait_for_lookup_settled()
    val_2025 = page.get_param_row("wave_energy")
    assert not val_2025["is_na"] and 4.5 <= val_2025["numeric_value"] <= 18.0

    # Test inland coordinate snapping (New Delhi 28.61, 77.21)
    page.query_lookup(28.61, 77.21, mode="mean")
    snap_txt = page.eval("document.querySelector('[data-testid=\"lookup-snapped-coords\"]').textContent")
    dist_txt = page.eval("document.querySelector('[data-testid=\"lookup-distance\"]').textContent")
    assert snap_txt != "—" and "km" in dist_txt
    assert page.eval("window.CoastalLookupMapState.snapped.distanceKm > 500")

    # Test category filter pill ('Physical Energy')
    page.eval("document.querySelector('#lookupCatPills [data-cat=\"Physical Energy\"]').click()")
    vis_keys = page.eval(
        "Array.from(document.querySelectorAll('#lookupResultsBody tr[data-param]')).filter(r => r.style.display !== 'none').map(r => r.getAttribute('data-param'))"
    )
    assert vis_keys == ["wave_energy", "wind_stress", "current_ke", "alt_eke"]

    page.assert_no_errors()
