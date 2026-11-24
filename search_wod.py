import pandas as pd
from erddapy import ERDDAP

def search_erddap():
    # We can try a few known ERDDAP servers or just use standard coastwatch
    e = ERDDAP(
        server="https://coastwatch.pfeg.noaa.gov/erddap",
        protocol="tabledap",
    )
    # Search for WOD
    search_url = e.get_search_url(search_for="World Ocean Database", response="csv")
    try:
        df = pd.read_csv(search_url)
        print("Found datasets on CoastWatch:")
        print(df[["Dataset ID", "Title"]].head(10))
    except Exception as ex:
        print(f"Error: {ex}")

if __name__ == "__main__":
    search_erddap()
