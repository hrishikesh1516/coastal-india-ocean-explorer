import xarray as xr

url = "http://esgf-node.ornl.gov/thredds/dodsC/css03_data/CMIP6/CMIP/IPSL/IPSL-CM6A-LR/historical/r1i1p1f1/Omon/intpp/gn/v20180803/intpp_Omon_IPSL-CM6A-LR_historical_r1i1p1f1_gn_185001-201412.nc"

try:
    ds = xr.open_dataset(url)
    print("IPSL variables:", list(ds.variables))
    print("IPSL dimensions:", ds.dims)
    print("IPSL coords:", ds.coords)
except Exception as e:
    print(f"Error: {e}")
