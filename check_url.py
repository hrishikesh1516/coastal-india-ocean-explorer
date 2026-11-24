import requests

url = 'https://hadleyserver.metoffice.gov.uk/hadobs/en4/data/en4-2-2/EN.4.2.2.f.analyses.g10.2003.zip'
r = requests.head(url)
print(url, r.status_code)

url2 = 'https://www.metoffice.gov.uk/hadobs/en4/data/en4-2-2/EN.4.2.2.f.analyses.g10.2003.zip'
r2 = requests.head(url2)
print(url2, r2.status_code)

url3 = 'https://hadleyserver.metoffice.gov.uk/hadobs/en4/data/en4-2-2/EN.4.2.2.analyses.g10.2003.zip'
r3 = requests.head(url3)
print(url3, r3.status_code)
