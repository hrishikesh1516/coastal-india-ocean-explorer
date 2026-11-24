import xarray as xr
import pandas as pd
from erddapy import ERDDAP
import os
import time

def is_valid_nc(filename):
    if not os.path.exists(filename): return False
    try:
        ds = xr.open_dataset(filename)
        ds.close()
        return True
    except:
        return False

def download_and_process_soda():
    print("Downloading SST and Salinity from SODA (erdSoda331oceanmday) year by year...")
    e = ERDDAP(
        server="https://coastwatch.pfeg.noaa.gov/erddap/",
        protocol="griddap",
    )
    e.dataset_id = "erdSoda331oceanmday"
    
    annual_means = []
    
    for year in range(1980, 2016):
        filename = f"soda_subset_{year}.nc"
        
        if not is_valid_nc(filename):
            if os.path.exists(filename):
                os.remove(filename)
            
            print(f"Downloading data for year {year}...")
            
            for attempt in range(3):
                try:
                    e.griddap_initialize()
                    e.variables = ["temp", "salt"]
                    e.constraints['time>='] = f"{year}-01-16T00:00:00Z"
                    e.constraints['time<='] = f"{year}-12-16T00:00:00Z"
                    e.constraints['depth>='] = 5.0
                    e.constraints['depth<='] = 50.0
                    e.constraints['latitude>='] = 5.0
                    e.constraints['latitude<='] = 25.0
                    e.constraints['longitude>='] = 65.0
                    e.constraints['longitude<='] = 90.0
                    
                    nc_data = e.to_xarray(requests_kwargs={'timeout': 600})
                    
                    if 'depth' in nc_data.dims:
                        ds_depth_avg = nc_data.mean(dim='depth', keep_attrs=True)
                    else:
                        ds_depth_avg = nc_data
                    
                    ds_annual = ds_depth_avg.resample(time='YE').mean()
                    ds_annual.to_netcdf(filename)
                    time.sleep(2)
                    break
                except Exception as ex:
                    print(f"Attempt {attempt+1} failed for {year}: {ex}")
                    time.sleep(5)
                
        if is_valid_nc(filename):
            print(f"Loading {filename}...")
            ds_annual = xr.open_dataset(filename)
            annual_means.append(ds_annual)
            
    if annual_means:
        print("Concatenating SODA annual data...")
        ds_all = xr.concat(annual_means, dim='time')
        ds_all.to_netcdf("soda_annual_5_to_50m.nc")
        
        print("Saving spatial mean to CSV...")
        ds_spatial_mean = ds_all.mean(dim=['latitude', 'longitude'])
        df = ds_spatial_mean.to_dataframe()
        if 'temp' in df.columns and 'salt' in df.columns:
            df = df[['temp', 'salt']]
        df.to_csv("soda_annual_mean_time_series.csv")
    print("SODA processing complete.\n")

def download_and_process_npp():
    print("Downloading NPP from Aqua MODIS (erdMH1ppmday) year by year...")
    e = ERDDAP(
        server="https://coastwatch.pfeg.noaa.gov/erddap/",
        protocol="griddap",
    )
    e.dataset_id = "erdMH1ppmday"
    
    annual_means = []
    
    for year in range(2003, 2024): # 2024 is incomplete, we can stop at 2023
        filename = f"npp_subset_{year}.nc"
        if not is_valid_nc(filename):
            if os.path.exists(filename):
                os.remove(filename)
            
            print(f"Downloading data for year {year}...")
            for attempt in range(3):
                try:
                    e.griddap_initialize()
                    e.variables = ["productivity"]
                    if year == 2003:
                        e.constraints['time>='] = "2003-02-16T00:00:00Z"
                    else:
                        e.constraints['time>='] = f"{year}-01-16T00:00:00Z"
                    e.constraints['time<='] = f"{year}-12-16T23:59:59Z"
                    e.constraints['latitude>='] = 5.0
                    e.constraints['latitude<='] = 25.0
                    e.constraints['longitude>='] = 65.0
                    e.constraints['longitude<='] = 90.0
                    
                    nc_data = e.to_xarray(requests_kwargs={'timeout': 600})
                    
                    if 'altitude' in nc_data.dims:
                        nc_data = nc_data.squeeze('altitude', drop=True)
                        
                    ds_annual = nc_data.resample(time='YE').mean()
                    ds_annual.to_netcdf(filename)
                    time.sleep(2)
                    break
                except Exception as ex:
                    print(f"Attempt {attempt+1} failed for {year}: {ex}")
                    time.sleep(5)
                
        if is_valid_nc(filename):
            print(f"Loading {filename}...")
            ds_annual = xr.open_dataset(filename)
            annual_means.append(ds_annual)
            
    if annual_means:
        print("Concatenating NPP annual data...")
        ds_all = xr.concat(annual_means, dim='time')
        ds_all.to_netcdf("npp_annual_surface.nc")
        
        print("Saving spatial mean to CSV...")
        ds_spatial_mean = ds_all.mean(dim=['latitude', 'longitude'])
        df = ds_spatial_mean.to_dataframe()
        if 'productivity' in df.columns:
            df = df[['productivity']]
        df.to_csv("npp_annual_mean_time_series.csv")
    print("NPP processing complete.\n")


if __name__ == "__main__":
    download_and_process_soda()
    download_and_process_npp()
