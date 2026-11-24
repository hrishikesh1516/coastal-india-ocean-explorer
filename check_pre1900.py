import urllib.request
import os
import xarray as xr
import pandas as pd
import numpy as np

def download_and_check(filename):
    url = f"https://www.ncei.noaa.gov/data/oceans/ncei/wod/{filename}"
    if not os.path.exists(filename):
        print(f"Downloading {filename}...")
        urllib.request.urlretrieve(url, filename)
    
    ds = xr.open_dataset(filename)
    lat = ds['lat'].values
    lon = ds['lon'].values
    
    print(f"{filename}: {len(lat)} total profiles.")
    
    valid_profiles = np.where((lat >= 5) & (lat <= 25) & (lon >= 65) & (lon <= 90))[0]
    print(f"Found {len(valid_profiles)} casts in the Indian Subcontinent box.")
    
if __name__ == "__main__":
    download_and_check("wod_osd_pre1900.nc")
