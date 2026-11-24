import xarray as xr
import gsw
import numpy as np
import argparse
import os

def process_wod_netcdf(input_nc, output_nc):
    """
    Reads a WOD NetCDF file containing Temperature, Salinity, and Dissolved Oxygen.
    Calculates Apparent Oxygen Utilization (AOU) and estimates Nitrates and Phosphates using Redfield Ratios.
    Saves the result as a new NetCDF file suitable for viewing in NASA Panoply.
    """
    print(f"Loading NetCDF data from {input_nc}...")
    if not os.path.exists(input_nc):
        print(f"File {input_nc} does not exist.")
        return
        
    try:
        ds = xr.open_dataset(input_nc)
    except Exception as e:
        print(f"Error loading NetCDF: {e}")
        return
        
    # WOD NetCDF variables vary slightly depending on the exact source.
    # WODSelect typically uses 'Temperature', 'Salinity', 'Oxygen' or 't', 'S', 'O2'
    # We will try to dynamically find the correct variable names.
    var_map = {
        'temp': [v for v in ds.variables if 'temp' in v.lower() or v == 't'],
        'salt': [v for v in ds.variables if 'sal' in v.lower() or v == 's' or v == 'S'],
        'oxy':  [v for v in ds.variables if 'oxy' in v.lower() or 'o2' in v.lower()],
        'lat':  [v for v in ds.variables if 'lat' in v.lower()],
        'lon':  [v for v in ds.variables if 'lon' in v.lower()],
        'pres': [v for v in ds.variables if 'pres' in v.lower() or 'depth' in v.lower() or 'z' == v.lower()]
    }
    
    # Extract the first matching variable for each
    temp_var = var_map['temp'][0] if var_map['temp'] else None
    salt_var = var_map['salt'][0] if var_map['salt'] else None
    oxy_var = var_map['oxy'][0] if var_map['oxy'] else None
    lat_var = var_map['lat'][0] if var_map['lat'] else None
    lon_var = var_map['lon'][0] if var_map['lon'] else None
    pres_var = var_map['pres'][0] if var_map['pres'] else None
    
    if not all([temp_var, salt_var, oxy_var, lat_var, lon_var, pres_var]):
        print("Warning: Could not find all necessary variables in the NetCDF.")
        print(f"Found variables: {list(ds.variables.keys())}")
        print("Please check the variable names in your WOD NetCDF file.")
        return
        
    print(f"Using variables: Temp={temp_var}, Salt={salt_var}, Oxy={oxy_var}, Pres={pres_var}")
    
    # Extract data arrays
    t = ds[temp_var]
    sp = ds[salt_var]
    o2 = ds[oxy_var]
    p = ds[pres_var]
    lat = ds[lat_var]
    lon = ds[lon_var]
    
    print("Calculating Absolute Salinity and Conservative Temperature...")
    # Broadcast lat/lon to the shape of the data if necessary
    # Note: WOD profile data sometimes has lat/lon as 1D arrays per cast
    
    # Calculate Absolute Salinity (SA)
    SA = gsw.SA_from_SP(sp, p, lon, lat)
    ds['Absolute_Salinity'] = SA
    ds['Absolute_Salinity'].attrs = {'units': 'g/kg', 'long_name': 'Absolute Salinity'}
    
    # Calculate Conservative Temperature (CT)
    CT = gsw.CT_from_t(SA, t, p)
    ds['Conservative_Temperature'] = CT
    ds['Conservative_Temperature'].attrs = {'units': 'degC', 'long_name': 'Conservative Temperature'}
    
    print("Calculating Oxygen Saturation...")
    # Calculate Oxygen Saturation (umol/kg)
    O2_sat = gsw.O2sol(SA, CT, p, lon, lat)
    ds['Oxygen_Sat'] = O2_sat
    ds['Oxygen_Sat'].attrs = {'units': 'umol/kg', 'long_name': 'Oxygen Saturation'}
    
    print("Calculating Apparent Oxygen Utilization (AOU)...")
    # AOU = O2_sat - O2_measured
    # Note: Ensure that the 'Oxygen' variable from your WOD data is in umol/kg!
    # If it is in ml/L, multiply by 44.66. Assuming umol/kg here.
    AOU = O2_sat - o2
    ds['AOU'] = AOU
    ds['AOU'].attrs = {'units': 'umol/kg', 'long_name': 'Apparent Oxygen Utilization'}
    
    print("Estimating Nutrients using Redfield Ratios...")
    # Redfield Ratio: -O2 : N : P = 138 : 16 : 1
    NO3_est = (16 / 138) * AOU
    PO4_est = (1 / 138) * AOU
    
    # Filter negative values using xarray's where
    NO3_est = NO3_est.where(NO3_est > 0, 0)
    PO4_est = PO4_est.where(PO4_est > 0, 0)
    
    ds['Estimated_Nitrate'] = NO3_est
    ds['Estimated_Nitrate'].attrs = {'units': 'umol/kg', 'long_name': 'Estimated Nitrate (via AOU)'}
    
    ds['Estimated_Phosphate'] = PO4_est
    ds['Estimated_Phosphate'].attrs = {'units': 'umol/kg', 'long_name': 'Estimated Phosphate (via AOU)'}
    
    print(f"Saving estimated data to {output_nc}...")
    ds.to_netcdf(output_nc)
    print("Processing complete. You can now open this file in NASA Panoply!")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Estimate historical nutrients from WOD NetCDF data.")
    parser.add_argument("input_nc", help="Path to the input WOD NetCDF (.nc) file")
    parser.add_argument("output_nc", help="Path to save the output NetCDF file for Panoply")
    args = parser.parse_args()
    
    process_wod_netcdf(args.input_nc, args.output_nc)
