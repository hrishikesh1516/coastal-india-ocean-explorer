import copernicusmarine
import xarray as xr
import os

def download_nutrients():
    lon_min, lon_max = 65.0, 90.0
    lat_min, lat_max = 5.0, 25.0
    
    bgc_dataset_id = "cmems_mod_glo_bgc_my_0.25deg_P1M-m"
    # standard BGC variables: o2 (oxygen), no3 (nitrate), po4 (phosphate)
    bgc_vars = ["o2", "no3", "po4"]
    
    print(f"\n--- Downloading BGC Nutrients ({bgc_dataset_id}) ---")
    try:
        copernicusmarine.subset(
            dataset_id=bgc_dataset_id,
            variables=bgc_vars,
            minimum_longitude=lon_min,
            maximum_longitude=lon_max,
            minimum_latitude=lat_min,
            maximum_latitude=lat_max,
            minimum_depth=5.0,
            maximum_depth=50.0,
            start_datetime="1993-01-01",
            end_datetime="1997-12-31",
            output_filename="cmems_nutrients_monthly.nc",
            force_download=True
        )
        
        print("Calculating Annual Average for BGC Nutrients...")
        ds_bgc = xr.open_dataset("cmems_nutrients_monthly.nc")
        
        if 'depth' in ds_bgc.dims:
            ds_bgc_depth_avg = ds_bgc.mean(dim='depth', keep_attrs=True)
        else:
            ds_bgc_depth_avg = ds_bgc
            
        ds_bgc_annual = ds_bgc_depth_avg.resample(time="YE").mean()
        ds_bgc_annual.to_netcdf("cmems_nutrients_annual_5_to_50m.nc")
        ds_bgc.close()
        os.remove("cmems_nutrients_monthly.nc")
        print("Saved to cmems_nutrients_annual_5_to_50m.nc")
    except Exception as e:
        print(f"Failed to process BGC data: {e}")

if __name__ == "__main__":
    download_nutrients()
