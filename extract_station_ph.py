import numpy as np
import pandas as pd
import xarray as xr

stations = [
    (1, "Tajpur", 21.66, 21.6667, 87.5000),
    (2, "Dogra", 21.57, 21.5833, 87.1667),
    (3, "Chandipur", 21.46, 21.5000, 87.0000),
    (4, "Paradeep", 20.26, 20.2500, 86.5833),
    (5, "Chandrabhaga", 19.86, 19.8333, 85.9167),
    (6, "Arjipalli", 19.31, 19.3333, 85.0833),
    (7, "Gopalpur", 19.25, 19.2500, 84.8333),
    (8, "Yekuvuru", 18.86, 18.8333, 84.5833),
    (9, "Kalingapatnam", 18.33, 18.3333, 84.1667),
    (10, "Konada", 18.01, 18.0000, 83.5833),
    (11, "Bheemunipatnam", 17.90, 17.9167, 83.5000),
    (12, "Yarada", 17.66, 17.6667, 83.2500),
    (13, "Polavarem", 17.02, 17.0000, 82.3333),
    (14, "Manginipudi", 16.24, 16.2500, 81.2500),
    (15, "Koduru", 15.95, 15.9167, 81.0833),
    (16, "Ramapuram", 15.78, 15.7500, 80.2500),
    (17, "Binginapalli", 15.21, 15.2500, 80.0833),
    (18, "Thummalapentha", 14.90, 14.9167, 80.0833),
    (19, "Mypadu", 14.51, 14.5000, 80.1667),
    (20, "Srinivasa Sathravam", 14.15, 14.1667, 80.1667),
    (21, "Pambali", 13.94, 13.9167, 80.1667),
    (22, "Pulicat", 13.44, 13.4167, 80.3333),
    (23, "Broken Bridge", 13.01, 13.0000, 80.2500),
    (24, "Neelangarai", 12.95, 12.9167, 80.2500),
    (25, "Vayalur", 12.45, 12.4167, 80.0833),
    (26, "Pondicherry University", 12.02, 12.0000, 79.8333),
    (27, "Singarathope", 11.72, 11.7500, 79.8333),
    (28, "Thirumullaivasal", 11.27, 11.2500, 79.8333),
    (29, "Karaikal", 10.92, 10.9167, 79.8333),
    (30, "VKP Beach", 10.56, 10.5833, 79.8333),
    (31, "Kodiyakarai", 10.27, 10.2500, 79.3333),
    (32, "Athiyuthur", 9.40, 9.4167, 78.9167),
    (33, "Gopalapattinam", 9.24, 9.2500, 78.7500),
    (34, "Dhanushkodi", 9.22, 9.2500, 78.7500),
    (35, "Avudaiyalpuram", 8.19, 8.1667, 77.6667),
    (36, "Muthunagar", 8.81, 8.8333, 78.1667),
    (37, "Manapadu", 8.37, 8.3333, 77.9167),
    (38, "Alavangulam", 9.15, 9.1667, 78.5000),
]

ds = xr.open_dataset("cmems_ph_annual_5_to_50m.nc")
years = pd.to_datetime(ds["time"].values).year
lats = ds["latitude"].values
lons = ds["longitude"].values
ph_data = ds["ph"].values  # shape: (time, lat, lon)

# Valid ocean mask (non-NaN across all timesteps)
valid_mask = ~np.isnan(ph_data).all(axis=0)
lon_grid, lat_grid = np.meshgrid(lons, lats)
valid_lats = lat_grid[valid_mask]
valid_lons = lon_grid[valid_mask]

summary_rows = []
yearly_rows = []

for sid, name, st_lat, ext_lat, ext_lon in stations:
    # Find nearest valid ocean grid cell
    dists = np.sqrt((valid_lats - ext_lat) ** 2 + (valid_lons - ext_lon) ** 2)
    min_idx = np.argmin(dists)
    matched_lat = float(valid_lats[min_idx])
    matched_lon = float(valid_lons[min_idx])

    lat_i = int(np.where(lats == matched_lat)[0][0])
    lon_i = int(np.where(lons == matched_lon)[0][0])

    series = ph_data[:, lat_i, lon_i]
    mean_ph = float(np.nanmean(series))
    min_ph = float(np.nanmin(series))
    max_ph = float(np.nanmax(series))

    summary_rows.append({
        "ID": sid,
        "Station Name": name,
        "Station Lat (°N)": st_lat,
        "Extracted Lat (°N)": ext_lat,
        "Extracted Lon (°E)": ext_lon,
        "Matched Ocean Grid Lat (°N)": matched_lat,
        "Matched Ocean Grid Lon (°E)": matched_lon,
        "Mean pH (1993-2025)": round(mean_ph, 4),
        "Min pH": round(min_ph, 4),
        "Max pH": round(max_ph, 4),
    })

    row_dict = {
        "ID": sid,
        "Station Name": name,
        "Extracted Lat (°N)": ext_lat,
        "Extracted Lon (°E)": ext_lon,
        "Matched Grid Lat (°N)": matched_lat,
        "Matched Grid Lon (°E)": matched_lon,
    }
    for y, val in zip(years, series):
        row_dict[str(y)] = round(float(val), 4)
    yearly_rows.append(row_dict)

df_summary = pd.DataFrame(summary_rows)
df_yearly = pd.DataFrame(yearly_rows)

out_file = "East_Coast_Stations_pH_1993_2025.xlsx"
with pd.ExcelWriter(out_file, engine="openpyxl") as writer:
    df_summary.to_excel(writer, sheet_name="Station_Summary", index=False)
    df_yearly.to_excel(writer, sheet_name="Annual_pH_1993_2025", index=False)

print(f"Saved {out_file} successfully!")
print(df_summary[["ID", "Station Name", "Mean pH (1993-2025)", "Min pH", "Max pH"]].to_string(index=False))
