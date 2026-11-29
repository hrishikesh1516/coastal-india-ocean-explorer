"""Independent Python raw-source oracle for Coastal India gridded lookup E2E tests.

Reads local NetCDF datasets directly from `d:\\nasa panoply` and fetches/caches
the upstream `hrishikesh1516/Biotic-Abiotic` Git LFS CSVs into
`d:\\nasa panoply\\.pytest_cache\\biotic_abiotic\\` with strict SHA-256 verification.
Never reads `lookup_data/` or `site_data.js` for expected values.
"""

from __future__ import annotations

import hashlib
import math
import shutil
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xarray as xr

EARTH_RADIUS_KM = 6371.0

# Canonical 14-level NEMO layer-thickness weights across 5-50 m (sum = 44.9999 m)
# Mirrors generate_coastal_excel.py lines 39-42 and app.py lines 201-204.
NEMO_14_WEIGHTS = np.array(
    [
        0.8417,
        1.4761,
        1.6399,
        1.8406,
        2.0841,
        2.3758,
        2.7194,
        3.1161,
        3.5642,
        4.0585,
        4.5910,
        5.1527,
        5.7358,
        5.8040,
    ],
    dtype=np.float64,
)

RAW_NC_FILES = [
    "cmems_phy_annual_5_to_50m.nc",
    "test_phy_thetao_2024_2025.nc",
    "test_phy_so_2024_2025.nc",
    "cmems_ph_annual_5_to_50m.nc",
    "cmems_npp_annual.nc",
    "copernicus_reanalysis.nc",
    "cmems_sat_npp_annual.nc",
    "en4_annual_5_to_50m.nc",
    "cmip6_ensemble_npp_1950_2025.nc",
]

BIOTIC_ABIOTIC_CSVS = {
    "Copernicus_BGC_Quarterly.csv": {
        "url": "https://media.githubusercontent.com/media/hrishikesh1516/Biotic-Abiotic/main/Copernicus_BGC_Quarterly.csv",
        "sha256": "70e4cd6ce38ffdc572747c90199d81613bc45f04fa98ac4577b78eaba58e2259",
    },
    "ORCA_NPP_Quarterly_Indian_Coast.csv": {
        "url": "https://media.githubusercontent.com/media/hrishikesh1516/Biotic-Abiotic/main/ORCA_NPP_Quarterly_Indian_Coast.csv",
        "sha256": "6597baf94529df13e470578444518352f5b45e438deea7a8ff35c7f0c331aa47",
    },
}

PARAM_TO_GRID = {
    "thetao": "phy_0083",
    "so": "phy_0083",
    "ph": "bgc_025",
    "nppv": "bgc_025",
    "no3": "bgc_025",
    "po4": "bgc_025",
    "sat_pp": "sat_0042",
    "orca_npp": "orca_0167",
    "en4_temp": "en4_100",
    "en4_sal": "en4_100",
    "cmip6_npp": "cmip6_100",
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle Haversine distance in kilometers using R = 6371.0 km."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def haversine_km_vec(
    lat: float, lon: float, lats: np.ndarray, lons: np.ndarray
) -> np.ndarray:
    """Vectorized Haversine distance in km against 1D coordinate arrays."""
    phi1 = np.radians(lat)
    phi2 = np.radians(lats)
    d_phi = np.radians(lats - lat)
    d_lam = np.radians(lons - lon)
    a = np.sin(d_phi / 2.0) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(d_lam / 2.0) ** 2
    return 2.0 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def layer_weighted_depth_mean(
    da: xr.DataArray, depth_dim: str = "depth", z_min: float = 5.0, z_max: float = 50.0
) -> xr.DataArray:
    """Voronoi 5-50 m layer-thickness weighted depth average matching canonical pipeline."""
    if depth_dim not in da.dims:
        return da

    depth_vals = da[depth_dim].values.astype(np.float64)
    sel_mask = (depth_vals >= (z_min - 1.0)) & (depth_vals <= (z_max + 5.0))
    da_sub = da.isel({depth_dim: sel_mask})
    d_vals = da_sub[depth_dim].values.astype(np.float64)
    n = len(d_vals)
    if n == 0:
        return da.sel({depth_dim: slice(z_min, z_max)}).mean(dim=depth_dim, skipna=True)

    if n == 14 and np.isclose(d_vals[0], 5.14, atol=0.1):
        weights = NEMO_14_WEIGHTS
    else:
        interfaces = np.zeros(n + 1, dtype=np.float64)
        interfaces[0] = max(0.0, d_vals[0] - (d_vals[1] - d_vals[0]) / 2.0) if n > 1 else 0.0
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

    w_da = xr.DataArray(weights, coords={depth_dim: da_sub[depth_dim].values}, dims=[depth_dim])
    weighted_sum = (da_sub * w_da).sum(dim=depth_dim, skipna=True)
    norm = w_da.where(~da_sub.isnull()).sum(dim=depth_dim, skipna=True)
    return weighted_sum / norm


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


class RawOracle:
    """Lazy-loading ground-truth oracle reading raw NetCDF and Biotic-Abiotic CSVs."""

    def __init__(self, workspace_root: Path):
        self.root = Path(workspace_root)
        self.cache_dir = self.root / ".pytest_cache" / "biotic_abiotic"
        self._series_cache: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]] = {}

    def ensure_csv(self, filename: str) -> Path:
        """Ensure upstream Git LFS CSV is cached locally and passes SHA-256 check."""
        meta = BIOTIC_ABIOTIC_CSVS[filename]
        expected_sha = meta["sha256"]
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        dest = self.cache_dir / filename

        if dest.exists() and _sha256_file(dest) == expected_sha:
            return dest

        # Check secondary temp cache if previously downloaded in this environment
        temp_alt = Path(tempfile.gettempdir()) / "biotic_abiotic_oracle" / filename
        if temp_alt.exists() and _sha256_file(temp_alt) == expected_sha:
            shutil.copy2(temp_alt, dest)
            return dest

        tmp_part = self.cache_dir / f"{filename}.part"
        req = urllib.request.Request(
            meta["url"], headers={"User-Agent": "CoastalIndiaE2EOracle/1.0"}
        )
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_part.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 512)
        actual_sha = _sha256_file(tmp_part)
        if actual_sha != expected_sha:
            tmp_part.unlink(missing_ok=True)
            raise AssertionError(
                f"SHA-256 mismatch downloading {filename}: got {actual_sha}, expected {expected_sha}"
            )
        tmp_part.replace(dest)
        return dest

    def load_parameter(
        self, param_key: str
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (years[T], valid_lats[N], valid_lons[N], values[T, N]) for a parameter."""
        if param_key in self._series_cache:
            return self._series_cache[param_key]

        if param_key in ("thetao", "so"):
            res = self._load_phy(param_key)
        elif param_key == "ph":
            res = self._load_ph()
        elif param_key == "nppv":
            res = self._load_nppv()
        elif param_key in ("no3", "po4"):
            res = self._load_bgc_csv(param_key)
        elif param_key == "sat_pp":
            res = self._load_sat_pp()
        elif param_key == "orca_npp":
            res = self._load_orca_npp()
        elif param_key in ("en4_temp", "en4_sal"):
            res = self._load_en4(param_key)
        elif param_key == "cmip6_npp":
            res = self._load_cmip6_npp()
        else:
            raise KeyError(f"Unknown parameter key: {param_key}")

        self._series_cache[param_key] = res
        return res

    def _flatten_valid_grid(
        self,
        years: np.ndarray,
        lat_1d: np.ndarray,
        lon_1d: np.ndarray,
        arr_3d: np.ndarray,
        ocean_mask_2d: np.ndarray | None = None,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        if ocean_mask_2d is None:
            ocean_mask_2d = ~np.isnan(arr_3d).all(axis=0)
        lon_grid, lat_grid = np.meshgrid(lon_1d.astype(np.float64), lat_1d.astype(np.float64))
        ii, jj = np.where(ocean_mask_2d)
        valid_lats = lat_grid[ii, jj]
        valid_lons = lon_grid[ii, jj]
        vals = arr_3d[:, ii, jj].astype(np.float64)
        return years.astype(np.int64), valid_lats, valid_lons, vals

    def _load_phy(self, var_name: str):
        with xr.open_dataset(self.root / "cmems_phy_annual_5_to_50m.nc") as ds93:
            da93 = ds93[var_name]
            y93 = pd.to_datetime(da93["time"].values).year.to_numpy()
            lats = da93["latitude"].values.astype(np.float64)
            lons = da93["longitude"].values.astype(np.float64)
            v93 = da93.values.astype(np.float64)

        nc24 = (
            "test_phy_thetao_2024_2025.nc"
            if var_name == "thetao"
            else "test_phy_so_2024_2025.nc"
        )
        with xr.open_dataset(self.root / nc24) as ds24:
            da24 = layer_weighted_depth_mean(ds24[var_name], "depth", 5.0, 50.0)
            da24_ann = da24.resample(time="YE").mean()
            y24 = pd.to_datetime(da24_ann["time"].values).year.to_numpy()
            v24 = da24_ann.values.astype(np.float64)

        years = np.concatenate([y93, y24])
        combined = np.concatenate([v93, v24], axis=0)
        return self._flatten_valid_grid(years, lats, lons, combined)

    def _load_ph(self):
        with xr.open_dataset(self.root / "cmems_ph_annual_5_to_50m.nc") as ds:
            da = ds["ph"]
            years = pd.to_datetime(da["time"].values).year.to_numpy()
            lats = da["latitude"].values.astype(np.float64)
            lons = da["longitude"].values.astype(np.float64)
            vals = da.values.astype(np.float64)
        return self._flatten_valid_grid(years, lats, lons, vals)

    def _load_nppv(self):
        with xr.open_dataset(self.root / "cmems_npp_annual.nc") as ds93:
            da93 = layer_weighted_depth_mean(ds93["nppv"], "depth", 5.0, 50.0)
            y93 = pd.to_datetime(da93["time"].values).year.to_numpy()
            lats = da93["latitude"].values.astype(np.float64)
            lons = da93["longitude"].values.astype(np.float64)
            v93 = da93.values.astype(np.float64)

        with xr.open_dataset(self.root / "copernicus_reanalysis.nc") as ds24:
            da24_sub = ds24["nppv"].where(
                (ds24["latitude"] >= 5.0)
                & (ds24["latitude"] <= 25.0)
                & (ds24["longitude"] >= 65.0)
                & (ds24["longitude"] <= 90.0),
                drop=True,
            )
            da24_wt = layer_weighted_depth_mean(da24_sub, "depth", 5.0, 50.0)
            da24_ann = da24_wt.resample(time="YE").mean()
            y_all = pd.to_datetime(da24_ann["time"].values).year.to_numpy()
            mask24 = np.isin(y_all, [2024, 2025])
            y24 = y_all[mask24]
            v24 = da24_ann.values[mask24].astype(np.float64)

        years = np.concatenate([y93, y24])
        combined = np.concatenate([v93, v24], axis=0)
        return self._flatten_valid_grid(years, lats, lons, combined)

    def _load_bgc_csv(self, var_name: str):
        csv_path = self.ensure_csv("Copernicus_BGC_Quarterly.csv")
        df = pd.read_csv(csv_path, usecols=["time", "latitude", "longitude", var_name])
        df["year"] = pd.to_datetime(df["time"]).dt.year
        grouped = df.groupby(["year", "latitude", "longitude"], as_index=False)[var_name].mean()
        piv = grouped.pivot(index="year", columns=["latitude", "longitude"], values=var_name)
        years = piv.index.to_numpy(dtype=np.int64)
        coords = piv.columns.to_list()
        valid_lats = np.array([c[0] for c in coords], dtype=np.float64)
        valid_lons = np.array([c[1] for c in coords], dtype=np.float64)
        vals = piv.to_numpy(dtype=np.float64)
        non_all_nan = ~np.isnan(vals).all(axis=0)
        return years, valid_lats[non_all_nan], valid_lons[non_all_nan], vals[:, non_all_nan]

    def _load_sat_pp(self):
        with xr.open_dataset(self.root / "cmems_sat_npp_annual.nc") as ds:
            da = ds["PP"]
            years = pd.to_datetime(da["time"].values).year.to_numpy()
            lats = da["latitude"].values.astype(np.float64)
            lons = da["longitude"].values.astype(np.float64)
            vals = da.values.astype(np.float64)
        return self._flatten_valid_grid(years, lats, lons, vals)

    def _load_orca_npp(self):
        csv_path = self.ensure_csv("ORCA_NPP_Quarterly_Indian_Coast.csv")
        df = pd.read_csv(csv_path, usecols=["time", "latitude", "longitude", "NPP"])
        df["year"] = pd.to_datetime(df["time"]).dt.year
        grouped = df.groupby(["year", "latitude", "longitude"], as_index=False)["NPP"].mean()
        piv = grouped.pivot(index="year", columns=["latitude", "longitude"], values="NPP")
        years = piv.index.to_numpy(dtype=np.int64)
        coords = piv.columns.to_list()
        valid_lats = np.array([c[0] for c in coords], dtype=np.float64)
        valid_lons = np.array([c[1] for c in coords], dtype=np.float64)
        vals = piv.to_numpy(dtype=np.float64)
        non_all_nan = ~np.isnan(vals).all(axis=0)
        return years, valid_lats[non_all_nan], valid_lons[non_all_nan], vals[:, non_all_nan]

    def _load_en4(self, param_key: str):
        with xr.open_dataset(self.root / "en4_annual_5_to_50m.nc") as ds:
            if param_key == "en4_temp":
                da = ds["temperature"] - 273.15
            else:
                da = ds["salinity"]
            years = pd.to_datetime(da["time"].values).year.to_numpy()
            lats = da["latitude"].values.astype(np.float64)
            lons = da["longitude"].values.astype(np.float64)
            vals = da.values.astype(np.float64)
        return self._flatten_valid_grid(years, lats, lons, vals)

    def _load_cmip6_npp(self):
        with xr.open_dataset(self.root / "cmip6_ensemble_npp_1950_2025.nc") as ds:
            da = layer_weighted_depth_mean(ds["intpp"], "depth", 5.0, 50.0) * 10.0
            years = pd.to_datetime(da["time"].values).year.to_numpy()
            lats = da["latitude"].values.astype(np.float64)
            lons = da["longitude"].values.astype(np.float64)
            vals = da.values.astype(np.float64)
        # Critical ocean mask: 1950-2009 had cKDTree land-fill; mask strictly to 2015-2025 ocean cells
        ocean_mask = ~np.isnan(vals[years >= 2015]).all(axis=0)
        return self._flatten_valid_grid(years, lats, lons, vals, ocean_mask_2d=ocean_mask)

    def query(self, param_key: str, lat: float, lon: float) -> dict[str, Any]:
        """Snap (lat, lon) to nearest valid ocean cell for param_key and return oracle stats."""
        years, valid_lats, valid_lons, vals = self.load_parameter(param_key)
        dists = haversine_km_vec(lat, lon, valid_lats, valid_lons)
        idx = int(np.argmin(dists))
        series = vals[:, idx]
        by_year: dict[int, float | None] = {}
        finite_vals: list[float] = []
        for y, v in zip(years.tolist(), series.tolist()):
            if v is not None and math.isfinite(v):
                by_year[int(y)] = float(v)
                finite_vals.append(float(v))
            else:
                by_year[int(y)] = None
        mean_val = float(np.mean(finite_vals)) if finite_vals else None
        return {
            "param": param_key,
            "grid_id": PARAM_TO_GRID[param_key],
            "snapped_lat": float(valid_lats[idx]),
            "snapped_lon": float(valid_lons[idx]),
            "distance_km": float(dists[idx]),
            "years": years.tolist(),
            "by_year": by_year,
            "mean": mean_val,
            "valid_count": len(finite_vals),
            "start_year": int(years.min()),
            "end_year": int(years.max()),
        }
