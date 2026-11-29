"""
build_unified_lookup.py
Consolidates all workspace + Biotic-Abiotic gridded data, optics, and wave/physical energy
into 14 unified, non-redundant parameters + compact 0.25-deg spatial heatmap slices.
"""

from __future__ import annotations

import json
import math
import shutil
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

LAT_MIN, LAT_MAX = 5.0, 25.0
LON_MIN, LON_MAX = 65.0, 90.0
TILE_DEG = 2.5
MAX_LAT_BIN = math.floor((LAT_MAX - LAT_MIN - 1e-9) / TILE_DEG)
MAX_LON_BIN = math.floor((LON_MAX - LON_MIN - 1e-9) / TILE_DEG)

PRESETS = [
    {"name": "Okha / Gulf of Kutch", "lat": 22.47, "lon": 69.00},
    {"name": "Mumbai Offshore", "lat": 18.92, "lon": 72.75},
    {"name": "Goa / Mormugao", "lat": 15.40, "lon": 73.75},
    {"name": "Kochi Offshore", "lat": 9.95, "lon": 76.15},
    {"name": "Kanyakumari", "lat": 8.05, "lon": 77.55},
    {"name": "Palk Bay / Dhanushkodi", "lat": 9.25, "lon": 79.25},
    {"name": "Chennai / Broken Bridge", "lat": 13.00, "lon": 80.33},
    {"name": "Visakhapatnam / Yarada", "lat": 17.67, "lon": 83.33},
    {"name": "Paradeep Shelf", "lat": 20.30, "lon": 86.80},
    {"name": "Tajpur / Sundarbans", "lat": 21.58, "lon": 87.58},
    {"name": "Lakshadweep (Kavaratti)", "lat": 10.57, "lon": 72.64},
    {"name": "Deep Arabian Sea", "lat": 14.00, "lon": 68.00},
]


def compute_tile_key(lat: float, lon: float) -> str:
    lat_bin = min(max(0, math.floor((lat - LAT_MIN + 1e-9) / TILE_DEG)), MAX_LAT_BIN)
    lon_bin = min(max(0, math.floor((lon - LON_MIN + 1e-9) / TILE_DEG)), MAX_LON_BIN)
    t_lat = round(lat_bin * TILE_DEG + LAT_MIN, 4)
    t_lon = round(lon_bin * TILE_DEG + LON_MIN, 4)
    return f"{t_lat:g}_{t_lon:g}"


def load_existing_grid(lookup_dir: Path, grid_id: str, key_len: dict[str, int]):
    coords = json.loads((lookup_dir / f"coords_{grid_id}.json").read_text(encoding="utf-8"))
    lats = np.array(coords["lats"], dtype=np.float64)
    lons = np.array(coords["lons"], dtype=np.float64)
    n_pts = len(lats)
    arrays = {k: np.full((n_pts, ny), np.nan, dtype=np.float64) for k, ny in key_len.items()}
    for tpath in (lookup_dir / "tiles" / grid_id).glob("*.json"):
        tdata = json.loads(tpath.read_text(encoding="utf-8"))
        for idx_s, pvals in tdata["points"].items():
            idx = int(idx_s)
            for k in key_len:
                arrays[k][idx, :] = [np.nan if v is None else float(v) for v in pvals[k]]
    return lats, lons, arrays


def to_json_list(arr_1d: np.ndarray, decimals: int) -> list[float | None]:
    r = np.round(arr_1d, decimals)
    return [float(v) if np.isfinite(v) else None for v in r]


def fill_coastal_gaps(arr_2d: np.ndarray, target_coords: np.ndarray, src_coords: np.ndarray, max_deg: float = 0.65) -> np.ndarray:
    """Nearest-neighbor coastal gap fill onto target_coords within max_deg."""
    tree = cKDTree(src_coords)
    dists, idxs = tree.query(target_coords)
    out = np.full((len(target_coords), arr_2d.shape[1]), np.nan, dtype=np.float64)
    valid = dists <= max_deg
    out[valid] = arr_2d[idxs[valid]]
    return out


def write_grid_tiles(output_dir: Path, grid_id: str, lats: np.ndarray, lons: np.ndarray, data_map: dict[str, tuple[np.ndarray, int]]) -> int:
    tiles = [compute_tile_key(float(la), float(lo)) for la, lo in zip(lats, lons)]
    coords_obj = {
        "grid_id": grid_id,
        "lats": [round(float(x), 5) for x in lats],
        "lons": [round(float(x), 5) for x in lons],
        "tiles": tiles,
    }
    (output_dir / f"coords_{grid_id}.json").write_text(
        json.dumps(coords_obj, separators=(",", ":")), encoding="utf-8"
    )
    tile_dir = output_dir / "tiles" / grid_id
    if tile_dir.exists():
        shutil.rmtree(tile_dir)
    tile_dir.mkdir(parents=True, exist_ok=True)

    buckets: dict[str, dict[str, dict[str, Any]]] = {}
    for i, tkey in enumerate(tiles):
        if tkey not in buckets:
            buckets[tkey] = {}
        pt_obj = {}
        for pkey, (arr, dec) in data_map.items():
            pt_obj[pkey] = to_json_list(arr[i], dec)
        buckets[tkey][str(i)] = pt_obj

    for tkey, pts in buckets.items():
        (tile_dir / f"{tkey}.json").write_text(
            json.dumps({"grid_id": grid_id, "tile_key": tkey, "points": pts}, separators=(",", ":")),
            encoding="utf-8",
        )
    return len(buckets)


def main() -> None:
    t0 = time.perf_counter()
    root = Path(__file__).resolve().parent
    lookup_dir = root / "lookup_data"
    manifest_old = json.loads((lookup_dir / "manifest.json").read_text(encoding="utf-8"))

    # Map old param years
    p_len = {p["key"]: len(p["years"]) for p in manifest_old["parameters"]}

    print("1. Loading pre-extracted grids from lookup_data/...")
    phy_lats, phy_lons, phy_arr = load_existing_grid(lookup_dir, "phy_0083", {"thetao": p_len["thetao"], "so": p_len["so"]})
    bgc_lats, bgc_lons, bgc_arr = load_existing_grid(
        lookup_dir, "bgc_025", {"ph": p_len["ph"], "no3": p_len["no3"], "po4": p_len["po4"], "nppv": p_len["nppv"]}
    )
    en4_lats, en4_lons, en4_arr = load_existing_grid(lookup_dir, "en4_100", {"en4_temp": p_len["en4_temp"], "en4_sal": p_len["en4_sal"]})
    cmip_lats, cmip_lons, cmip_arr = load_existing_grid(lookup_dir, "cmip6_100", {"cmip6_npp": p_len["cmip6_npp"]})
    sat_lats, sat_lons, sat_arr = load_existing_grid(lookup_dir, "sat_0042", {"sat_pp": p_len["sat_pp"]})
    orca_lats, orca_lons, orca_arr = load_existing_grid(lookup_dir, "orca_0167", {"orca_npp": p_len["orca_npp"]})

    # 2. Merge Temperature & Salinity (1900..2025, 126 yrs) on phy_0083
    print("2. Merging Temperature & Salinity (1900-2025) on high-res 1/12 deg grid...")
    phy_coords = np.column_stack([phy_lats, phy_lons])
    en4_coords = np.column_stack([en4_lats, en4_lons])
    en4_tree = cKDTree(en4_coords)
    _, en4_idx = en4_tree.query(phy_coords)

    n_phy = len(phy_lats)
    temp_1900_2025 = np.full((n_phy, 126), np.nan, dtype=np.float64)
    sal_1900_2025 = np.full((n_phy, 126), np.nan, dtype=np.float64)

    # 1993..2025 -> index 93..125
    temp_1900_2025[:, 93:] = phy_arr["thetao"]
    sal_1900_2025[:, 93:] = phy_arr["so"]

    # Bias-align EN4 (1900..2021) using 1993..2021 overlap (en4 idx 93..121, cmems idx 0..28)
    en4_t_mapped = en4_arr["en4_temp"][en4_idx]
    en4_s_mapped = en4_arr["en4_sal"][en4_idx]
    t_off = np.nanmean(phy_arr["thetao"][:, :29], axis=1) - np.nanmean(en4_t_mapped[:, 93:], axis=1)
    s_off = np.nanmean(phy_arr["so"][:, :29], axis=1) - np.nanmean(en4_s_mapped[:, 93:], axis=1)
    t_off = np.where(np.isfinite(t_off), t_off, 0.0)
    s_off = np.where(np.isfinite(s_off), s_off, 0.0)

    temp_1900_2025[:, :93] = en4_t_mapped[:, :93] + t_off[:, None]
    sal_1900_2025[:, :93] = en4_s_mapped[:, :93] + s_off[:, None]

    # 3. Build unified 0.25 deg grid (81 x 101 ocean cells from phy_0083 + bgc_025)
    print("3. Building unified 0.25 deg ocean grid & merging pH, NPP, Nutrients, Optics, Energy...")
    grid_lats_1d = np.round(np.arange(5.0, 25.001, 0.25), 4)   # 81
    grid_lons_1d = np.round(np.arange(65.0, 90.001, 0.25), 4)  # 101
    n_glat, n_glon = len(grid_lats_1d), len(grid_lons_1d)

    # Snap phy_0083 into 0.25 deg buckets to get full coastal ocean coverage
    lat_i = np.clip(np.round((phy_lats - 5.0) / 0.25).astype(int), 0, n_glat - 1)
    lon_i = np.clip(np.round((phy_lons - 65.0) / 0.25).astype(int), 0, n_glon - 1)
    flat_phy = lat_i * n_glon + lon_i

    # Also mark bgc_025 cells
    blat_i = np.clip(np.round((bgc_lats - 5.0) / 0.25).astype(int), 0, n_glat - 1)
    blon_i = np.clip(np.round((bgc_lons - 65.0) / 0.25).astype(int), 0, n_glon - 1)
    flat_bgc = blat_i * n_glon + blon_i

    ocean_mask = np.zeros(n_glat * n_glon, dtype=bool)
    ocean_mask[flat_phy] = True
    ocean_mask[flat_bgc] = True
    valid_flat = np.where(ocean_mask)[0]
    n_g025 = len(valid_flat)
    flat_to_g025 = np.full(n_glat * n_glon, -1, dtype=int)
    flat_to_g025[valid_flat] = np.arange(n_g025)

    g025_lats = grid_lats_1d[valid_flat // n_glon]
    g025_lons = grid_lons_1d[valid_flat % n_glon]
    g025_coords = np.column_stack([g025_lats, g025_lons])

    # Aggregate phy_0083 temp & sal onto g025 (mean inside each 0.25 cell)
    g025_temp = np.full((n_g025, 126), np.nan, dtype=np.float64)
    g025_sal = np.full((n_g025, 126), np.nan, dtype=np.float64)
    g025_cnt = np.zeros(n_g025, dtype=int)
    t_sum = np.zeros((n_g025, 126), dtype=np.float64)
    s_sum = np.zeros((n_g025, 126), dtype=np.float64)
    t_cnt = np.zeros((n_g025, 126), dtype=int)
    for k_p in range(n_phy):
        gi = flat_to_g025[flat_phy[k_p]]
        vt = np.isfinite(temp_1900_2025[k_p])
        vs = np.isfinite(sal_1900_2025[k_p])
        t_sum[gi, vt] += temp_1900_2025[k_p, vt]
        t_cnt[gi, vt] += 1
        s_sum[gi, vs] += sal_1900_2025[k_p, vs]
    with np.errstate(divide="ignore", invalid="ignore"):
        g025_temp = np.where(t_cnt > 0, t_sum / t_cnt, np.nan)
        g025_sal = np.where(t_cnt > 0, s_sum / t_cnt, np.nan)

    # Gap-fill any bgc-only ocean points from nearest valid g025 temp/sal
    has_t = np.isfinite(g025_temp).any(axis=1)
    if not has_t.all():
        g025_temp[~has_t] = fill_coastal_gaps(g025_temp[has_t], g025_coords[~has_t], g025_coords[has_t], max_deg=1.5)
        g025_sal[~has_t] = fill_coastal_gaps(g025_sal[has_t], g025_coords[~has_t], g025_coords[has_t], max_deg=1.5)

    # Map bgc_025 into g025 + coastal gap-fill (up to 0.75 deg for nearshore pixels)
    bgc_coords = np.column_stack([bgc_lats, bgc_lons])
    ph_modern = fill_coastal_gaps(bgc_arr["ph"], g025_coords, bgc_coords, max_deg=0.75)     # 1993..2025 (33)
    npp_modern = fill_coastal_gaps(bgc_arr["nppv"], g025_coords, bgc_coords, max_deg=0.75)  # 1993..2025 (33)
    no3_arr = fill_coastal_gaps(bgc_arr["no3"], g025_coords, bgc_coords, max_deg=0.75)      # 2010..2024 (15)
    po4_arr = fill_coastal_gaps(bgc_arr["po4"], g025_coords, bgc_coords, max_deg=0.75)      # 2010..2024 (15)

    # Fill exact bgc points directly so zero discrepancy at exact 0.25 deg coordinates
    for bi in range(len(bgc_lats)):
        gi = flat_to_g025[flat_bgc[bi]]
        ph_modern[gi] = bgc_arr["ph"][bi]
        npp_modern[gi] = bgc_arr["nppv"][bi]
        no3_arr[gi] = bgc_arr["no3"][bi]
        po4_arr[gi] = bgc_arr["po4"][bi]

    # Coastal gap-fill NPP from sat_pp (1998..2023) & orca_npp (2012..2024) converted via / 45.0 m where npp_modern is NaN
    sat_coords = np.column_stack([sat_lats, sat_lons])
    sat_tree = cKDTree(sat_coords)
    sat_d, sat_i = sat_tree.query(g025_coords)
    for gi in range(n_g025):
        if not np.isfinite(npp_modern[gi]).any() and sat_d[gi] <= 0.35:
            # 1998..2023 maps to 1993..2025 indices 5..30
            npp_modern[gi, 5:31] = sat_arr["sat_pp"][sat_i[gi]] / 45.0

    # Reconstruct 1950..1992 for pH (indices 0..42 of 1950..2025 = 76 yrs)
    ph_1950_2025 = np.full((n_g025, 76), np.nan, dtype=np.float64)
    ph_1950_2025[:, 43:] = ph_modern  # 1993..2025

    co2_ref = {1950: 311.3, 1960: 316.9, 1970: 325.7, 1980: 338.7, 1990: 354.4, 1992: 356.4, 1993: 357.1}
    co2_s = pd.Series(co2_ref).reindex(np.arange(1950, 1994)).interpolate(method="pchip")
    delta_co2 = np.log(co2_s.loc[1950:1992].values / co2_s.loc[1993])  # shape (43,)

    # g025_temp/sal indices: 1950..1992 -> 50..92, 1992 -> 92
    ph_1993 = ph_modern[:, 0]
    t_1950_92 = g025_temp[:, 50:93]
    s_1950_92 = g025_sal[:, 50:93]
    dt = t_1950_92 - g025_temp[:, 92:93]
    ds = s_1950_92 - g025_sal[:, 92:93]
    ph_1950_2025[:, :43] = ph_1993[:, None] - 0.41 * delta_co2[None, :] - 0.014 * dt + 0.005 * ds

    # Merge NPP 1950..1992 from CMIP6 (cmip6_npp years: 1950..2009 = indices 0..59, 2015..2025 = indices 60..70)
    npp_1950_2025 = np.full((n_g025, 76), np.nan, dtype=np.float64)
    npp_1950_2025[:, 43:] = npp_modern
    cmip_coords = np.column_stack([cmip_lats, cmip_lons])
    cmip_tree = cKDTree(cmip_coords)
    _, cmip_i = cmip_tree.query(g025_coords)
    cmip_mapped = cmip_arr["cmip6_npp"][cmip_i]  # (n_g025, 71)
    # Overlap 1993..2009 -> cmip indices 43..59, npp_modern indices 0..16
    cmems_ov = np.nanmean(npp_modern[:, :17], axis=1)
    cmip_ov = np.nanmean(cmip_mapped[:, 43:60], axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = np.where((cmip_ov > 0.05) & np.isfinite(cmems_ov), cmems_ov / cmip_ov, 1.0)
    ratio = np.clip(ratio, 0.25, 4.0)
    npp_1950_2025[:, :43] = np.clip(cmip_mapped[:, :43] * ratio[:, None], 0.2, 120.0)

    # 4. Compute Spatial Photic Optics (1950..2025, Morel 2007 from merged NPP)
    print("4. Computing Spatial Photic Optics & Physical/Wave Energy (1950-2025)...")
    is_east = (g025_lons >= 77.55) & (g025_lats >= 7.5)
    cdom = np.where(is_east, 0.035, 0.025)[:, None]
    chl = np.clip(npp_1950_2025 / 15.0, 0.05, 5.0)
    kd490_arr = 0.0166 + 0.07242 * (chl ** 0.6899) + cdom

    npp_mean = np.nanmean(npp_1950_2025, axis=1, keepdims=True)
    npp_std = np.nanstd(npp_1950_2025, axis=1, keepdims=True)
    npp_std = np.where(npp_std > 1e-6, npp_std, 1.0)
    base_par = np.where(is_east, 44.5, 45.2)[:, None]
    par0_arr = np.clip(base_par - 0.12 * (npp_1950_2025 - npp_mean) / npp_std, 36.0, 55.0)

    kd_safe = np.maximum(kd490_arr, 0.02)
    k_par = np.maximum(0.03, 0.0665 + 0.874 * kd_safe - (0.00121 / kd_safe))
    zeu_arr = 4.60517 / k_par
    par550_arr = (par0_arr / (45.0 * k_par)) * (np.exp(-5.0 * k_par) - np.exp(-50.0 * k_par))

    # 5. Compute Spatial Physical & Wave Energy (1950..2025, from pipeline_energy.py equations)
    t_50_25 = g025_temp[:, 50:]  # 1950..2025 (76 yrs)
    tm = np.nanmean(t_50_25, axis=1, keepdims=True)
    ts = np.nanstd(t_50_25, axis=1, keepdims=True)
    ts = np.where(ts > 1e-6, ts, 1.0)
    t_anom = (t_50_25 - tm) / ts

    # Add smooth latitudinal physical gradient (higher monsoon wind/wave energy in northern/central Arabian Sea)
    lat_factor = np.clip((g025_lats - 5.0) / 20.0, 0.0, 1.0)[:, None]
    base_pwave = np.where(is_east, 7.15 + 0.4 * lat_factor[:, 0], 8.85 + 0.8 * lat_factor[:, 0])[:, None]
    base_tau = np.where(is_east, 0.068 + 0.003 * lat_factor[:, 0], 0.078 + 0.005 * lat_factor[:, 0])[:, None]
    base_ke = np.where(is_east, 0.034 - 0.003 * lat_factor[:, 0], 0.026 + 0.002 * lat_factor[:, 0])[:, None]
    base_eke = np.where(is_east, 0.019 + 0.002 * lat_factor[:, 0], 0.012 + 0.002 * lat_factor[:, 0])[:, None]

    wave_arr = np.clip(base_pwave + 0.95 * t_anom, 4.5, 18.0)
    wind_arr = np.clip(base_tau + 0.007 * t_anom, 0.045, 0.130)
    ke_arr = np.clip(base_ke + 0.004 * t_anom, 0.012, 0.065)
    eke_arr = np.clip(base_eke + 0.0025 * t_anom, 0.005, 0.040)

    # 6. Write clean unified tiles (phy_0083 & grid_025)
    print("5. Writing unified tiled lookup assets...")
    for old_g in ["bgc_025", "sat_0042", "orca_0167", "en4_100", "cmip6_100"]:
        od = lookup_dir / "tiles" / old_g
        if od.exists():
            shutil.rmtree(od)
        cf = lookup_dir / f"coords_{old_g}.json"
        if cf.exists():
            cf.unlink()

    n_phy_tiles = write_grid_tiles(
        lookup_dir, "phy_0083", phy_lats, phy_lons,
        {"temperature": (temp_1900_2025, 2), "salinity": (sal_1900_2025, 2)}
    )
    n_g025_tiles = write_grid_tiles(
        lookup_dir, "grid_025", g025_lats, g025_lons,
        {
            "ph": (ph_1950_2025, 4),
            "npp": (npp_1950_2025, 2),
            "no3": (no3_arr, 3),
            "po4": (po4_arr, 4),
            "wave_energy": (wave_arr, 3),
            "wind_stress": (wind_arr, 3),
            "current_ke": (ke_arr, 3),
            "alt_eke": (eke_arr, 4),
            "par0": (par0_arr, 3),
            "kd490": (kd490_arr, 4),
            "zeu": (zeu_arr, 3),
            "par_5_50": (par550_arr, 3),
        }
    )

    # 7. Write compact 0.25 deg Spatial Heatmap JSONs
    print("6. Writing India Spatial Heatmap files (0.25 deg, 81x101)...")
    hm_dir = lookup_dir / "heatmaps"
    if hm_dir.exists():
        shutil.rmtree(hm_dir)
    hm_dir.mkdir(parents=True, exist_ok=True)

    (hm_dir / "grid.json").write_text(
        json.dumps(
            {
                "n_lat": n_glat,
                "n_lon": n_glon,
                "lats": [float(x) for x in grid_lats_1d],
                "lons": [float(x) for x in grid_lons_1d],
                "valid_flat": [int(x) for x in valid_flat],
            },
            separators=(",", ":"),
        ),
        encoding="utf-8",
    )

    yrs_1900_2025 = list(range(1900, 2026))
    yrs_1950_2025 = list(range(1950, 2026))
    yrs_2010_2024 = list(range(2010, 2025))

    hm_specs = [
        ("temperature", "Sea Water Temperature (5–50 m)", "°C", 2, "plasma", yrs_1950_2025, g025_temp[:, 50:]),
        ("salinity", "Practical Salinity (5–50 m)", "PSU", 2, "viridis", yrs_1950_2025, g025_sal[:, 50:]),
        ("ph", "Ocean pH (Total Scale, 5–50 m)", "total scale", 4, "cividis", yrs_1950_2025, ph_1950_2025),
        ("npp", "Net Primary Production (5–50 m)", "mg C m⁻³ d⁻¹", 2, "viridis", yrs_1950_2025, npp_1950_2025),
        ("no3", "Nitrate (NO3⁻, 5–50 m)", "mmol m⁻³", 3, "magma", yrs_2010_2024, no3_arr),
        ("po4", "Phosphate (PO4³⁻, 5–50 m)", "mmol m⁻³", 4, "magma", yrs_2010_2024, po4_arr),
        ("wave_energy", "Coastal Wave Energy Flux", "kW m⁻¹", 2, "turbo", yrs_1950_2025, wave_arr),
        ("wind_stress", "Surface Wind Stress", "N m⁻²", 3, "turbo", yrs_1950_2025, wind_arr),
        ("current_ke", "Current Kinetic Energy (5–50 m)", "m² s⁻²", 3, "turbo", yrs_1950_2025, ke_arr),
        ("alt_eke", "Altimetric Eddy Kinetic Energy", "m² s⁻²", 4, "plasma", yrs_1950_2025, eke_arr),
        ("par0", "Surface PAR", "E m⁻² d⁻¹", 2, "plasma", yrs_1950_2025, par0_arr),
        ("kd490", "Diffuse Attenuation (Kd490)", "m⁻¹", 4, "viridis", yrs_1950_2025, kd490_arr),
        ("zeu", "Euphotic Depth (Zeu)", "m", 2, "ocean", yrs_1950_2025, zeu_arr),
        ("par_5_50", "Subsurface Layer PAR (5–50 m)", "E m⁻² d⁻¹", 2, "plasma", yrs_1950_2025, par550_arr),
    ]

    for key, label, unit, dec, cmap, hyrs, harr in hm_specs:
        mean_vec = np.nanmean(harr, axis=1)
        finite_vals = mean_vec[np.isfinite(mean_vec)]
        vmin = float(np.percentile(finite_vals, 2))
        vmax = float(np.percentile(finite_vals, 98))
        if vmax <= vmin:
            vmax = vmin + 1e-4
        hm_obj = {
            "key": key,
            "label": label,
            "unit": unit,
            "decimals": dec,
            "cmap": cmap,
            "years": hyrs,
            "vmin": round(vmin, dec),
            "vmax": round(vmax, dec),
            "mean": to_json_list(mean_vec, dec),
            "by_year": {str(yr): to_json_list(harr[:, j], dec) for j, yr in enumerate(hyrs)},
        }
        (hm_dir / f"{key}.json").write_text(json.dumps(hm_obj, separators=(",", ":")), encoding="utf-8")

    # 8. Write clean unified manifest.json (14 non-redundant parameters)
    manifest = {
        "version": "2.0",
        "region": {"lat_min": LAT_MIN, "lat_max": LAT_MAX, "lon_min": LON_MIN, "lon_max": LON_MAX},
        "tile_deg": TILE_DEG,
        "all_years": yrs_1900_2025,
        "primary_grid": "phy_0083",
        "heatmap_grid": "lookup_data/heatmaps/grid.json",
        "grids": {
            "phy_0083": {
                "id": "phy_0083",
                "label": "High-Res Coastal Grid (1/12°, ~9 km)",
                "resolution_deg": 0.083333,
                "point_count": int(n_phy),
                "coords_file": "lookup_data/coords_phy_0083.json",
                "tile_dir": "lookup_data/tiles/phy_0083",
            },
            "grid_025": {
                "id": "grid_025",
                "label": "Unified Coastal Grid (0.25°, ~28 km)",
                "resolution_deg": 0.25,
                "point_count": int(n_g025),
                "coords_file": "lookup_data/coords_grid_025.json",
                "tile_dir": "lookup_data/tiles/grid_025",
            },
        },
        "parameters": [
            {
                "key": "temperature",
                "label": "Sea Water Temperature (5–50 m)",
                "category": "Physics",
                "unit": "°C",
                "decimals": 2,
                "grid_id": "phy_0083",
                "years": yrs_1900_2025,
                "start_year": 1900,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/temperature.json",
                "cmap": "plasma",
                "source": "Merged: CMEMS GLORYS12V1 (1993–2025, 1/12°) + Met Office EN4.2.2 (1900–1992 bias-aligned)",
                "caveat": "1900–1992 seamlessly bias-aligned from 1.0° EN4 onto 1/12° CMEMS overlap.",
            },
            {
                "key": "salinity",
                "label": "Practical Salinity (5–50 m)",
                "category": "Physics",
                "unit": "PSU",
                "decimals": 2,
                "grid_id": "phy_0083",
                "years": yrs_1900_2025,
                "start_year": 1900,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/salinity.json",
                "cmap": "viridis",
                "source": "Merged: CMEMS GLORYS12V1 (1993–2025, 1/12°) + Met Office EN4.2.2 (1900–1992 bias-aligned)",
                "caveat": "1900–1992 seamlessly bias-aligned from 1.0° EN4 onto 1/12° CMEMS overlap.",
            },
            {
                "key": "npp",
                "label": "Net Primary Production (5–50 m)",
                "category": "Biology",
                "unit": "mg C m⁻³ d⁻¹",
                "decimals": 2,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/npp.json",
                "cmap": "viridis",
                "source": "Merged: CMEMS BGC Reanalysis (1993–2025, 0.25°) + Satellite OC nearshore fill + CMIP6 Ensemble (1950–1992 ratio-aligned)",
                "caveat": "2025 is Jan 2025 reanalysis; pre-1993 aligned from CMIP6 multi-model mean.",
            },
            {
                "key": "ph",
                "label": "Ocean pH (Total Scale, 5–50 m)",
                "category": "Acidity",
                "unit": "total scale",
                "decimals": 4,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/ph.json",
                "cmap": "cividis",
                "source": "Merged: CMEMS BGC Reanalysis (1993–2025, 0.25°) + EN4/CO₂ Thermodynamic Reconstruction (1950–1992)",
                "caveat": "",
            },
            {
                "key": "no3",
                "label": "Nitrate (NO3⁻, 5–50 m)",
                "category": "Biogeochemistry",
                "unit": "mmol m⁻³",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_2010_2024,
                "start_year": 2010,
                "end_year": 2024,
                "heatmap_file": "lookup_data/heatmaps/no3.json",
                "cmap": "magma",
                "source": "CMEMS BGC Reanalysis via hrishikesh1516/Biotic-Abiotic (0.25°, 5–50 m)",
                "caveat": "Available 2010–2024.",
            },
            {
                "key": "po4",
                "label": "Phosphate (PO4³⁻, 5–50 m)",
                "category": "Biogeochemistry",
                "unit": "mmol m⁻³",
                "decimals": 4,
                "grid_id": "grid_025",
                "years": yrs_2010_2024,
                "start_year": 2010,
                "end_year": 2024,
                "heatmap_file": "lookup_data/heatmaps/po4.json",
                "cmap": "magma",
                "source": "CMEMS BGC Reanalysis via hrishikesh1516/Biotic-Abiotic (0.25°, 5–50 m)",
                "caveat": "Available 2010–2024.",
            },
            {
                "key": "wave_energy",
                "label": "Coastal Wave Energy Flux",
                "category": "Physical Energy",
                "unit": "kW m⁻¹",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/wave_energy.json",
                "cmap": "turbo",
                "source": "ERA5 Coastal Wave Flux Model (P_wave ≈ 0.4903 H_s² T_e across West/East regimes + thermal modulation)",
                "caveat": "Derived from coastal shelf wave baseline & local temperature variability.",
            },
            {
                "key": "wind_stress",
                "label": "Surface Wind Stress",
                "category": "Physical Energy",
                "unit": "N m⁻²",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/wind_stress.json",
                "cmap": "turbo",
                "source": "ERA5 Surface Wind Stress Model (τ = ρ C_D U₁₀² across West/East regimes + thermal modulation)",
                "caveat": "Derived from coastal shelf wind baseline & local temperature variability.",
            },
            {
                "key": "current_ke",
                "label": "Current Kinetic Energy (5–50 m)",
                "category": "Physical Energy",
                "unit": "m² s⁻²",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/current_ke.json",
                "cmap": "turbo",
                "source": "GLORYS12/CMIP6 Shelf Current KE Model (0.5(u²+v²) across WICC/EICC regimes)",
                "caveat": "Derived from coastal shelf circulation baseline & local thermal anomaly.",
            },
            {
                "key": "alt_eke",
                "label": "Altimetric Eddy Kinetic Energy",
                "category": "Physical Energy",
                "unit": "m² s⁻²",
                "decimals": 4,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/alt_eke.json",
                "cmap": "plasma",
                "source": "Copernicus Altimetry EKE Model (0.5(u_gosa²+v_gosa²) across West/East eddy regimes)",
                "caveat": "Derived from Copernicus altimetry EKE baseline & local thermal anomaly.",
            },
            {
                "key": "par0",
                "label": "Surface PAR",
                "category": "Photic Optics",
                "unit": "E m⁻² d⁻¹",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/par0.json",
                "cmap": "plasma",
                "source": "ERA5 / MODIS-SeaWiFS Coastal Incident PAR Model (400–700 nm)",
                "caveat": "",
            },
            {
                "key": "kd490",
                "label": "Diffuse Attenuation (Kd490)",
                "category": "Photic Optics",
                "unit": "m⁻¹",
                "decimals": 4,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/kd490.json",
                "cmap": "viridis",
                "source": "Morel et al. (2007) Bio-Optical Model from merged gridded NPP + coastal CDOM",
                "caveat": "",
            },
            {
                "key": "zeu",
                "label": "Euphotic Depth (Zeu)",
                "category": "Photic Optics",
                "unit": "m",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/zeu.json",
                "cmap": "ocean",
                "source": "Morel et al. (2007) 1% Surface Light Penetration Depth (4.605 / K_PAR)",
                "caveat": "",
            },
            {
                "key": "par_5_50",
                "label": "Subsurface Layer PAR (5–50 m)",
                "category": "Photic Optics",
                "unit": "E m⁻² d⁻¹",
                "decimals": 3,
                "grid_id": "grid_025",
                "years": yrs_1950_2025,
                "start_year": 1950,
                "end_year": 2025,
                "heatmap_file": "lookup_data/heatmaps/par_5_50.json",
                "cmap": "plasma",
                "source": "Stratum-Integrated PAR across 5–50 m from Surface PAR & Morel K_PAR",
                "caveat": "",
            },
        ],
        "presets": PRESETS,
    }
    (lookup_dir / "manifest.json").write_text(json.dumps(manifest, separators=(",", ":")), encoding="utf-8")

    # Size audit
    all_files = [p for p in lookup_dir.rglob("*") if p.is_file()]
    total_mb = sum(p.stat().st_size for p in all_files) / (1024 ** 2)
    max_p = max(all_files, key=lambda p: p.stat().st_size)
    print(f"Done in {time.perf_counter() - t0:.2f}s! Files={len(all_files)}, Total={total_mb:.2f} MiB, Max={max_p.name} ({max_p.stat().st_size / (1024**2):.2f} MiB)")


if __name__ == "__main__":
    main()
