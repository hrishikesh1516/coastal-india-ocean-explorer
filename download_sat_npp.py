import copernicusmarine
import xarray as xr
import os

def download_and_process_sat_npp():
    dataset_id = "cmems_obs-oc_glo_bgc-pp_my_l4-multi-4km_P1M"
    variable = "PP"
    
    lon_min, lon_max = 65.0, 90.0
    lat_min, lat_max = 5.0, 25.0
    
    print(f"\n--- Downloading Satellite NPP ({dataset_id}) ---")
    try:
        copernicusmarine.subset(
            dataset_id=dataset_id,
            variables=[variable],
            minimum_longitude=lon_min,
            maximum_longitude=lon_max,
            minimum_latitude=lat_min,
            maximum_latitude=lat_max,
            start_datetime="1998-01-01",
            end_datetime="2023-12-31",
            output_filename="cmems_sat_npp_monthly.nc",
            force_download=True
        )
        
        print("Calculating Annual Average for Satellite NPP...")
        ds_npp = xr.open_dataset("cmems_sat_npp_monthly.nc")
        ds_npp_annual = ds_npp.resample(time="YE").mean()
        ds_npp_annual.to_netcdf("cmems_sat_npp_annual.nc")
        ds_npp.close()
        
        os.remove("cmems_sat_npp_monthly.nc")
        print("Saved to cmems_sat_npp_annual.nc")
    except Exception as e:
        print(f"Failed to process Satellite NPP data: {e}")

if __name__ == "__main__":
    download_and_process_sat_npp()
