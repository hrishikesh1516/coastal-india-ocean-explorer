import requests
import json

def find_cmip6_urls():
    url = "https://esgf-node.llnl.gov/esg-search/search/"
    params = {
        "project": "CMIP6",
        "variable_id": "intpp",
        "table_id": "Omon",
        "experiment_id": "historical",
        "source_id": "GFDL-ESM4,CNRM-ESM2-1,IPSL-CM6A-LR",
        "format": "application/solr+json",
        "limit": 100,
        "type": "File"
    }
    
    resp = requests.get(url, params=params)
    data = resp.json()
    
    docs = data['response']['docs']
    print(f"Found {len(docs)} files.")
    
    models = {}
    for doc in docs:
        source_id = doc.get("source_id", [""])[0]
        if source_id not in models:
            models[source_id] = []
            
        url_array = doc.get("url", [])
        opendap_url = next((u.split('|')[0] for u in url_array if 'OPENDAP' in u), None)
        if opendap_url:
            models[source_id].append(opendap_url)
            
    for k, v in models.items():
        print(f"{k}: {len(v)} opendap links")
        for link in v[:2]:
            print(f"  {link}")

if __name__ == "__main__":
    find_cmip6_urls()
