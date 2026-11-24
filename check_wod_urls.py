import urllib.request
from bs4 import BeautifulSoup

def list_url(url):
    try:
        html = urllib.request.urlopen(url).read()
        soup = BeautifulSoup(html, 'html.parser')
        links = [a.get('href') for a in soup.find_all('a')]
        print(f"Contents of {url}:")
        for link in links[:20]:
            print(link)
    except Exception as e:
        print(f"Failed to read {url}: {e}")

list_url("https://www.ncei.noaa.gov/data/oceans/wod/")
list_url("https://www.ncei.noaa.gov/pub/data/wod/")
