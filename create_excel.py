import xarray as xr
import pandas as pd
import numpy as np
import os

def create_excel():
    print("Processing CMEMS NPP data...")
    ds_npp = xr.open_dataset('cmems_npp_annual.nc')
    
    # Subset 5-50m depth and average over depth, lat, lon
    if 'depth' in ds_npp.dims:
        ds_npp_5_50 = ds_npp.sel(depth=slice(5.0, 50.0))
        ds_npp_avg = ds_npp_5_50.mean(dim=['depth', 'latitude', 'longitude'])
    else:
        ds_npp_avg = ds_npp.mean(dim=['latitude', 'longitude'])
        
    df_npp = ds_npp_avg.to_dataframe().reset_index()
    # Handle time if it's datetime64
    df_npp['Year'] = pd.to_datetime(df_npp['time']).dt.year
    df_npp = df_npp.groupby('Year')['nppv'].mean().reset_index()
    df_npp = df_npp.rename(columns={'nppv': 'NPP (mg C/m3/day)'}) # typical NPP units
    
    print("Processing CMEMS Physical data (Temp, Salinity)...")
    ds_phy = xr.open_dataset('cmems_phy_annual_5_to_50m.nc')
    ds_phy_avg = ds_phy.mean(dim=['latitude', 'longitude'])
    df_phy = ds_phy_avg.to_dataframe().reset_index()
    df_phy['Year'] = pd.to_datetime(df_phy['time']).dt.year
    df_phy = df_phy.groupby('Year')[['thetao', 'so']].mean().reset_index()
    df_phy = df_phy.rename(columns={
        'thetao': 'Temperature (°C)',
        'so': 'Salinity (psu)'
    })
    # Merge on Year
    df_final = pd.merge(df_phy, df_npp, on='Year', how='outer')
    
    # Load Satellite NPP if it exists
    if os.path.exists('cmems_sat_npp_annual.nc'):
        print("Processing CMEMS Satellite NPP data...")
        ds_sat = xr.open_dataset('cmems_sat_npp_annual.nc')
        ds_sat_avg = ds_sat.mean(dim=['latitude', 'longitude'])
        df_sat = ds_sat_avg.to_dataframe().reset_index()
        df_sat['Year'] = pd.to_datetime(df_sat['time']).dt.year
        df_sat = df_sat.groupby('Year')['PP'].mean().reset_index()
        df_sat = df_sat.rename(columns={'PP': 'Satellite NPP (mg C/m2/day)'})
        df_final = pd.merge(df_final, df_sat, on='Year', how='outer')
        
    # Load EN4 if it exists
    if os.path.exists('en4_annual_5_to_50m.nc'):
        print("Processing EN4 data (Temp, Salinity)...")
        ds_en4 = xr.open_dataset('en4_annual_5_to_50m.nc')
        ds_en4_avg = ds_en4.mean(dim=['latitude', 'longitude'])
        df_en4 = ds_en4_avg.to_dataframe().reset_index()
        df_en4['Year'] = pd.to_datetime(df_en4['time']).dt.year
        df_en4 = df_en4.groupby('Year')[['temperature', 'salinity']].mean().reset_index()
        
        # Convert Kelvin to Celsius
        df_en4['temperature'] = df_en4['temperature'] - 273.15
        
        df_en4 = df_en4.rename(columns={
            'temperature': 'EN4 Temperature (°C)',
            'salinity': 'EN4 Salinity (psu)'
        })
        df_final = pd.merge(df_final, df_en4, on='Year', how='outer')
        
    # Sort by Year
    df_final = df_final.sort_values('Year').reset_index(drop=True)
    
    output_file = 'CMEMS_Annual_Averages_5_to_50m.xlsx'
    df_final.to_excel(output_file, index=False)
    print(f"Successfully generated {output_file}!")

if __name__ == '__main__':
    create_excel()
