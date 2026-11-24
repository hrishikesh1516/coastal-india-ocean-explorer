import xarray as xr
import os

def concat_en4():
    print("Concatenating part 1 (1900-1973) and part 2 (1974-2021)...")
    try:
        ds1 = xr.open_dataset('en4_annual_5_to_50m_part1.nc')
        ds2 = xr.open_dataset('en4_annual_5_to_50m_part2.nc')
        
        ds_combined = xr.concat([ds1, ds2], dim='time')
        ds_combined.to_netcdf('en4_annual_5_to_50m.nc')
        
        ds1.close()
        ds2.close()
        
        print("Successfully combined into en4_annual_5_to_50m.nc")
    except Exception as e:
        print(f"Failed to concatenate: {e}")

if __name__ == '__main__':
    concat_en4()
