import requests
import re

url = 'http://orca.science.oregonstate.edu/data/1x2/monthly/vgpm.r2018.m.hdf/'
try:
    html = requests.get(url).text
    links = set(re.findall(r'href=[\'\"]?([^\'\" >]+)', html))
    print(list(links)[:10])
except Exception as e:
    print(e)
