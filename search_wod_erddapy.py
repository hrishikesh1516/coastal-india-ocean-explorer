from erddapy import ERDDAP
import pandas as pd

try:
    e = ERDDAP(server="https://data.nodc.noaa.gov/erddap/", protocol="tabledap")
    url = e.get_search_url(response="csv", search_for="wod osd")
    df = pd.read_csv(url)
    print(df[['Dataset ID', 'Title']].head(10))
except Exception as ex:
    print(f"Error on NCEI/NODC: {ex}")

try:
    e = ERDDAP(server="https://upwell.pfeg.noaa.gov/erddap/", protocol="tabledap")
    url = e.get_search_url(response="csv", search_for="wod")
    df = pd.read_csv(url)
    print(df[['Dataset ID', 'Title']].head(10))
except Exception as ex:
    print(f"Error on PFEG: {ex}")
