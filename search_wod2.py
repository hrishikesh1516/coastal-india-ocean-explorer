import pandas as pd
from erddapy import ERDDAP

def search_erddap():
    try:
        e = ERDDAP(
            server="http://apdrc.soest.hawaii.edu/erddap",
            protocol="tabledap",
        )
        search_url = e.get_search_url(search_for="World Ocean Database", response="csv")
        df = pd.read_csv(search_url)
        print("Found datasets on APDRC:")
        print(df[["Dataset ID", "Title"]].head(10))
    except Exception as ex:
        print(f"Error APDRC: {ex}")

if __name__ == "__main__":
    search_erddap()
