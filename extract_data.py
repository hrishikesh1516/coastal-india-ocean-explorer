import urllib.request
import os
import xarray as xr
import pandas as pd
import numpy as np
import math

def process_ragged_array(filename):
    if not os.path.exists(filename):
        print(f"{filename} not found.")
        return
        
    ds = xr.open_dataset(filename)
    
    # Filter for Indian Subcontinent: Lat 5 to 25, Lon 65 to 90
    lat = ds['lat'].values
    lon = ds['lon'].values
    
    valid_profiles = np.where((lat >= 5) & (lat <= 25) & (lon >= 65) & (lon <= 90))[0]
    print(f"Found {len(valid_profiles)} casts in the Indian Subcontinent box for {filename}.")
    
    if len(valid_profiles) == 0:
        return
        
    z_row = ds['z_row_size'].values.copy()
    z_row[np.isnan(z_row)] = 0
    z_row = z_row.astype(int)
    
    z_start = np.zeros(len(z_row), dtype=int)
    z_start[1:] = np.cumsum(z_row)[:-1]
    
    def get_aligned_var(var_name):
        if var_name not in ds: return None, None, None
        row_size = ds[f'{var_name}_row_size'].values.copy()
        row_size[np.isnan(row_size)] = 0
        row_size = row_size.astype(int)
        
        data = ds[var_name].values
        starts = np.zeros(len(row_size), dtype=int)
        starts[1:] = np.cumsum(row_size)[:-1]
        return data, starts, row_size

    t_data, t_starts, t_rows = get_aligned_var('Temperature')
    s_data, s_starts, s_rows = get_aligned_var('Salinity')
    o_data, o_starts, o_rows = get_aligned_var('Oxygen')

    records = []
    
    for p in valid_profiles:
        p_lat = lat[p]
        p_lon = lon[p]
        
        z_count = int(z_row[p])
        z_idx = int(z_start[p])
        
        if z_count == 0:
            continue
            
        depths = ds['z'].values[z_idx : z_idx+z_count]
        
        t_vals = t_data[t_starts[p] : t_starts[p]+t_rows[p]] if t_rows is not None and t_rows[p] > 0 else []
        s_vals = s_data[s_starts[p] : s_starts[p]+s_rows[p]] if s_rows is not None and s_rows[p] > 0 else []
        o_vals = o_data[o_starts[p] : o_starts[p]+o_rows[p]] if o_rows is not None and o_rows[p] > 0 else []
        
        for i in range(z_count):
            temp = t_vals[i] if i < len(t_vals) else np.nan
            sal = s_vals[i] if i < len(s_vals) else np.nan
            oxy = o_vals[i] if i < len(o_vals) else np.nan
            
            aou = np.nan
            no3_est = np.nan
            po4_est = np.nan
            
            if not np.isnan(temp) and not np.isnan(oxy) and not np.isnan(sal):
                # Using Garcia & Gordon 1992 approx for saturation oxygen at S=35
                # O2_sat (umol/kg)
                # simpler polynomial fit
                o2_sat = 346.7 - 10.3 * temp + 0.15 * (temp**2)
                
                aou = o2_sat - oxy
                # Allow negative AOU if water is supersaturated, but for nutrients we're mostly interested in positive remineralization
                aou = max(0, aou) 
                
                no3_est = aou * (16.0 / 138.0)
                po4_est = aou * (1.0 / 138.0)
            
            records.append({
                'Profile': p,
                'Lat': p_lat,
                'Lon': p_lon,
                'Depth_m': depths[i],
                'Temp_C': temp,
                'Salinity': sal,
                'Oxygen_umol_kg': oxy,
                'AOU_umol_kg': aou,
                'Nitrate_Est_umol_kg': no3_est,
                'Phosphate_Est_umol_kg': po4_est
            })

    df = pd.DataFrame(records)
    # df = df.dropna(subset=['Temp_C', 'Salinity', 'Oxygen_umol_kg'], how='all')
    
    out_file = filename.replace(".nc", "_extracted.csv")
    df.to_csv(out_file, index=False)
    print(f"Extracted {len(df)} measurements. Saved to {out_file}")

if __name__ == "__main__":
    process_ragged_array("wod_osd_pre1900.nc")
