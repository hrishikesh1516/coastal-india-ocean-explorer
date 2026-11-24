import copernicusmarine
import xarray as xr
import os
import getpass

def download_cmems():
    print("This script uses the Copernicus Marine Toolbox.")
    print("If you haven't run 'copernicusmarine login' in the terminal, you may be prompted for credentials.")
    
    # Bounding box
    lon_min, lon_max = 65.0, 90.0
    lat_min, lat_max = 5.0, 25.0
    
    # Dataset 1: Biogeochemistry (NPP)
    # cmems_mod_glo_bgc_my_0.25_P1M-m is the Global Ocean Biogeochemistry Hindcast (Monthly)
    bgc_dataset_id = "cmems_mod_glo_bgc_my_0.25deg_P1M-m"
    bgc_var = "nppv"
    
    print(f"\n--- Downloading BGC NPP ({bgc_dataset_id}) ---")
    try:
        copernicusmarine.subset(
            dataset_id=bgc_dataset_id,
            variables=[bgc_var],
            minimum_longitude=lon_min,
            maximum_longitude=lon_max,
            minimum_latitude=lat_min,
            maximum_latitude=lat_max,
            start_datetime="1993-01-01",
            end_datetime="2023-12-31",
            output_filename="cmems_npp_monthly.nc",
            force_download=True
        )
        
        print("Calculating Annual Average for BGC NPP...")
        ds_bgc = xr.open_dataset("cmems_npp_monthly.nc")
        ds_bgc_annual = ds_bgc.resample(time="YE").mean()
        ds_bgc_annual.to_netcdf("cmems_npp_annual.nc")
        ds_bgc.close()
        os.remove("cmems_npp_monthly.nc")
        print("Saved to cmems_npp_annual.nc")
    except Exception as e:
        print(f"Failed to process BGC data: {e}")

    # Dataset 2: Physical Reanalysis (Temp, Salt)
    # cmems_mod_glo_phy_my_0.083deg_P1M-m is the GLORYS12V1 Global Reanalysis (Monthly)
    phy_dataset_id = "cmems_mod_glo_phy_my_0.083deg_P1M-m"
    phy_vars = ["thetao", "so"]
    
    print(f"\n--- Downloading Physical Data ({phy_dataset_id}) ---")
    try:
        copernicusmarine.subset(
            dataset_id=phy_dataset_id,
            variables=phy_vars,
            minimum_longitude=lon_min,
            maximum_longitude=lon_max,
            minimum_latitude=lat_min,
            maximum_latitude=lat_max,
            minimum_depth=5.0,
            maximum_depth=50.0,
            start_datetime="1993-01-01",
            end_datetime="2023-12-31",
            output_filename="cmems_phy_monthly.nc",
            force_download=True
        )
        
        print("Calculating Annual Average for Physical Data...")
        ds_phy = xr.open_dataset("cmems_phy_monthly.nc")
        if 'depth' in ds_phy.dims:
            ds_phy_depth_avg = ds_phy.mean(dim='depth', keep_attrs=True)
        else:
            ds_phy_depth_avg = ds_phy
            
        ds_phy_annual = ds_phy_depth_avg.resample(time="YE").mean()
        ds_phy_annual.to_netcdf("cmems_phy_annual_5_to_50m.nc")
        ds_phy.close()
        os.remove("cmems_phy_monthly.nc")
        print("Saved to cmems_phy_annual_5_to_50m.nc")
    except Exception as e:
        print(f"Failed to process Physical data: {e}")

if __name__ == "__main__":
    download_cmems()
