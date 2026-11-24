import urllib.request
import re

try:
    with urllib.request.urlopen('https://www.metoffice.gov.uk/hadobs/en4/download-en4-2-2.html') as response:
        html = response.read().decode('utf-8')
    links = set(re.findall(r'href=[\'\"]?([^\'\" >]+)', html))
    zip_links = [l for l in links if '.zip' in l and 'analyses' in l]
    for z in list(zip_links)[:5]:
        print(z)
except Exception as e:
    print(e)
