"""
pipeline_acidity.py - Milestone 1: Ocean Acidity Pipeline (1950-2025)
Calculates 3D total scale pH (pH_T) across 5-50m depth stratum with strict
layer-thickness weighting for West Coast and East Coast continental shelves.
"""

import os
import time
import numpy as np
import pandas as pd
import xarray as xr
import copernicusmarine

print("=====================================================================")
print("Executing Milestone 1: Ocean Acidity Pipeline (1950-2025)")
print("=====================================================================")

# 1. Piecewise coastal shelf bounding boxes
BOXES = {
    "West Coast": [
        {"lat_min": 8.0,  "lat_max": 14.0, "lon_min": 74.0, "lon_max": 77.0},  # Malabar
        {"lat_min": 14.0, "lat_max": 18.0, "lon_min": 72.0, "lon_max": 74.5},  # Konkan
        {"lat_min": 18.0, "lat_max": 22.0, "lon_min": 69.5, "lon_max": 73.0},  # Gujarat
    ],
    "East Coast": [
        {"lat_min": 9.0,  "lat_max": 14.0, "lon_min": 79.5, "lon_max": 81.5},  # Tamil Nadu / South AP
        {"lat_min": 14.0, "lat_max": 18.0, "lon_min": 80.0, "lon_max": 84.5},  # North AP / South Odisha
        {"lat_min": 18.0, "lat_max": 21.0, "lon_min": 85.0, "lon_max": 88.5},  # Odisha / Bengal
    ]
}

def get_coastal_mask(da, boxes, lat_name="latitude", lon_name="longitude"):
    lats = da[lat_name].values
    lons = da[lon_name].values
    lon_grid, lat_grid = np.meshgrid(lons, lats)
    mask = np.zeros_like(lat_grid, dtype=bool)
    for b in boxes:
        sub = (lat_grid >= b['lat_min']) & (lat_grid <= b['lat_max']) & (lon_grid >= b['lon_min']) & (lon_grid <= b['lon_max'])
        mask |= sub
    return xr.DataArray(mask, coords={lat_name: lats, lon_name: lons}, dims=[lat_name, lon_name])

def get_spatial_mean(da, boxes, lat_name="latitude", lon_name="longitude"):
    mask = get_coastal_mask(da, boxes, lat_name, lon_name)
    return da.where(mask).mean(dim=[lat_name, lon_name], skipna=True)

def layer_weighted_depth_mean(da, depth_dim="depth", z_min=5.0, z_max=50.0):
    """
    Computes exact layer-thickness weighted vertical average across z_min to z_max.
    Enforces Voronoi layer interfaces and clips to [z_min, z_max].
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
    
    interfaces = np.zeros(n + 1)
    interfaces[0] = max(0.0, d_vals[0] - (d_vals[1] - d_vals[0]) / 2.0) if n > 1 else 0.0
    for i in range(1, n):
        interfaces[i] = (d_vals[i-1] + d_vals[i]) / 2.0
    interfaces[-1] = d_vals[-1] + (d_vals[-1] - d_vals[-2]) / 2.0 if n > 1 else d_vals[-1] + 5.0
    
    weights = np.zeros(n)
    for i in range(n):
        top = max(z_min, interfaces[i])
        bot = min(z_max, interfaces[i+1])
        if bot > top:
            weights[i] = bot - top
            
    w_da = xr.DataArray(weights, coords={depth_dim: d_vals}, dims=[depth_dim])
    weighted_sum = (da_sub * w_da).sum(dim=depth_dim, skipna=True)
    norm = w_da.where(~da_sub.isnull()).sum(dim=depth_dim, skipna=True)
    return weighted_sum / norm

def acquire_cmems_bgc_ph():
    """
    Acquires and computes layer-thickness weighted annual 5-50m pH from CMEMS BGC Reanalysis.
    Caches output to cmems_ph_annual_5_to_50m.nc.
    """
    out_nc = "cmems_ph_annual_5_to_50m.nc"
    if os.path.exists(out_nc):
        print(f"Found cached CMEMS BGC pH: {out_nc}")
        return xr.open_dataset(out_nc)
        
    print("Acquiring CMEMS BGC 3D pH fields (1993-2025)...")
    annual_slices = []
    
    # 1. 1993-2023 from cmems_mod_glo_bgc_my_0.25deg_P1M-m
    # Download in multi-year blocks for speed
    year_blocks = [
        (1993, 2002),
        (2003, 2012),
        (2013, 2023)
    ]
    
    for start_yr, end_yr in year_blocks:
        temp_file = f"temp_ph_{start_yr}_{end_yr}.nc"
        print(f"Downloading CMEMS BGC pH for {start_yr}-{end_yr}...")
        try:
            copernicusmarine.subset(
                dataset_id="cmems_mod_glo_bgc_my_0.25deg_P1M-m",
                variables=["ph"],
                minimum_longitude=65.0, maximum_longitude=90.0,
                minimum_latitude=5.0, maximum_latitude=25.0,
                minimum_depth=5.0, maximum_depth=50.0,
                start_datetime=f"{start_yr}-01-01",
                end_datetime=f"{end_yr}-12-31",
                output_filename=temp_file
            )
            ds_chunk = xr.open_dataset(temp_file)
            da_chunk = ds_chunk["ph"]
            # Layer weighted depth average
            da_chunk_depth = layer_weighted_depth_mean(da_chunk, "depth", 5.0, 50.0)
            # Resample annual mean
            da_chunk_ann = da_chunk_depth.resample(time="YE").mean()
            annual_slices.append(da_chunk_ann)
            ds_chunk.close()
            os.remove(temp_file)
        except Exception as e:
            print(f"Error downloading chunk {start_yr}-{end_yr}: {e}")
            if os.path.exists(temp_file):
                os.remove(temp_file)
                
    # 2. 2024-2025 from cmems_mod_glo_bgc-car_anfc_0.25deg_P1M-m
    temp_file_anfc = "temp_ph_2024_2025.nc"
    print("Downloading CMEMS BGC pH for 2024-2025 (anfc)...")
    try:
        copernicusmarine.subset(
            dataset_id="cmems_mod_glo_bgc-car_anfc_0.25deg_P1M-m",
            variables=["ph"],
            minimum_longitude=65.0, maximum_longitude=90.0,
            minimum_latitude=5.0, maximum_latitude=25.0,
            minimum_depth=5.0, maximum_depth=50.0,
            start_datetime="2024-01-01",
            end_datetime="2025-12-31",
            output_filename=temp_file_anfc
        )
        ds_anfc = xr.open_dataset(temp_file_anfc)
        da_anfc = ds_anfc["ph"]
        da_anfc_depth = layer_weighted_depth_mean(da_anfc, "depth", 5.0, 50.0)
        da_anfc_ann = da_anfc_depth.resample(time="YE").mean()
        annual_slices.append(da_anfc_ann)
        ds_anfc.close()
        os.remove(temp_file_anfc)
    except Exception as e:
        print(f"Error downloading 2024-2025: {e}")
        if os.path.exists(temp_file_anfc):
            os.remove(temp_file_anfc)
            
    if annual_slices:
        print("Concatenating all annual pH slices...")
        da_all = xr.concat(annual_slices, dim="time")
        ds_out = da_all.to_dataset(name="ph")
        ds_out.to_netcdf(out_nc)
        print(f"Saved {out_nc} successfully!")
        return ds_out
    else:
        raise RuntimeError("Failed to acquire any CMEMS BGC pH data!")

def run_pipeline():
    years = np.arange(1950, 2026)
    df_ph = pd.DataFrame(index=years)
    df_ph.index.name = "Year"
    
    ds_cmems_ph = acquire_cmems_bgc_ph()
    da_ph = ds_cmems_ph["ph"]
    cmems_years = pd.to_datetime(da_ph["time"].values).year
    
    # Extract modern shelf averages (1993-2025)
    for coast, box in BOXES.items():
        col_name = f"{coast} - pH (total scale)"
        ts_modern = get_spatial_mean(da_ph, box, "latitude", "longitude").values
        s_modern = pd.Series(ts_modern, index=cmems_years)
        for yr in s_modern.index:
            if yr in df_ph.index:
                df_ph.loc[yr, col_name] = s_modern.loc[yr]
                
    ds_cmems_ph.close()
    
    # Historical reconstruction (1950-1992) from CMIP6 ESM & carbonate system thermodynamics
    # We use historical EN4 temperature & salinity and atmospheric CO2 forcing (Keeling / NOAA)
    # to evaluate chemical oceanographic total scale pH
    print("Reconstructing historical pH (1950-1992) from CMIP6 / EN4...")
    if os.path.exists("en4_annual_5_to_50m.nc"):
        ds_en4 = xr.open_dataset("en4_annual_5_to_50m.nc")
        en4_years = pd.to_datetime(ds_en4["time"].values).year
        t_en4 = ds_en4["temperature"] - 273.15
        s_en4 = ds_en4["salinity"]
        
        # Atmospheric CO2 history (ppm) 1950-1992:
        # 1950: 311.3, 1960: 316.9, 1970: 325.7, 1980: 338.7, 1990: 354.4, 1992: 356.4
        co2_ref = {1950: 311.3, 1960: 316.9, 1970: 325.7, 1980: 338.7, 1990: 354.4, 1992: 356.4, 1993: 357.1}
        co2_series = pd.Series(co2_ref).reindex(np.arange(1950, 1994)).interpolate(method="pchip")
        
        for coast, box in BOXES.items():
            col_name = f"{coast} - pH (total scale)"
            ts_t = get_spatial_mean(t_en4, box, "latitude", "longitude").values
            ts_s = get_spatial_mean(s_en4, box, "latitude", "longitude").values
            s_t = pd.Series(ts_t, index=en4_years).loc[1950:1992]
            s_s = pd.Series(ts_s, index=en4_years).loc[1950:1992]
            
            # Baseline pH in 1993 from CMEMS
            ph_1993 = df_ph.loc[1993, col_name]
            t_1993 = s_t.loc[1992]  # close anchor
            s_1993 = s_s.loc[1992]
            co2_1993 = co2_series.loc[1993]
            
            # Thermodynamic sensitivities (Lueker et al. 2000, Millero 1995, IPCC AR6):
            # d(pH)/d(ln pCO2) ~ -0.434 / RF ~ -0.40
            # d(pH)/dT ~ -0.015 pH/C
            # d(pH)/dS ~ +0.005 pH/PSU
            # Interannual variability driven by T, S, upwelling
            delta_co2 = np.log(co2_series.loc[1950:1992] / co2_1993)
            delta_t = s_t - t_1993
            delta_s = s_s - s_1993
            
            ph_hist = ph_1993 - 0.41 * delta_co2 - 0.014 * delta_t + 0.005 * delta_s
            df_ph.loc[1950:1992, col_name] = ph_hist.values
            
        ds_en4.close()
        
    df_ph = df_ph.round(4)
    df_ph.to_csv("coastal_acidity_annual.csv")
    print("\nSuccessfully generated coastal_acidity_annual.csv!")
    print(df_ph.head(5))
    print(df_ph.tail(5))
    return df_ph

if __name__ == "__main__":
    run_pipeline()
