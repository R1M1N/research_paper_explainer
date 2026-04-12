import requests
import os
import json
from datetime import date

def check_day(target_date):
    url = f"https://huggingface.co/api/daily_papers?date={target_date}"
    r = requests.get(url)
    api_ids = [p['paper']['id'] for p in r.json()]
    
    on_disk = []
    missing = []
    
    # Check if we have the file
    all_files = os.listdir("zenith_output/papers")
    for paper_id in api_ids:
        found = False
        for f in all_files:
            if paper_id in f:
                found = True
                break
        if found:
            on_disk.append(paper_id)
        else:
            missing.append(paper_id)
    
    print(f"--- {target_date} ---")
    print(f"Total in API: {len(api_ids)}")
    print(f"Already on disk: {len(on_disk)}")
    print(f"Missing: {len(missing)}")
    if missing:
        print(f"Missing IDs: {missing}")

for d in ["2026-02-18", "2026-02-19"]:
    check_day(d)
