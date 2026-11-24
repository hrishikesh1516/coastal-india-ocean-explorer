import urllib.request
import os
import xarray as xr
import pandas as pd
import numpy as np

def process_years(start_year, end_year):
    csv_path = "Annual_Averages_progress.csv"
    
    # Check for existing progress to allow resuming
    if os.path.exists(csv_path):
        existing_df = pd.read_csv(csv_path)
        if not existing_df.empty:
            last_processed = existing_df['Year'].max()
            if not np.isnan(last_processed):
                start_year = int(last_processed) + 1
                print(f"Resuming from year {start_year}...")
    else:
        # Create empty CSV with headers
        pd.DataFrame(columns=[
            'Year', 'Measurement_Count_5_to_50m', 'Avg_Temp_C', 
            'Avg_Salinity', 'Avg_Oxygen_umol_kg', 'Avg_AOU_umol_kg', 
            'Avg_Nitrate_Est_umol_kg', 'Avg_Phosphate_Est_umol_kg'
        ]).to_csv(csv_path, index=False)
        print(f"Starting fresh from year {start_year}...")

    if start_year > end_year:
        print("All years have already been processed!")
        finalize_excel()
        return

    for year in range(start_year, end_year + 1):
        filename = f"wod_osd_{year}.nc"
        url = f"https://www.ncei.noaa.gov/data/oceans/ncei/wod/{year}/{filename}"
        
        if not os.path.exists(filename):
            print(f"Downloading {filename}...")
            try:
                urllib.request.urlretrieve(url, filename)
            except Exception as e:
                print(f"Error downloading {year}: {e}")
                continue
                
        try:
            ds = xr.open_dataset(filename)
        except Exception as e:
            print(f"Error opening {filename}: {e}")
            if os.path.exists(filename):
                os.remove(filename)
            continue
            
        lat = ds['lat'].values
        lon = ds['lon'].values
        
        valid_profiles = np.where((lat >= 5) & (lat <= 25) & (lon >= 65) & (lon <= 90))[0]
        
        if len(valid_profiles) == 0:
            print(f"No casts in box for {year}.")
            ds.close()
            os.remove(filename)
            append_empty_year(year, csv_path)
            continue
            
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
            z_count = int(z_row[p])
            z_idx = int(z_start[p])
            
            if z_count == 0:
                continue
                
            depths = ds['z'].values[z_idx : z_idx+z_count]
            
            t_vals = t_data[t_starts[p] : t_starts[p]+t_rows[p]] if t_rows is not None and t_rows[p] > 0 else []
            s_vals = s_data[s_starts[p] : s_starts[p]+s_rows[p]] if s_rows is not None and s_rows[p] > 0 else []
            o_vals = o_data[o_starts[p] : o_starts[p]+o_rows[p]] if o_rows is not None and o_rows[p] > 0 else []
            
            for i in range(z_count):
                d = depths[i]
                if pd.isna(d) or d < 5 or d > 50:
                    continue  # Filter depths between 5 and 50 meters
                    
                temp = t_vals[i] if i < len(t_vals) else np.nan
                sal = s_vals[i] if i < len(s_vals) else np.nan
                oxy = o_vals[i] if i < len(o_vals) else np.nan
                
                aou = np.nan
                no3_est = np.nan
                po4_est = np.nan
                
                if not np.isnan(temp) and not np.isnan(oxy):
                    o2_sat = 346.7 - 10.3 * temp + 0.15 * (temp**2)
                    aou = max(0, o2_sat - oxy)
                    no3_est = aou * (16.0 / 138.0)
                    po4_est = aou * (1.0 / 138.0)
                
                records.append({
                    'Temp_C': temp,
                    'Salinity': sal,
                    'Oxygen_umol_kg': oxy,
                    'AOU_umol_kg': aou,
                    'Nitrate_Est_umol_kg': no3_est,
                    'Phosphate_Est_umol_kg': po4_est
                })

        ds.close()
        os.remove(filename) # cleanup
        
        if len(records) > 0:
            df_year = pd.DataFrame(records)
            
            new_row = pd.DataFrame([{
                'Year': year,
                'Measurement_Count_5_to_50m': len(df_year),
                'Avg_Temp_C': df_year['Temp_C'].mean(),
                'Avg_Salinity': df_year['Salinity'].mean(),
                'Avg_Oxygen_umol_kg': df_year['Oxygen_umol_kg'].mean(),
                'Avg_AOU_umol_kg': df_year['AOU_umol_kg'].mean(),
                'Avg_Nitrate_Est_umol_kg': df_year['Nitrate_Est_umol_kg'].mean(),
                'Avg_Phosphate_Est_umol_kg': df_year['Phosphate_Est_umol_kg'].mean()
            }])
            new_row.to_csv(csv_path, mode='a', header=False, index=False)
            print(f"Year {year} processed: {len(df_year)} valid measurements.")
        else:
            append_empty_year(year, csv_path)
            
    # Compile the final Excel sheet when done
    finalize_excel()

def append_empty_year(year, csv_path):
    new_row = pd.DataFrame([{
        'Year': year,
        'Measurement_Count_5_to_50m': 0,
        'Avg_Temp_C': np.nan, 'Avg_Salinity': np.nan,
        'Avg_Oxygen_umol_kg': np.nan, 'Avg_AOU_umol_kg': np.nan,
        'Avg_Nitrate_Est_umol_kg': np.nan, 'Avg_Phosphate_Est_umol_kg': np.nan
    }])
    new_row.to_csv(csv_path, mode='a', header=False, index=False)
    print(f"Year {year} processed: 0 measurements.")

def finalize_excel():
    csv_path = "Annual_Averages_progress.csv"
    excel_path = "Annual_Averages_5_to_50m.xlsx"
    if os.path.exists(csv_path):
        df = pd.read_csv(csv_path)
        df.to_excel(excel_path, index=False)
        print(f"Successfully finalized and saved to {excel_path}")

if __name__ == "__main__":
    process_years(1950, 1992)
