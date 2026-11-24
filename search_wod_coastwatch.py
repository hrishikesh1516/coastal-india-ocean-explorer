from erddapy import ERDDAP
import pandas as pd

try:
    e = ERDDAP(server="https://coastwatch.pfeg.noaa.gov/erddap/", protocol="tabledap")
    url = e.get_search_url(response="csv", search_for="world ocean database")
    df = pd.read_csv(url)
    print(df[['Dataset ID', 'Title']].head(20))
except Exception as ex:
    print(f"Error: {ex}")
