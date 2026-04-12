import requests
import json
from bs4 import BeautifulSoup
import html

url = "https://huggingface.co/papers/month/2025-01"
resp = requests.get(url)
soup = BeautifulSoup(resp.text, 'html.parser')

# Find the div with the specific data-props
target = soup.find('div', attrs={'data-props': True, 'class': lambda c: c and 'flex flex-col' in c})
if not target:
    # Fallback to searching all data-props
    all_props = soup.find_all(attrs={'data-props': True})
    for p in all_props:
        props_str = html.unescape(p['data-props'])
        if "dailyPapers" in props_str:
            target = p
            break

if target:
    data = json.loads(html.unescape(target['data-props']))
    if 'dailyPapers' in data:
        sample = data['dailyPapers'][0]
        print(json.dumps(sample, indent=2))
    else:
        print("dailyPapers not found in data-props")
else:
    print("Component with dailyPapers not found")
