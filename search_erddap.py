import urllib.request
import json

def search_erddap(query):
    url = f"https://coastwatch.pfeg.noaa.gov/erddap/search/index.json?page=1&itemsPerPage=100&searchFor={urllib.parse.quote(query)}"
    try:
        response = urllib.request.urlopen(url)
        data = json.loads(response.read())
        results = []
        for row in data['table']['rows']:
            results.append({
                'id': row[-1], # Dataset ID
                'title': row[0]
            })
        return results
    except Exception as e:
        print(f"Error for query {query}: {e}")
        return []

print("SST datasets:")
sst_results = search_erddap("sea surface temperature monthly")
for r in sst_results[:5]: print(r)

print("\nSalinity datasets:")
sal_results = search_erddap("salinity monthly")
for r in sal_results[:5]: print(r)

print("\nNPP datasets:")
npp_results = search_erddap("primary production monthly")
for r in npp_results[:5]: print(r)
