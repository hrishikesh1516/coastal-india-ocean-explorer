import requests
import re

url = 'http://sites.science.oregonstate.edu/ocean.productivity/standard.product.php'
try:
    html = requests.get(url).text
    links = re.findall(r'href=[\'\"]?([^\'\" >]+)', html)
    tar_links = [l for l in links if '.tar' in l]
    print(tar_links[:10])
except Exception as e:
    print(e)
