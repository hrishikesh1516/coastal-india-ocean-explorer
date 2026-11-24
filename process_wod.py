import urllib.request
import os
import numpy as np

# Use netCDF4 or xarray
try:
    import xarray as xr
except ImportError:
    os.system("pip install xarray netCDF4")
    import xarray as xr

import pandas as pd

def process_wod_year(year):
    url = f"https://www.ncei.noaa.gov/data/oceans/ncei/wod/{year}/wod_osd_{year}.nc"
    filename = f"wod_osd_{year}.nc"
    
    print(f"Downloading {filename}...")
    urllib.request.urlretrieve(url, filename)
    print("Download complete. Processing...")
    
    # Load dataset
    ds = xr.open_dataset(filename)
    
    # The WOD NetCDF has variables like 'lat', 'lon', 'time', 'Temperature', 'Salinity', 'Oxygen'
    # WOD uses a ragged array format, meaning observations are 1D arrays indexed by cast.
    # But let's just dump it to a dataframe and filter.
    
    # Check variables
    print("Variables in dataset:", list(ds.variables))
    
    # We will close it and try to extract the useful stuff
    ds.close()

if __name__ == "__main__":
    process_wod_year(1950)
