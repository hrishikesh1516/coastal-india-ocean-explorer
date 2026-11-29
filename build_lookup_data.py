"""
build_lookup_data.py — Offline Data Consolidation & Static Spatial-Tiled Packaging Pipeline

Consolidates all local coastal India gridded NetCDF datasets and external
hrishikesh1516/Biotic-Abiotic Git LFS CSV datasets into compact, spatially tiled
JSON static assets under lookup_data/ for pure client-side browser lookups.

Usage:
    python build_lookup_data.py
    python build_lookup_data.py --biotic-abiotic-dir /path/to/Biotic-Abiotic
"""

from __future__ import annotations

import argparse
import inspect
import json
import math
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request
import zlib
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr

# ---------------------------------------------------------------------------
# Constants & Canonical Contracts
# ---------------------------------------------------------------------------

LAT_MIN, LAT_MAX = 5.0, 25.0
LON_MIN, LON_MAX = 65.0, 90.0
TILE_DEG = 2.5
MAX_LAT_BIN = math.floor((LAT_MAX - LAT_MIN - 1e-9) / TILE_DEG)  # 7 -> t_lat = 22.5
MAX_LON_BIN = math.floor((LON_MAX - LON_MIN - 1e-9) / TILE_DEG)  # 9 -> t_lon = 87.5

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MiB strict GitHub/Pages asset limit
EARTH_RADIUS_KM = 6371.0

# Exact 14-level NEMO layer-thickness weights across 5-50 m depth (sum = 44.9999 m)
# Matches generate_coastal_excel.py:39-42 and app.py:201-204
NEMO_14_WEIGHTS = np.array(
    [
        0.8417, 1.4761, 1.6399, 1.8406, 2.0841, 2.3758, 2.7194,
        3.1161, 3.5642, 4.0585, 4.5910, 5.1527, 5.7358, 5.8040,
    ],
    dtype=np.float64,
)

BIOTIC_ABIOTIC_REPO = "https://github.com/hrishikesh1516/Biotic-Abiotic.git"
BIOTIC_ABIOTIC_RAW_BASE = (
    "https://media.githubusercontent.com/media/hrishikesh1516/Biotic-Abiotic/main"
)
REQUIRED_CSVS = {
    "Copernicus_BGC_Quarterly.csv": "time,latitude,longitude,ph,no3,po4",
    "ORCA_NPP_Quarterly_Indian_Coast.csv": "time,latitude,longitude,NPP",
}

PRESETS = [
    {"name": "Okha / Gulf of Kutch", "lat": 22.47, "lon": 69.00},
    {"name": "Mumbai Offshore", "lat": 18.92, "lon": 72.75},
    {"name": "Goa / Mormugao", "lat": 15.40, "lon": 73.75},
    {"name": "Kochi Offshore", "lat": 9.95, "lon": 76.15},
    {"name": "Kanyakumari", "lat": 8.05, "lon": 77.55},
    {"name": "Palk Bay / Dhanushkodi", "lat": 9.25, "lon": 79.25},
    {"name": "Chennai / Broken Bridge", "lat": 13.00, "lon": 80.33},
    {"name": "Visakhapatnam / Yarada", "lat": 17.67, "lon": 83.33},
    {"name": "Paradeep Shelf", "lat": 20.3, "lon": 86.8},
    {"name": "Tajpur / Sundarbans", "lat": 21.58, "lon": 87.58},
    {"name": "Lakshadweep (Kavaratti)", "lat": 10.57, "lon": 72.64},
    {"name": "Deep Arabian Sea", "lat": 14.00, "lon": 68.00},
]

PARAM_SPECS = [
    {
        "key": "thetao",
        "label": "Sea Water Temperature (5–50 m)",
        "category": "Physics",
        "unit": "°C",
        "decimals": 2,
        "grid_id": "phy_0083",
        "years": list(range(1993, 2026)),
        "start_year": 1993,
        "end_year": 2025,
        "source": "CMEMS GLORYS12V1 (1993–2023 annual + 2024–2025 NEMO 14-layer Voronoi 5–50 m weighted)",
        "caveat": "",
    },
    {
        "key": "so",
        "label": "Practical Salinity (5–50 m)",
        "category": "Physics",
        "unit": "PSU",
        "decimals": 2,
        "grid_id": "phy_0083",
        "years": list(range(1993, 2026)),
        "start_year": 1993,
        "end_year": 2025,
        "source": "CMEMS GLORYS12V1 (1993–2023 annual + 2024–2025 NEMO 14-layer Voronoi 5–50 m weighted)",
        "caveat": "",
    },
    {
        "key": "ph",
        "label": "Ocean pH (Total Scale, 5–50 m)",
        "category": "Acidity",
        "unit": "total scale",
        "decimals": 4,
        "grid_id": "bgc_025",
        "years": list(range(1993, 2026)),
        "start_year": 1993,
        "end_year": 2025,
        "source": "CMEMS Global Biogeochemistry Reanalysis (0.25°, Voronoi 5–50 m weighted)",
        "caveat": "",
    },
    {
        "key": "no3",
        "label": "Nitrate (NO3⁻, 5–50 m)",
        "category": "Biogeochemistry",
        "unit": "mmol m⁻³",
        "decimals": 3,
        "grid_id": "bgc_025",
        "years": list(range(2010, 2025)),
        "start_year": 2010,
        "end_year": 2024,
        "source": "CMEMS Global Biogeochemistry Reanalysis via hrishikesh1516/Biotic-Abiotic (annual mean of quarterly 5–50 m)",
        "caveat": "Available through 2024; 2025 not in source.",
    },
    {
        "key": "po4",
        "label": "Phosphate (PO4³⁻, 5–50 m)",
        "category": "Biogeochemistry",
        "unit": "mmol m⁻³",
        "decimals": 4,
        "grid_id": "bgc_025",
        "years": list(range(2010, 2025)),
        "start_year": 2010,
        "end_year": 2024,
        "source": "CMEMS Global Biogeochemistry Reanalysis via hrishikesh1516/Biotic-Abiotic (annual mean of quarterly 5–50 m)",
        "caveat": "Available through 2024; 2025 not in source.",
    },
    {
        "key": "nppv",
        "label": "Model Net Primary Production (5–50 m)",
        "category": "Biology",
        "unit": "mg C m⁻³ d⁻¹",
        "decimals": 2,
        "grid_id": "bgc_025",
        "years": list(range(1993, 2026)),
        "start_year": 1993,
        "end_year": 2025,
        "source": "CMEMS Global Biogeochemistry Reanalysis (1993–2023 + 2024–2025 reanalysis, Voronoi 5–50 m weighted)",
        "caveat": "2025 value is January 2025 only in copernicus_reanalysis.nc.",
    },
    {
        "key": "sat_pp",
        "label": "Satellite 4 km Integrated Primary Production",
        "category": "Biology",
        "unit": "mg C m⁻² d⁻¹",
        "decimals": 1,
        "grid_id": "sat_0042",
        "years": list(range(1998, 2024)),
        "start_year": 1998,
        "end_year": 2023,
        "source": "CMEMS Multi-Sensor 4 km Ocean Colour PP (cmems_obs-oc_glo_bgc-pp_my_l4-multi-4km_P1M)",
        "caveat": "Column-integrated (mg C m⁻² d⁻¹); available 1998–2023.",
    },
    {
        "key": "orca_npp",
        "label": "OSU CAFE VIIRS Net Primary Production",
        "category": "Biology",
        "unit": "mg C m⁻² d⁻¹",
        "decimals": 1,
        "grid_id": "orca_0167",
        "years": list(range(2012, 2025)),
        "start_year": 2012,
        "end_year": 2024,
        "source": "Oregon State Univ. Ocean Productivity CAFE VIIRS r2022 via hrishikesh1516/Biotic-Abiotic",
        "caveat": "Column-integrated (mg C m⁻² d⁻¹); 2024 is Q1 only.",
    },
    {
        "key": "en4_temp",
        "label": "EN4 Historical Temperature (5–50 m)",
        "category": "Physics",
        "unit": "°C",
        "decimals": 2,
        "grid_id": "en4_100",
        "years": list(range(1900, 2022)),
        "start_year": 1900,
        "end_year": 2021,
        "source": "Met Office Hadley Centre EN4.2.2 (1.0°, 5–50 m mean, converted K → °C)",
        "caveat": "Coarse 1.0° resolution; ends in 2021.",
    },
    {
        "key": "en4_sal",
        "label": "EN4 Historical Salinity (5–50 m)",
        "category": "Physics",
        "unit": "PSU",
        "decimals": 2,
        "grid_id": "en4_100",
        "years": list(range(1900, 2022)),
        "start_year": 1900,
        "end_year": 2021,
        "source": "Met Office Hadley Centre EN4.2.2 (1.0°, 5–50 m mean)",
        "caveat": "Coarse 1.0° resolution; ends in 2021.",
    },
    {
        "key": "cmip6_npp",
        "label": "CMIP6 Ensemble NPP (5–50 m)",
        "category": "Biology",
        "unit": "mg C m⁻³ d⁻¹",
        "decimals": 3,
        "grid_id": "cmip6_100",
        "years": list(range(1950, 2010)) + list(range(2015, 2026)),
        "start_year": 1950,
        "end_year": 2025,
        "source": "CMIP6 Multi-Model Ensemble (CNRM-ESM2-1, GFDL-ESM4, IPSL-CM6A-LR, 1.0°, ×10 scaled)",
        "caveat": "Missing 2010–2014 in source; 1950–2009 masked to 2015–2025 ocean grid; 2025 is January 2025 only.",
    },
]

GRID_META = {
    "phy_0083": {
        "id": "phy_0083",
        "label": "CMEMS High-Res Physics (1/12°, ~9 km)",
        "resolution_deg": 0.083333,
    },
    "bgc_025": {
        "id": "bgc_025",
        "label": "CMEMS Biogeochemistry (0.25°, ~28 km)",
        "resolution_deg": 0.25,
    },
    "sat_0042": {
        "id": "sat_0042",
        "label": "CMEMS Satellite Multi-Sensor NPP (1/24°, ~4 km)",
        "resolution_deg": 0.041667,
    },
    "orca_0167": {
        "id": "orca_0167",
        "label": "OSU CAFE VIIRS NPP (1/6°, ~18 km)",
        "resolution_deg": 0.166667,
    },
    "en4_100": {
        "id": "en4_100",
        "label": "Met Office Hadley EN4 Physics (1.0°, ~111 km)",
        "resolution_deg": 1.0,
    },
    "cmip6_100": {
        "id": "cmip6_100",
        "label": "CMIP6 Ensemble NPP (1.0°, ~111 km)",
        "resolution_deg": 1.0,
    },
}


# ---------------------------------------------------------------------------
# Core Depth Weighting & Spatial Utilities
# ---------------------------------------------------------------------------


def layer_weighted_depth_mean(
    da: xr.DataArray, depth_dim: str = "depth", z_min: float = 5.0, z_max: float = 50.0
) -> xr.DataArray:
    """
    Compute layer-thickness weighted vertical average across [z_min, z_max].
    Matches generate_coastal_excel.py:62-97 and app.py:362-390:
      - Selects depths in [z_min - 1.0, z_max + 5.0]
      - Uses NEMO_14_WEIGHTS when n == 14 and d_vals[0] ~= 5.14 (atol=0.1)
      - Otherwise computes Voronoi midpoint interfaces clipped to [z_min, z_max]
      - Renormalizes weights over valid (non-null) depths per cell
    """
    if depth_dim not in da.dims:
        return da

    depth_vals = da[depth_dim].values
    sel_mask = (depth_vals >= (z_min - 1.0)) & (depth_vals <= (z_max + 5.0))
    da_sub = da.isel({depth_dim: sel_mask})
    d_vals = da_sub[depth_dim].values
    n = len(d_vals)
    if n == 0:
        return da.sel({depth_dim: slice(z_min, z_max)}).mean(dim=depth_dim, skipna=True)

    if n == 14 and np.isclose(d_vals[0], 5.14, atol=0.1):
        weights = NEMO_14_WEIGHTS
    else:
        interfaces = np.zeros(n + 1, dtype=np.float64)
        interfaces[0] = (
            max(0.0, d_vals[0] - (d_vals[1] - d_vals[0]) / 2.0) if n > 1 else 0.0
        )
        for i in range(1, n):
            interfaces[i] = (d_vals[i - 1] + d_vals[i]) / 2.0
        interfaces[-1] = (
            d_vals[-1] + (d_vals[-1] - d_vals[-2]) / 2.0 if n > 1 else d_vals[-1] + 5.0
        )
        weights = np.zeros(n, dtype=np.float64)
        for i in range(n):
            top = max(z_min, interfaces[i])
            bot = min(z_max, interfaces[i + 1])
            if bot > top:
                weights[i] = bot - top

    w_da = xr.DataArray(weights, coords={depth_dim: d_vals}, dims=[depth_dim])
    weighted_sum = (da_sub * w_da).sum(dim=depth_dim, skipna=True)
    norm = w_da.where(~da_sub.isnull()).sum(dim=depth_dim, skipna=True)
    return weighted_sum / norm.where(norm > 0)


def compute_tile_key(lat: float, lon: float) -> str:
    """Compute boundary-clamped concise tile key (e.g. '5_65', '7.5_67.5')."""
    lat_bin = min(max(0, math.floor((lat - LAT_MIN + 1e-9) / TILE_DEG)), MAX_LAT_BIN)
    lon_bin = min(max(0, math.floor((lon - LON_MIN + 1e-9) / TILE_DEG)), MAX_LON_BIN)
    t_lat = round(lat_bin * TILE_DEG + LAT_MIN, 4)
    t_lon = round(lon_bin * TILE_DEG + LON_MIN, 4)
    return f"{t_lat:g}_{t_lon:g}"


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance on Earth (R = 6371.0 km)."""
    r1, r2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2.0) ** 2 + math.cos(r1) * math.cos(r2) * math.sin(dlon / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


# ---------------------------------------------------------------------------
# Biotic-Abiotic Acquisition & Windows-Safe Cleanup
# ---------------------------------------------------------------------------


def rmtree_force(path: Path) -> None:
    """Delete directory tree robustly, clearing Windows read-only bits in .git."""
    if not path.exists():
        return

    def _on_error(func: Any, p: str, _exc_info: Any) -> None:
        os.chmod(p, stat.S_IWRITE)
        func(p)

    if "onexc" in inspect.signature(shutil.rmtree).parameters:
        shutil.rmtree(path, onexc=_on_error)
    else:
        shutil.rmtree(path, onerror=_on_error)


def verify_resolved_csv(csv_path: Path, expected_header: str) -> None:
    """Ensure CSV is resolved (not a Git LFS pointer) and matches expected schema header."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing required CSV: {csv_path}")
    size = csv_path.stat().st_size
    if size <= 1_000_000:
        raise ValueError(
            f"CSV {csv_path} is too small ({size} bytes) — likely an unresolved Git LFS pointer."
        )
    with csv_path.open("r", encoding="utf-8", errors="replace") as fh:
        first_line = fh.readline().strip()
    if first_line.startswith("version https://git-lfs.github.com/spec/v1"):
        raise ValueError(f"CSV {csv_path} is an unresolved Git LFS pointer.")
    if first_line != expected_header:
        raise ValueError(
            f"Unexpected header in {csv_path}: got {first_line!r}, expected {expected_header!r}"
        )


def acquire_biotic_abiotic(biotic_abiotic_dir: Path | None) -> tuple[Path, bool]:
    """
    Acquire Biotic-Abiotic CSVs either from user-supplied directory (not deleted)
    or by shallow-cloning hrishikesh1516/Biotic-Abiotic with selective Git LFS pull
    into $env:TEMP (with media.githubusercontent.com HTTPS fallback).
    Returns (directory_path, should_cleanup).
    """
    if biotic_abiotic_dir is not None:
        ba_dir = biotic_abiotic_dir.resolve()
        for fname, header in REQUIRED_CSVS.items():
            verify_resolved_csv(ba_dir / fname, header)
        print(f"[Biotic-Abiotic] Using local directory: {ba_dir}")
        return ba_dir, False

    tmpdir = Path(tempfile.mkdtemp(prefix="biotic_abiotic_"))
    print(f"[Biotic-Abiotic] Acquiring CSVs into temporary folder: {tmpdir}")
    try:
        env = os.environ.copy()
        env["GIT_LFS_SKIP_SMUDGE"] = "1"
        clone_cmd = ["git", "clone", "--depth", "1", BIOTIC_ABIOTIC_REPO, str(tmpdir)]
        res = subprocess.run(clone_cmd, env=env, capture_output=True, text=True)
        if res.returncode == 0:
            pull_cmd = [
                "git",
                "-C",
                str(tmpdir),
                "lfs",
                "pull",
                "--include=Copernicus_BGC_Quarterly.csv,ORCA_NPP_Quarterly_Indian_Coast.csv",
            ]
            pull_res = subprocess.run(pull_cmd, capture_output=True, text=True)
            if pull_res.returncode != 0:
                print(
                    f"[Biotic-Abiotic] git lfs pull warning (rc={pull_res.returncode}); "
                    "will verify / fallback to HTTPS."
                )
        else:
            print(
                f"[Biotic-Abiotic] git clone failed (rc={res.returncode}); "
                "falling back to direct HTTPS download."
            )

        for fname, header in REQUIRED_CSVS.items():
            fpath = tmpdir / fname
            try:
                verify_resolved_csv(fpath, header)
            except Exception:
                url = f"{BIOTIC_ABIOTIC_RAW_BASE}/{fname}"
                print(f"[Biotic-Abiotic] Downloading {fname} via HTTPS fallback...")
                urllib.request.urlretrieve(url, str(fpath))
                verify_resolved_csv(fpath, header)
            print(
                f"[Biotic-Abiotic] Verified {fname} ({fpath.stat().st_size:,} bytes)"
            )
        return tmpdir, True
    except Exception:
        rmtree_force(tmpdir)
        raise


# ---------------------------------------------------------------------------
# Grid Consolidation Loaders
# ---------------------------------------------------------------------------


def _extract_sorted_grid(
    lat_1d: np.ndarray,
    lon_1d: np.ndarray,
    mask_2d: np.ndarray,
    arrays_by_key: dict[str, np.ndarray],
) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    """Extract ocean cells where mask_2d is True, sorted ascending by (lat, lon)."""
    ii, jj = np.where(mask_2d)
    pt_lats = lat_1d[ii].astype(np.float64)
    pt_lons = lon_1d[jj].astype(np.float64)
    order = np.lexsort((pt_lons, pt_lats))
    ii = ii[order]
    jj = jj[order]
    pt_lats = pt_lats[order]
    pt_lons = pt_lons[order]

    out_arrays = {}
    for key, arr_3d in arrays_by_key.items():
        # arr_3d shape: (T, n_lat, n_lon) -> (N_pts, T)
        out_arrays[key] = np.ascontiguousarray(arr_3d[:, ii, jj].T, dtype=np.float64)
    return pt_lats, pt_lons, out_arrays


def load_phy_0083(workspace: Path) -> dict[str, Any]:
    """Grid 1: CMEMS High-Res Physics (thetao, so, 1993-2025, union 46,763 cells)."""
    print("[Grid 1/6] Loading phy_0083 (1993–2025)...")
    with xr.open_dataset(workspace / "cmems_phy_annual_5_to_50m.nc") as ds1:
        yrs1 = pd.to_datetime(ds1["time"].values).year.tolist()
        assert yrs1 == list(range(1993, 2024)), f"Unexpected phy yrs1: {yrs1[:3]}..{yrs1[-3:]}"
        lat_raw = ds1["latitude"].values.astype(np.float64)
        lon_raw = ds1["longitude"].values.astype(np.float64)
        thetao_1 = ds1["thetao"].values.astype(np.float64)
        so_1 = ds1["so"].values.astype(np.float64)

    with (
        xr.open_dataset(workspace / "test_phy_thetao_2024_2025.nc") as dst,
        xr.open_dataset(workspace / "test_phy_so_2024_2025.nc") as dss,
    ):
        assert np.allclose(dst["latitude"].values, lat_raw, atol=1e-4)
        assert np.allclose(dst["longitude"].values, lon_raw, atol=1e-4)
        assert np.allclose(dss["latitude"].values, lat_raw, atol=1e-4)
        assert np.allclose(dss["longitude"].values, lon_raw, atol=1e-4)

        t_ann = layer_weighted_depth_mean(dst["thetao"], "depth", 5.0, 50.0).resample(time="YE").mean()
        s_ann = layer_weighted_depth_mean(dss["so"], "depth", 5.0, 50.0).resample(time="YE").mean()
        yrs2_t = pd.to_datetime(t_ann["time"].values).year.tolist()
        yrs2_s = pd.to_datetime(s_ann["time"].values).year.tolist()
        assert yrs2_t == [2024, 2025] and yrs2_s == [2024, 2025]
        thetao_2 = t_ann.values.astype(np.float64)
        so_2 = s_ann.values.astype(np.float64)

    # Align by integer (i, j) index using canonical p1 coordinates
    thetao_full = np.concatenate([thetao_1, thetao_2], axis=0)
    so_full = np.concatenate([so_1, so_2], axis=0)
    union_mask = np.isfinite(thetao_full).any(axis=0) | np.isfinite(so_full).any(axis=0)
    assert int(union_mask.sum()) == 46763, f"Expected 46763 union cells, got {int(union_mask.sum())}"

    pt_lats, pt_lons, params = _extract_sorted_grid(
        lat_raw, lon_raw, union_mask, {"thetao": thetao_full, "so": so_full}
    )
    return {"lats": pt_lats, "lons": pt_lons, "params": params}


def load_bgc_025(workspace: Path, ba_dir: Path) -> dict[str, Any]:
    """Grid 2: CMEMS Biogeochemistry (ph, nppv, no3, po4, 5,254 cells)."""
    print("[Grid 2/6] Loading bgc_025 (ph, nppv, no3, po4)...")
    with xr.open_dataset(workspace / "cmems_ph_annual_5_to_50m.nc") as ds_ph:
        yrs_ph = pd.to_datetime(ds_ph["time"].values).year.tolist()
        assert yrs_ph == list(range(1993, 2026))
        lat_raw = ds_ph["latitude"].values.astype(np.float64)
        lon_raw = ds_ph["longitude"].values.astype(np.float64)
        ph_full = ds_ph["ph"].values.astype(np.float64)
        mask_ph = np.isfinite(ph_full).any(axis=0)
        assert int(mask_ph.sum()) == 5254

    with xr.open_dataset(workspace / "cmems_npp_annual.nc") as ds_npp:
        assert np.array_equal(ds_npp["latitude"].values.astype(np.float64), lat_raw)
        assert np.array_equal(ds_npp["longitude"].values.astype(np.float64), lon_raw)
        da_npp_1 = layer_weighted_depth_mean(ds_npp["nppv"], "depth", 5.0, 50.0)
        yrs_npp1 = pd.to_datetime(da_npp_1["time"].values).year.tolist()
        assert yrs_npp1 == list(range(1993, 2024))
        npp_1 = da_npp_1.values.astype(np.float64)

    with xr.open_dataset(workspace / "copernicus_reanalysis.nc") as ds_cop:
        ds_sub = ds_cop.sel(latitude=slice(LAT_MIN, LAT_MAX), longitude=slice(LON_MIN, LON_MAX))
        assert np.array_equal(ds_sub["latitude"].values.astype(np.float64), lat_raw)
        assert np.array_equal(ds_sub["longitude"].values.astype(np.float64), lon_raw)
        da_cop_ann = (
            layer_weighted_depth_mean(ds_sub["nppv"], "depth", 5.0, 50.0)
            .resample(time="YE")
            .mean()
        )
        cop_yrs = pd.to_datetime(da_cop_ann["time"].values).year
        sel_24_25 = np.isin(cop_yrs, [2024, 2025])
        assert cop_yrs[sel_24_25].tolist() == [2024, 2025]
        npp_2 = da_cop_ann.values[sel_24_25].astype(np.float64)

    npp_full = np.concatenate([npp_1, npp_2], axis=0)
    mask_npp = np.isfinite(npp_full).any(axis=0)
    assert np.array_equal(mask_ph, mask_npp), "bgc_025 ph and nppv 5-50 m masks diverged!"

    pt_lats, pt_lons, nc_params = _extract_sorted_grid(
        lat_raw, lon_raw, mask_ph, {"ph": ph_full, "nppv": npp_full}
    )

    # Biotic-Abiotic quarterly no3 & po4 (exact 5,254-cell parity)
    bgc_csv = ba_dir / "Copernicus_BGC_Quarterly.csv"
    bgc = pd.read_csv(bgc_csv, usecols=["time", "latitude", "longitude", "no3", "po4"])
    bgc["year"] = bgc["time"].str.slice(0, 4).astype(np.int32)
    bgc_years = list(range(2010, 2025))
    bgc_index = pd.MultiIndex.from_arrays(
        [pt_lats, pt_lons], names=["latitude", "longitude"]
    )
    no3_tbl = (
        bgc.groupby(["latitude", "longitude", "year"])["no3"]
        .mean()
        .unstack("year")
        .reindex(index=bgc_index, columns=bgc_years)
    )
    po4_tbl = (
        bgc.groupby(["latitude", "longitude", "year"])["po4"]
        .mean()
        .unstack("year")
        .reindex(index=bgc_index, columns=bgc_years)
    )
    assert not no3_tbl.isna().any().any(), "Unexpected NaN in bgc_025 no3 after reindex!"
    assert not po4_tbl.isna().any().any(), "Unexpected NaN in bgc_025 po4 after reindex!"

    nc_params["no3"] = np.ascontiguousarray(no3_tbl.to_numpy(dtype=np.float64))
    nc_params["po4"] = np.ascontiguousarray(po4_tbl.to_numpy(dtype=np.float64))
    return {"lats": pt_lats, "lons": pt_lons, "params": nc_params}


def load_sat_0042(workspace: Path) -> dict[str, Any]:
    """Grid 3: CMEMS 4 km Satellite NPP (1998-2023, native mg C m^-2 d^-1)."""
    print("[Grid 3/6] Loading sat_0042 (1998–2023)...")
    with xr.open_dataset(workspace / "cmems_sat_npp_annual.nc") as ds_sat:
        yrs = pd.to_datetime(ds_sat["time"].values).year.tolist()
        assert yrs == list(range(1998, 2024))
        lat_raw = ds_sat["latitude"].values.astype(np.float64)
        lon_raw = ds_sat["longitude"].values.astype(np.float64)
        pp_full = ds_sat["PP"].values.astype(np.float64)
        mask = np.isfinite(pp_full).any(axis=0)
        assert int(mask.sum()) == 185081, f"Expected 185081 sat cells, got {int(mask.sum())}"

    pt_lats, pt_lons, params = _extract_sorted_grid(
        lat_raw, lon_raw, mask, {"sat_pp": pp_full}
    )
    return {"lats": pt_lats, "lons": pt_lons, "params": params}


def load_orca_0167(ba_dir: Path) -> dict[str, Any]:
    """Grid 4: OSU CAFE VIIRS NPP from Biotic-Abiotic (2012-2024, Q1 only in 2024)."""
    print("[Grid 4/6] Loading orca_0167 (2012–2024)...")
    orca_csv = ba_dir / "ORCA_NPP_Quarterly_Indian_Coast.csv"
    orca = pd.read_csv(orca_csv, usecols=["time", "latitude", "longitude", "NPP"])
    orca["year"] = orca["time"].str.slice(0, 4).astype(np.int32)
    orca_years = list(range(2012, 2025))

    # Group on raw CSV float64 coordinates BEFORE any rounding
    npp_tbl = (
        orca.groupby(["latitude", "longitude", "year"])["NPP"]
        .mean()
        .unstack("year")
        .reindex(columns=orca_years)
        .sort_index()
    )
    assert len(npp_tbl) == 11814, f"Expected 11814 ORCA cells, got {len(npp_tbl)}"
    pt_lats = npp_tbl.index.get_level_values(0).to_numpy(dtype=np.float64)
    pt_lons = npp_tbl.index.get_level_values(1).to_numpy(dtype=np.float64)
    vals = np.ascontiguousarray(npp_tbl.to_numpy(dtype=np.float64))
    assert np.isfinite(vals).any(axis=1).all(), "ORCA cell with zero valid years!"
    return {"lats": pt_lats, "lons": pt_lons, "params": {"orca_npp": vals}}


def load_en4_100(workspace: Path) -> dict[str, Any]:
    """Grid 5: Met Office EN4 Physics (1900-2021, K -> C, PSU, 390 cells)."""
    print("[Grid 5/6] Loading en4_100 (1900–2021)...")
    with xr.open_dataset(workspace / "en4_annual_5_to_50m.nc") as ds_en4:
        yrs = pd.to_datetime(ds_en4["time"].values).year.tolist()
        assert yrs == list(range(1900, 2022))
        lat_raw = ds_en4["latitude"].values.astype(np.float64)
        lon_raw = ds_en4["longitude"].values.astype(np.float64)
        temp_full = ds_en4["temperature"].values.astype(np.float64) - 273.15
        sal_full = ds_en4["salinity"].values.astype(np.float64)
        mask = np.isfinite(temp_full).any(axis=0) | np.isfinite(sal_full).any(axis=0)
        assert int(mask.sum()) == 390, f"Expected 390 EN4 cells, got {int(mask.sum())}"

    pt_lats, pt_lons, params = _extract_sorted_grid(
        lat_raw, lon_raw, mask, {"en4_temp": temp_full, "en4_sal": sal_full}
    )
    return {"lats": pt_lats, "lons": pt_lons, "params": params}


def load_cmip6_100(workspace: Path) -> dict[str, Any]:
    """Grid 6: CMIP6 Ensemble NPP (1950-2009 & 2015-2025, 351 ocean cells)."""
    print("[Grid 6/6] Loading cmip6_100 (1950–2009, 2015–2025)...")
    with xr.open_dataset(workspace / "cmip6_ensemble_npp_1950_2025.nc") as ds_cmip:
        da_cmip = layer_weighted_depth_mean(ds_cmip["intpp"], "depth", 5.0, 50.0) * 10.0
        yrs = pd.to_datetime(da_cmip["time"].values).year.tolist()
        expected_yrs = list(range(1950, 2010)) + list(range(2015, 2026))
        assert yrs == expected_yrs, f"Unexpected CMIP6 years: len={len(yrs)}"
        lat_raw = da_cmip["latitude"].values.astype(np.float64)
        lon_raw = da_cmip["longitude"].values.astype(np.float64)
        vals_full = da_cmip.values.astype(np.float64)

    modern_idx = np.array(yrs) >= 2015
    ocean_mask = np.isfinite(vals_full[modern_idx]).any(axis=0)
    assert int(ocean_mask.sum()) == 351, f"Expected 351 CMIP6 ocean cells, got {int(ocean_mask.sum())}"

    pt_lats, pt_lons, params = _extract_sorted_grid(
        lat_raw, lon_raw, ocean_mask, {"cmip6_npp": vals_full}
    )
    assert np.isfinite(params["cmip6_npp"]).all(), "Unexpected NaN in masked CMIP6 ocean cells!"
    return {"lats": pt_lats, "lons": pt_lons, "params": params}


# ---------------------------------------------------------------------------
# Serialization Helpers
# ---------------------------------------------------------------------------


def _serialize_json(obj: Any) -> bytes:
    """Compact UTF-8 JSON with NaN/Infinity strictly forbidden."""
    return json.dumps(
        obj, separators=(",", ":"), allow_nan=False, ensure_ascii=False
    ).encode("utf-8")


def _format_series_row(row: np.ndarray, decimals: int) -> list[float | None]:
    """Round finite values to `decimals` and emit None (JSON null) for NaN."""
    if np.isfinite(row).all():
        rounded = np.round(row, decimals)
        # Normalize -0.0 to 0.0
        rounded[rounded == 0.0] = 0.0
        return rounded.tolist()
    out: list[float | None] = []
    for v in row:
        if math.isfinite(float(v)):
            r = round(float(v), decimals)
            out.append(0.0 if r == 0.0 else r)
        else:
            out.append(None)
    return out


def write_lookup_data(
    output_dir: Path, raw_grids: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Package consolidated grids into manifest.json, coords_*.json, and tiles/."""
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    tiles_root = output_dir / "tiles"
    tiles_root.mkdir(parents=True, exist_ok=True)

    dec_map = {p["key"]: p["decimals"] for p in PARAM_SPECS}
    grid_params: dict[str, list[str]] = {gid: [] for gid in GRID_META}
    for p in PARAM_SPECS:
        grid_params[p["grid_id"]].append(p["key"])

    grids_manifest: dict[str, Any] = {}
    for gid, meta in GRID_META.items():
        gdata = raw_grids[gid]
        raw_lats = gdata["lats"]
        raw_lons = gdata["lons"]
        pt_count = len(raw_lats)

        rounded_lats = [round(float(x), 4) for x in raw_lats]
        rounded_lons = [round(float(x), 4) for x in raw_lons]
        # Verify strict ascending lexicographical order after 4-decimal rounding
        for i in range(pt_count - 1):
            assert (rounded_lats[i], rounded_lons[i]) < (
                rounded_lats[i + 1],
                rounded_lons[i + 1],
            ), f"{gid}: non-ascending/duplicate rounded coords at {i}"

        tile_keys = [
            compute_tile_key(lat_r, lon_r)
            for lat_r, lon_r in zip(rounded_lats, rounded_lons)
        ]

        coords_obj = {
            "grid_id": gid,
            "lats": rounded_lats,
            "lons": rounded_lons,
            "tiles": tile_keys,
        }
        (output_dir / f"coords_{gid}.json").write_bytes(_serialize_json(coords_obj))

        # Group points into tiles
        tile_points: dict[str, dict[str, dict[str, list[float | None]]]] = {}
        pkeys = grid_params[gid]
        formatted_arrays = {
            pk: [
                _format_series_row(gdata["params"][pk][idx], dec_map[pk])
                for idx in range(pt_count)
            ]
            for pk in pkeys
        }

        for idx in range(pt_count):
            tkey = tile_keys[idx]
            bucket = tile_points.get(tkey)
            if bucket is None:
                bucket = {}
                tile_points[tkey] = bucket
            bucket[str(idx)] = {pk: formatted_arrays[pk][idx] for pk in pkeys}

        grid_tile_dir = tiles_root / gid
        grid_tile_dir.mkdir(parents=True, exist_ok=True)
        for tkey, pts_dict in tile_points.items():
            tile_obj = {
                "grid_id": gid,
                "tile_key": tkey,
                "points": pts_dict,
            }
            (grid_tile_dir / f"{tkey}.json").write_bytes(_serialize_json(tile_obj))

        grids_manifest[gid] = {
            "id": meta["id"],
            "label": meta["label"],
            "resolution_deg": meta["resolution_deg"],
            "point_count": pt_count,
            "coords_file": f"lookup_data/coords_{gid}.json",
            "tile_dir": f"lookup_data/tiles/{gid}",
        }
        print(
            f"[Packaged] {gid}: {pt_count:,} pts across {len(tile_points)} tiles "
            f"(coords={((output_dir / f'coords_{gid}.json').stat().st_size):,} B)"
        )

    manifest_obj = {
        "version": "1.0",
        "region": {
            "lat_min": LAT_MIN,
            "lat_max": LAT_MAX,
            "lon_min": LON_MIN,
            "lon_max": LON_MAX,
        },
        "tile_deg": TILE_DEG,
        "all_years": list(range(1900, 2026)),
        "primary_grid": "phy_0083",
        "grids": grids_manifest,
        "parameters": PARAM_SPECS,
        "presets": PRESETS,
    }
    (output_dir / "manifest.json").write_bytes(_serialize_json(manifest_obj))
    return manifest_obj


# ---------------------------------------------------------------------------
# Built-In Post-Generation Self-Verification Suite
# ---------------------------------------------------------------------------


def _reject_nan_inf(constant: str) -> Any:
    raise ValueError(f"Forbidden JSON constant encountered: {constant!r}")


def _strict_load_json(path: Path) -> Any:
    raw = path.read_text(encoding="utf-8")
    return json.loads(raw, parse_constant=_reject_nan_inf)


def _select_stratified_indices(
    gdata: dict[str, Any], lats_r: list[float], lons_r: list[float], grid_id: str
) -> list[int]:
    """Select >= 15 stratified indices per grid (extremes, presets, min/max, atolls, random)."""
    n = len(lats_r)
    chosen: set[int] = {0, n - 1, n // 2}

    # Preset snaps (select up to 5 distributed presets)
    for preset in PRESETS[::2]:
        best_idx = min(
            range(n),
            key=lambda i: haversine_km(preset["lat"], preset["lon"], lats_r[i], lons_r[i]),
        )
        chosen.add(best_idx)

    # Min / max value locations for first parameter
    first_arr = next(iter(gdata["params"].values()))
    row_means = np.nanmean(first_arr, axis=1)
    chosen.add(int(np.nanargmin(row_means)))
    chosen.add(int(np.nanargmax(row_means)))

    # For phy_0083, include at least 2 of the 8 atoll boundary cells (partial-epoch NaNs)
    if grid_id == "phy_0083":
        partial_idxs = np.where(np.isnan(first_arr).any(axis=1))[0]
        assert len(partial_idxs) == 8, f"Expected 8 atoll boundary cells, got {len(partial_idxs)}"
        for idx in partial_idxs[:4]:
            chosen.add(int(idx))

    # For orca_0167, include at least 2 coastal cells with missing years
    if grid_id == "orca_0167":
        partial_idxs = np.where(np.isnan(first_arr).any(axis=1))[0]
        assert len(partial_idxs) > 0
        for idx in partial_idxs[:3]:
            chosen.add(int(idx))

    # Deterministic random sample to guarantee >= 15 points
    rng = np.random.default_rng(seed=2025)
    while len(chosen) < min(20, n):
        chosen.add(int(rng.integers(0, n)))

    return sorted(chosen)


def verify_lookup_data(
    output_dir: Path, raw_sources_dict: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """
    Independently verify all generated lookup_data/ assets:
      1. Every file < 5 MiB (5,242,880 B), zero NaN/Infinity in any JSON file.
      2. Manifest contract (exact 6 grids, 11 parameters, >= 8 presets).
      3. 1-to-1 coords <-> tiles bijection, lexicographic sort, bounds check,
         list lengths match param.years, and >= 1 finite value per cell.
      4. >= 15 stratified raw-source round-trip checks per grid in both
         single-year and complete time-range mean modes within rounding tolerance.
    """
    print("\n[Verify] Running post-generation verification suite...")
    all_files = sorted(p for p in output_dir.rglob("*") if p.is_file())
    assert len(all_files) > 0, f"No files found in {output_dir}"

    total_bytes = 0
    total_zlib = 0
    max_file_bytes = 0
    max_file_name = ""

    # 1. File Size & Strict JSON Gate
    for fpath in all_files:
        raw_bytes = fpath.read_bytes()
        sz = len(raw_bytes)
        assert sz < MAX_FILE_BYTES, f"File exceeds 5 MiB limit: {fpath} ({sz} B)"
        total_bytes += sz
        total_zlib += len(zlib.compress(raw_bytes, level=9))
        if sz > max_file_bytes:
            max_file_bytes = sz
            max_file_name = str(fpath.relative_to(output_dir))
        json.loads(raw_bytes.decode("utf-8"), parse_constant=_reject_nan_inf)

    # 2. Manifest Contract Gate
    manifest = _strict_load_json(output_dir / "manifest.json")
    expected_grids = {"phy_0083", "bgc_025", "sat_0042", "orca_0167", "en4_100", "cmip6_100"}
    assert set(manifest["grids"].keys()) == expected_grids
    expected_params = {
        "thetao", "so", "ph", "no3", "po4", "nppv",
        "sat_pp", "orca_npp", "en4_temp", "en4_sal", "cmip6_npp",
    }
    param_by_key = {p["key"]: p for p in manifest["parameters"]}
    assert set(param_by_key.keys()) == expected_params
    assert len(manifest["presets"]) >= 8
    assert manifest["all_years"] == list(range(1900, 2026))

    grid_params: dict[str, list[dict[str, Any]]] = {gid: [] for gid in expected_grids}
    for p in manifest["parameters"]:
        grid_params[p["grid_id"]].append(p)

    # 3 & 4. Per-grid bijection + round-trip checks
    summary_stats: dict[str, Any] = {}
    total_roundtrip_checks = 0
    max_observed_err = 0.0

    for gid in sorted(expected_grids):
        gmeta = manifest["grids"][gid]
        pt_count = gmeta["point_count"]
        coords = _strict_load_json(output_dir / f"coords_{gid}.json")
        lats = coords["lats"]
        lons = coords["lons"]
        tiles = coords["tiles"]

        assert coords["grid_id"] == gid
        assert len(lats) == len(lons) == len(tiles) == pt_count

        # Lexicographic sort & domain bounds check
        for i in range(pt_count):
            assert LAT_MIN <= lats[i] <= LAT_MAX, f"{gid} lat out of bounds: {lats[i]}"
            assert LON_MIN <= lons[i] <= LON_MAX, f"{gid} lon out of bounds: {lons[i]}"
            if i + 1 < pt_count:
                assert (lats[i], lons[i]) <= (lats[i + 1], lons[i + 1]), (
                    f"{gid} unsorted at {i}"
                )

        # Load all tiles & verify 1-to-1 bijection
        seen_indices: set[int] = set()
        tile_cache: dict[str, dict[str, Any]] = {}
        tile_dir = output_dir / "tiles" / gid
        tile_files = sorted(tile_dir.glob("*.json"))
        gparams = grid_params[gid]
        expected_pkeys = {p["key"] for p in gparams}

        for tpath in tile_files:
            tdata = _strict_load_json(tpath)
            tkey = tpath.stem
            assert tdata["grid_id"] == gid
            assert tdata["tile_key"] == tkey
            tile_cache[tkey] = tdata["points"]

            for idx_str, pvals in tdata["points"].items():
                idx = int(idx_str)
                assert idx not in seen_indices, f"{gid} duplicate index {idx}"
                seen_indices.add(idx)
                assert tiles[idx] == tkey, (
                    f"{gid} index {idx} in tile {tkey}, coords says {tiles[idx]}"
                )
                assert set(pvals.keys()) == expected_pkeys
                has_finite = False
                for p in gparams:
                    arr = pvals[p["key"]]
                    assert len(arr) == len(p["years"]), (
                        f"{gid} {p['key']} length mismatch at idx {idx}"
                    )
                    for val in arr:
                        if val is not None:
                            assert isinstance(val, (int, float)) and math.isfinite(val)
                            has_finite = True
                assert has_finite, f"{gid} point {idx} has zero finite values!"

        assert seen_indices == set(range(pt_count)), (
            f"{gid} bijection mismatch: seen={len(seen_indices)} vs expected={pt_count}"
        )

        # Stratified raw-source round-trip checks
        graw = raw_sources_dict[gid]
        sample_idxs = _select_stratified_indices(graw, lats, lons, gid)
        assert len(sample_idxs) >= 15

        grid_max_err = 0.0
        grid_checks = 0

        for idx in sample_idxs:
            tkey = tiles[idx]
            pt_obj = tile_cache[tkey][str(idx)]

            for p in gparams:
                pk = p["key"]
                dec = p["decimals"]
                tol = 0.5 * (10.0 ** (-dec)) + 1e-9
                yrs = p["years"]
                json_series = pt_obj[pk]
                raw_series = graw["params"][pk][idx]

                # Check start_year, mid_year, end_year in Single-Year mode
                year_positions = sorted({0, len(yrs) // 2, len(yrs) - 1})
                for y_pos in year_positions:
                    j_val = json_series[y_pos]
                    r_val = float(raw_series[y_pos])
                    if math.isnan(r_val):
                        assert j_val is None, (
                            f"{gid}.{pk}[{idx}] yr={yrs[y_pos]}: expected null, got {j_val}"
                        )
                    else:
                        assert j_val is not None, (
                            f"{gid}.{pk}[{idx}] yr={yrs[y_pos]}: expected {r_val}, got null"
                        )
                        err = abs(float(j_val) - r_val)
                        assert err <= tol, (
                            f"{gid}.{pk}[{idx}] yr={yrs[y_pos]} err={err} > tol={tol}"
                        )
                        grid_max_err = max(grid_max_err, err)
                    grid_checks += 1

                # Check Complete Time-Range Mean mode
                j_non_null = [float(v) for v in json_series if v is not None]
                r_valid = raw_series[np.isfinite(raw_series)]
                assert len(j_non_null) == len(r_valid), (
                    f"{gid}.{pk}[{idx}] valid count mismatch: {len(j_non_null)} vs {len(r_valid)}"
                )
                if len(r_valid) > 0:
                    j_mean = sum(j_non_null) / len(j_non_null)
                    r_mean = float(np.mean(r_valid))
                    mean_err = abs(j_mean - r_mean)
                    assert mean_err <= tol, (
                        f"{gid}.{pk}[{idx}] mean err={mean_err} > tol={tol}"
                    )
                    grid_max_err = max(grid_max_err, mean_err)
                grid_checks += 1

        total_roundtrip_checks += grid_checks
        max_observed_err = max(max_observed_err, grid_max_err)
        grid_bytes = sum(
            p.stat().st_size for p in tile_files
        ) + (output_dir / f"coords_{gid}.json").stat().st_size
        grid_zlib = sum(
            len(zlib.compress(p.read_bytes(), level=9)) for p in tile_files
        ) + len(zlib.compress((output_dir / f"coords_{gid}.json").read_bytes(), level=9))

        summary_stats[gid] = {
            "point_count": pt_count,
            "tile_count": len(tile_files),
            "uncompressed_bytes": grid_bytes,
            "zlib_bytes": grid_zlib,
            "sampled_points": len(sample_idxs),
            "roundtrip_checks": grid_checks,
            "max_abs_err": grid_max_err,
        }
        print(
            f"[Verify PASS] {gid}: {pt_count:,} pts, {len(tile_files)} tiles, "
            f"{grid_checks} round-trip checks (max_err={grid_max_err:.2e}), "
            f"{grid_bytes / (1024**2):.2f} MiB raw / {grid_zlib / (1024**2):.2f} MiB zlib"
        )

    overall = {
        "file_count": len(all_files),
        "total_uncompressed_bytes": total_bytes,
        "total_zlib_bytes": total_zlib,
        "max_single_file_name": max_file_name,
        "max_single_file_bytes": max_file_bytes,
        "total_roundtrip_checks": total_roundtrip_checks,
        "max_observed_err": max_observed_err,
        "grids": summary_stats,
    }
    print(
        f"[Verify COMPLETE] {len(all_files)} files | "
        f"Total: {total_bytes / (1024**2):.2f} MiB raw / {total_zlib / (1024**2):.2f} MiB zlib | "
        f"Max file: {max_file_name} ({max_file_bytes / (1024**2):.3f} MiB < 5 MiB) | "
        f"{total_roundtrip_checks} round-trip checks passed (max_err={max_observed_err:.2e})"
    )
    return overall


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Consolidate coastal India environmental datasets into tiled static JSON."
    )
    parser.add_argument(
        "--workspace-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Path to workspace directory containing local NetCDF files.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory for static assets (default: <workspace-dir>/lookup_data).",
    )
    parser.add_argument(
        "--biotic-abiotic-dir",
        type=Path,
        default=None,
        help="Optional local clone of hrishikesh1516/Biotic-Abiotic (will NOT be deleted).",
    )
    args = parser.parse_args()

    workspace = args.workspace_dir.resolve()
    output_dir = (
        args.output_dir.resolve() if args.output_dir else workspace / "lookup_data"
    )

    t0 = time.perf_counter()
    ba_dir, should_cleanup = acquire_biotic_abiotic(args.biotic_abiotic_dir)
    try:
        raw_grids = {
            "phy_0083": load_phy_0083(workspace),
            "bgc_025": load_bgc_025(workspace, ba_dir),
            "sat_0042": load_sat_0042(workspace),
            "orca_0167": load_orca_0167(ba_dir),
            "en4_100": load_en4_100(workspace),
            "cmip6_100": load_cmip6_100(workspace),
        }
        write_lookup_data(output_dir, raw_grids)
        verify_lookup_data(output_dir, raw_grids)
    finally:
        if should_cleanup:
            rmtree_force(ba_dir)
            print(f"[Cleanup] Removed temporary Biotic-Abiotic clone: {ba_dir}")

    elapsed = time.perf_counter() - t0
    print(f"[Done] Pipeline finished cleanly in {elapsed:.2f} s.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
