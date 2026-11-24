import requests
from bs4 import BeautifulSoup

url = "https://www.ncei.noaa.gov/data/oceans/ncei/wod/1950/"
resp = requests.get(url)
soup = BeautifulSoup(resp.content, "html.parser")
for link in soup.find_all('a'):
    href = link.get('href')
    if href and href.endswith('.nc'):
        print(href)
