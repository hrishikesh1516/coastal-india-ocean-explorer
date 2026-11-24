import urllib.request
import json

datasets = ['erdHadISST', 'nceiErsstv5', 'erdSoda331oceanmday', 'erdMH1ppmday']

for ds in datasets:
    try:
        url = f"https://coastwatch.pfeg.noaa.gov/erddap/info/{ds}/index.json"
        response = urllib.request.urlopen(url)
        data = json.loads(response.read())
        
        info = {}
        for row in data['table']['rows']:
            if row[0] == 'NC_GLOBAL' and row[2] in ('time_coverage_start', 'time_coverage_end'):
                info[row[2]] = row[4]
            if row[2] == 'altitude_coverage_start' or row[2] == 'altitude_coverage_end':
                info[row[2]] = row[4]
        print(f"Dataset: {ds}")
        print(info)
    except Exception as e:
        print(f"Error for dataset {ds}: {e}")
