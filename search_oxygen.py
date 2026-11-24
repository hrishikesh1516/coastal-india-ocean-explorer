import urllib.request, json, urllib.parse
query = "oxygen monthly"
url = f"https://coastwatch.pfeg.noaa.gov/erddap/search/index.json?page=1&itemsPerPage=10&searchFor={urllib.parse.quote(query)}"
print([row[-1] for row in json.loads(urllib.request.urlopen(url).read())['table']['rows']])
