import os
import zipfile
import urllib.request
import glob
import subprocess
import shutil
import xarray as xr

def process_year_script_content():
    return """import xarray as xr
import glob
import sys
import os

year = sys.argv[1]
nc_files = glob.glob("en4_temp/*.nc")
ds_monthly_list = []
for f in nc_files:
    with xr.open_dataset(f) as ds:
        if 'lat' in ds.dims:
            ds = ds.rename({'lat': 'latitude', 'lon': 'longitude'})
        ds_sub = ds.sel(latitude=slice(5.0, 25.0), longitude=slice(65.0, 90.0))
        if 'depth' in ds_sub.dims:
            ds_sub = ds_sub.sel(depth=slice(5.0, 50.0))
            ds_depth_avg = ds_sub.mean(dim='depth', keep_attrs=True)
        else:
            ds_depth_avg = ds_sub
        vars_to_keep = [v for v in ['temperature', 'salinity'] if v in ds_depth_avg.variables]
        ds_monthly_list.append(ds_depth_avg[vars_to_keep].compute())

if ds_monthly_list:
    ds_year = xr.concat(ds_monthly_list, dim='time')
    ds_annual = ds_year.resample(time='YE').mean().compute()
    ds_annual.to_netcdf(f"en4_annual_temp_{year}.nc")
"""

def download_and_process_en4(start_year=1974, end_year=2024):
    print("Downloading EN4 Data (EN.4.2.2.analyses.g10)...")
    base_url = "https://www.metoffice.gov.uk/hadobs/en4/data/en4-2-1/EN.4.2.2/EN.4.2.2.analyses.g10.{}.zip"
    
    with open("process_year.py", "w") as f:
        f.write(process_year_script_content())
        
    for year in range(start_year, end_year + 1):
        zip_url = base_url.format(year)
        zip_filename = f"EN4_{year}.zip"
        
        try:
            print(f"Downloading {zip_url}...")
            urllib.request.urlretrieve(zip_url, zip_filename)
        except Exception as e:
            print(f"Failed to download year {year}: {e}")
            continue
            
        print(f"Extracting {zip_filename}...")
        with zipfile.ZipFile(zip_filename, 'r') as zip_ref:
            zip_ref.extractall("en4_temp")
            
        print(f"Processing year {year} in subprocess...")
        subprocess.run(["python", "process_year.py", str(year)], check=True)
            
        # Cleanup
        os.remove(zip_filename)
        shutil.rmtree("en4_temp", ignore_errors=True)
        
    print("Concatenating all EN4 years...")
    annual_files = glob.glob("en4_annual_temp_*.nc")
    if annual_files:
        with xr.open_mfdataset(annual_files, combine='by_coords') as ds_all:
            ds_all.to_netcdf("en4_annual_5_to_50m_part1.nc")
            
        for f in annual_files:
            os.remove(f)
        print("Saved to en4_annual_5_to_50m_part1.nc")
    else:
        print("No data processed.")
        
    if os.path.exists("process_year.py"):
        os.remove("process_year.py")

if __name__ == "__main__":
    download_and_process_en4(1900, 1973)
