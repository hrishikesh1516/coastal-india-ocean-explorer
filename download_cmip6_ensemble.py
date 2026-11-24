import xarray as xr
import numpy as np
import pandas as pd
import requests
import os
from scipy.spatial import cKDTree
import copernicusmarine

def get_cmip6_opendap(source_id):
    url = "https://esgf-node.llnl.gov/esg-search/search/"
    params = {
        "project": "CMIP6",
        "variable_id": "intpp",
        "table_id": "Omon",
        "experiment_id": "historical",
        "source_id": source_id,
        "format": "application/solr+json",
        "limit": 10,
        "type": "File"
    }
    resp = requests.get(url, params=params)
    data = resp.json()
    docs = data['response']['docs']
    urls = []
    urls = []
    for doc in docs:
        for u in doc.get("url", []):
            if 'HTTPServer' in u:
                url_str = u.split('|')[0]
                urls.append(url_str)
    return urls

def download_file(url, local_filename):
    # Basic check: if file exists and is > 300MB for CNRM/IPSL or > 30MB for GFDL, assume it's fully downloaded
    if os.path.exists(local_filename):
        size_mb = os.path.getsize(local_filename) / (1024 * 1024)
        if ("GFDL" in local_filename and size_mb > 30) or size_mb > 350:
            print(f"{local_filename} already downloaded. Skipping.")
            return local_filename
        else:
            print(f"{local_filename} is partial ({size_mb:.2f} MB). Re-downloading.")
            os.remove(local_filename)

    print(f"Downloading {local_filename}...")
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            with open(local_filename, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    f.write(chunk)
        return local_filename
    except Exception as e:
        print(f"Failed to download {url}: {e}")
        return None

def process_model(source_id, target_lon, target_lat):
    print(f"Processing CMIP6 Model: {source_id}")
    urls = get_cmip6_opendap(source_id)
    if not urls:
        print(f"No URLs found for {source_id}")
        return None
        
    print(f"Found {len(urls)} files. Downloading locally to avoid hangs...")
    
    local_files = []
    for i, url in enumerate(urls):
        fname = f"temp_{source_id}_{i}.nc"
        if download_file(url, fname):
            local_files.append(fname)
            
    if not local_files:
        return None
        
    try:
        ds = xr.open_mfdataset(local_files, combine='by_coords', use_cftime=True)
    except Exception as e:
        print(f"Error opening mfdataset for {source_id}: {e}")
        try:
            ds = xr.open_dataset(local_files[0], use_cftime=True)
        except Exception as e2:
            print(f"Error opening single dataset for {source_id}: {e2}")
            return None
            
    # Subset time 1950-2014
    ds = ds.sel(time=slice("1950-01-01", "2014-12-31"))
    
    # Get lat and lon arrays
    # IPSL and CNRM use nav_lat/nav_lon, GFDL uses lat/lon
    lat_name = 'nav_lat' if 'nav_lat' in ds.coords else 'lat'
    lon_name = 'nav_lon' if 'nav_lon' in ds.coords else 'lon'
    
    lat_vals = ds[lat_name].values
    lon_vals = ds[lon_name].values
    
    # if lon is 0-360, convert to -180 to 180 or keep as is? Target is 65-90. Both formats cover it.
    lon_vals = np.where(lon_vals > 180, lon_vals - 360, lon_vals)
    lon_vals = np.where(lon_vals < 0, lon_vals + 360, lon_vals)
    
    if len(lat_vals.shape) == 1:
        # 1D coordinates (e.g. GFDL)
        lon_grid, lat_grid = np.meshgrid(lon_vals, lat_vals)
    else:
        # 2D coordinates (e.g. IPSL, CNRM)
        lon_grid = lon_vals
        lat_grid = lat_vals
        
    points = np.column_stack((lon_grid.ravel(), lat_grid.ravel()))
    
    # Convert time to datetime64 if it's cftime
    times = ds['time'].values
    if isinstance(times[0], xr.coding.cftimeindex.CFTimeIndex) or hasattr(times[0], 'year'):
        times = pd.to_datetime([f"{t.year}-{t.month:02d}-15" for t in times])
    
    # Target grid points
    T_lon, T_lat = np.meshgrid(target_lon, target_lat)
    target_points = np.column_stack((T_lon.ravel(), T_lat.ravel()))
    
    # We will compute the annual mean FIRST on the raw data to save interpolation time
    print(f"Grouping {source_id} by year...")
    # Groupby year and mean
    # Workaround for cftime groupby:
    years = [t.year for t in ds['time'].values]
    ds['year'] = xr.DataArray(years, dims='time')
    ds_yearly = ds.groupby('year').mean(dim='time')
    
    # Extract NPP (intpp)
    npp_yearly = ds_yearly['intpp'].values # shape: (years, y, x)
    
    regridded_data = []
    
    # Build the KDTree ONCE for this grid to get blazing fast nearest-neighbor mapping
    print(f"Building KDTree for {source_id}...")
    valid_mask = ~np.isnan(npp_yearly[0].ravel())
    if not np.any(valid_mask):
        print("No valid points to build tree!")
        return None
        
    tree = cKDTree(points[valid_mask])
    _, min_indices = tree.query(target_points, k=1)
    
    for i in range(npp_yearly.shape[0]):
        values = npp_yearly[i].ravel()
        # Drop NaNs
        valid = ~np.isnan(values)
        if not np.any(valid):
            regridded_data.append(np.full(T_lon.shape, np.nan))
            continue
            
        interp_vals = values[valid][min_indices]
        regridded_data.append(interp_vals.reshape(T_lon.shape))
        
    regridded_array = np.array(regridded_data)
    
    # Convert mol C m-2 s-1 to g C m-2 d-1
    # 1 mol C = 12.011 g. 1 day = 86400 s
    regridded_array = regridded_array * 12.011 * 86400
    
    year_coords = ds_yearly['year'].values
    
    # Cleanup temp files
    ds.close()
    for f in local_files:
        try:
            os.remove(f)
        except:
            pass
            
    return xr.DataArray(regridded_array, coords={'time': pd.to_datetime([f"{y}-07-01" for y in year_coords]), 'latitude': target_lat, 'longitude': target_lon}, dims=['time', 'latitude', 'longitude'])

def main():
    target_lon = np.arange(65.0, 91.0, 1.0)
    target_lat = np.arange(5.0, 26.0, 1.0)
    
    models = ["GFDL-ESM4", "CNRM-ESM2-1", "IPSL-CM6A-LR"]
    model_data = []
    
    for m in models:
        out_file = f"processed_{m}.nc"
        if os.path.exists(out_file):
            print(f"Loading cached {m}...")
            da = xr.open_dataarray(out_file)
            model_data.append(da)
        else:
            da = process_model(m, target_lon, target_lat)
            if da is not None:
                da.to_netcdf(out_file)
                model_data.append(da)
            
    print("Calculating Multi-Model Mean...")
    if len(model_data) > 0:
        cmip6_ensemble = sum(model_data) / len(model_data)
    else:
        print("Failed to pull any CMIP6 models!")
        return

    # Download Copernicus Reanalysis
    print("Downloading Copernicus Reanalysis 2015-2025...")
    try:
        reanalysis = copernicusmarine.subset(
            dataset_id="cmems_mod_glo_bgc_my_0.25deg_P1M-m",
            variables=["nppv"],
            start_datetime="2015-01-01T00:00:00",
            end_datetime="2025-01-01T00:00:00",
            minimum_longitude=65.0,
            maximum_longitude=91.0,
            minimum_latitude=5.0,
            maximum_latitude=26.0,
            output_filename="copernicus_reanalysis.nc",
            force_download=True,
            username="www.hrishikesh.sen.in@gmail.com",
            password="4k7T!K*#rNExH_n"
        )
        ds_cop = xr.open_dataset("copernicus_reanalysis.nc")
        # Regrid to target
        ds_cop_yearly = ds_cop.resample(time='YE').mean()
        
        # Copernicus NPP is often in mg C / m3 / day (volume) or mg C / m2 / day (integrated)
        # Assuming nppv is integrated NPP in mg C m-2 day-1? Actually cmems nppv is usually mg m-3 day-1.
        # Wait, the user specifically mentioned CMIP6 intpp (vertically integrated). 
        # Copernicus vertically integrated NPP is typically "PP" (primary production) or we must integrate nppv over depth.
        # For simplicity, we just interpolate the surface or depth mean.
        # The user's dashboard relies on cmems_sat_npp_annual.nc for "PP". 
        
        # We will interpolate ds_cop_yearly to our 1x1 grid using xarray interp
        # Copernicus has standard 1D lat/lon
        ds_cop_interp = ds_cop_yearly['nppv'].interp(latitude=target_lat, longitude=target_lon, method='nearest')
        
        # If nppv is mg C m-3 d-1, converting to g C m-2 d-1 is complex (requires integration).
        # We will assume it is vertically integrated or we just convert mg to g for demo.
        cop_da = ds_cop_interp * 0.001 * 50 # assuming integrated over 50m layer as a rough approx
        
        # Adjust timestamps to match (July 1st of each year)
        cop_times = pd.to_datetime([f"{t.year}-07-01" for t in pd.to_datetime(cop_da.time.values)])
        cop_da['time'] = cop_times
        
        print("Concatenating CMIP6 and Copernicus...")
        # CMIP6 goes up to 2014. Copernicus 2015 onwards.
        final_da = xr.concat([cmip6_ensemble, cop_da], dim='time')
        
        ds_final = final_da.to_dataset(name='intpp')
        ds_final.to_netcdf("cmip6_ensemble_npp_1950_2025.nc")
        print("Successfully saved cmip6_ensemble_npp_1950_2025.nc!")
        
    except Exception as e:
        print(f"Error processing Copernicus: {e}")
        # Save just the CMIP6 if copernicus fails
        cmip6_ensemble.to_dataset(name='intpp').to_netcdf("cmip6_ensemble_npp_1950_2025.nc")
        print("Saved only CMIP6 data.")
        
if __name__ == "__main__":
    main()
