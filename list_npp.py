import pandas as pd
from erddapy import ERDDAP

e = ERDDAP(server='https://coastwatch.pfeg.noaa.gov/erddap/', protocol='griddap')
df = pd.read_csv(e.get_search_url(response='csv', search_for='Primary Productivity'))
for i, row in df.iterrows():
    print(row['Dataset ID'], "---", row['Title'])
