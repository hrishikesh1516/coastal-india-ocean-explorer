from erddapy import ERDDAP
import pandas as pd

e = ERDDAP(
    server="https://coastwatch.pfeg.noaa.gov/erddap/",
    protocol="griddap"
)
e.dataset_id = "allDatasets"

# We want datasets with temp, salt, depth, starting before 1975
# Instead of searching advanced, let's just get the full dataframe and filter
df = pd.read_csv(e.get_search_url(response="csv", search_for="salinity depth"))

# Print some columns to understand what's there
print(df.columns)

# We want time_coverage_start < 1975
# time_coverage_start is usually ISO 8601
if 'time_coverage_start' in df.columns:
    df['start_year'] = df['time_coverage_start'].str[:4].astype(float)
    df_50 = df[df['start_year'] <= 1976]
    print(f"Datasets starting before 1976: {len(df_50)}")
    for _, row in df_50.iterrows():
        print(row['Dataset ID'], row['Title'], row['time_coverage_start'], row['time_coverage_end'])
else:
    print("Could not find time_coverage_start")
