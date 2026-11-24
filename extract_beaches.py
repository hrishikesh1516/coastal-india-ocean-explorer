import xarray as xr
import pandas as pd
import numpy as np

# Coordinates
beaches = {
    "MUVEL BEACH": {"lat": 22 + 20/60 + 11/3600, "lon": 69 + 10/60 + 5/3600},
    "ANJARLE": {"lat": 17 + 51/60 + 14.03/3600, "lon": 73 + 5/60 + 4.97/3600},
    "MAYEKARWADI": {"lat": 17 + 3/60 + 23.38/3600, "lon": 73 + 17/60 + 15.60/3600}
}

print("Loading datasets...")
# 1993-2023 (CMEMS)
ds_cmems_phy = xr.open_dataset('cmems_phy_annual_5_to_50m.nc')
ds_cmems_npp = xr.open_dataset('cmems_npp_annual.nc')

# 1900-2021 (EN4)
ds_en4 = xr.open_dataset('en4_annual_5_to_50m.nc')

results_summary = []
results_ts = {b: pd.DataFrame() for b in beaches}

def get_nearest_valid_ts(ds, target_lat, target_lon, var, lat_name='latitude', lon_name='longitude'):
    da = ds[var]
    if 'depth' in da.dims:
        da = da.isel(depth=0)
    
    # Check simple nearest first
    da_nearest = da.sel({lat_name: target_lat, lon_name: target_lon}, method='nearest')
    
    # If the nearest point has NaN values in time (i.e. it's a land pixel)
    if np.isnan(da_nearest.values[0]):
        # Find nearest valid ocean pixel
        lats = da[lat_name].values
        lons = da[lon_name].values
        lon_grid, lat_grid = np.meshgrid(lons, lats)
        
        # Take the first time step to find land mask
        da_t0 = da.isel(time=0).values
        valid = ~np.isnan(da_t0)
        
        if np.any(valid):
            valid_lats = lat_grid[valid]
            valid_lons = lon_grid[valid]
            dist = (valid_lats - target_lat)**2 + (valid_lons - target_lon)**2
            min_idx = np.argmin(dist)
            best_lat = valid_lats[min_idx]
            best_lon = valid_lons[min_idx]
            da_nearest = da.sel({lat_name: best_lat, lon_name: best_lon}, method='nearest')
            print(f"  Note: Adjusted {var} coordinates to nearest ocean point at {best_lat:.4f}, {best_lon:.4f} (approx {np.sqrt(np.min(dist)):.4f} deg away)")
            
    df = da_nearest.to_dataframe().reset_index()
    if 'time' in df.columns:
        df['Year'] = pd.to_datetime(df['time']).dt.year
    return df[['Year', var]].set_index('Year')

for name, coords in beaches.items():
    print(f"Processing {name}...")
    lat, lon = coords['lat'], coords['lon']
    
    # Extract CMEMS 1993-2023
    df_temp_93 = get_nearest_valid_ts(ds_cmems_phy, lat, lon, 'thetao')
    df_sal_93 = get_nearest_valid_ts(ds_cmems_phy, lat, lon, 'so')
    df_npp_93 = get_nearest_valid_ts(ds_cmems_npp, lat, lon, 'nppv')
    
    # Extract EN4 1950-2021
    df_temp_en4 = get_nearest_valid_ts(ds_en4, lat, lon, 'temperature')
    df_sal_en4 = get_nearest_valid_ts(ds_en4, lat, lon, 'salinity')
    
    # Convert EN4 Temp from Kelvin to Celsius
    df_temp_en4['temperature'] -= 273.15
    
    # Filter EN4 for >= 1950
    df_temp_en4 = df_temp_en4[df_temp_en4.index >= 1950]
    df_sal_en4 = df_sal_en4[df_sal_en4.index >= 1950]
    
    # Calculate overall averages
    avg_temp_93 = df_temp_93['thetao'].mean()
    avg_sal_93 = df_sal_93['so'].mean()
    avg_npp_93 = df_npp_93['nppv'].mean()
    
    avg_temp_50 = df_temp_en4['temperature'].mean()
    avg_sal_50 = df_sal_en4['salinity'].mean()
    
    results_summary.append({
        "Beach": name,
        "Latitude": round(lat, 4),
        "Longitude": round(lon, 4),
        "Avg Temp (1993-2023) [°C]": round(avg_temp_93, 2),
        "Avg Salinity (1993-2023) [psu]": round(avg_sal_93, 2),
        "Avg NPP (1993-2023) [mg m-3 day-1]": round(avg_npp_93, 2),
        "Avg Temp (1950-2021) [°C]": round(avg_temp_50, 2),
        "Avg Salinity (1950-2021) [psu]": round(avg_sal_50, 2)
    })
    
    # Combine time series
    df_ts = pd.DataFrame(index=range(1950, 2024))
    df_ts.index.name = 'Year'
    df_ts['Temp_EN4_1950_2021'] = df_temp_en4['temperature']
    df_ts['Salinity_EN4_1950_2021'] = df_sal_en4['salinity']
    df_ts['Temp_CMEMS_1993_2023'] = df_temp_93['thetao']
    df_ts['Salinity_CMEMS_1993_2023'] = df_sal_93['so']
    df_ts['NPP_CMEMS_1993_2023'] = df_npp_93['nppv']
    
    results_ts[name] = df_ts

print("Saving to Excel...")
output_file = 'Beach_Locations_Ocean_Data.xlsx'
with pd.ExcelWriter(output_file) as writer:
    df_summary = pd.DataFrame(results_summary)
    df_summary.to_excel(writer, sheet_name='Overall_Averages', index=False)
    
    for name, df_ts in results_ts.items():
        safe_name = name.replace(" ", "_")[:31]
        df_ts.to_excel(writer, sheet_name=safe_name)

print(f"Successfully generated {output_file}!")
