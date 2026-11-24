from erddapy import ERDDAP
import pandas as pd

e = ERDDAP(server="https://coastwatch.pfeg.noaa.gov/erddap/", protocol="griddap")
url = e.get_search_url(response="csv", search_for="woa oxygen")
try:
    df = pd.read_csv(url)
    print(df[['Dataset ID', 'Title']].head(10))
except Exception as ex:
    print(ex)
