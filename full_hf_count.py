import requests
import time
from datetime import date, timedelta
from concurrent.futures import ThreadPoolExecutor

def get_count(d):
    url = f"https://huggingface.co/api/daily_papers?date={d.isoformat()}"
    for _ in range(3):
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                return d, len(r.json())
            if r.status_code == 429:
                time.sleep(5)
                continue
            return d, 0
        except:
            time.sleep(1)
    return d, 0

start = date(2025, 1, 1)
end = date(2026, 2, 20)
days = []
curr = start
while curr <= end:
    days.append(curr)
    curr += timedelta(days=1)

print(f"Counting papers from {start} to {end}...")
results = {}
with ThreadPoolExecutor(max_workers=10) as executor:
    for d, count in executor.map(get_count, days):
        results[d] = count

total = sum(results.values())
month_counts = {}
for d, count in results.items():
    m = d.strftime("%Y-%m")
    month_counts[m] = month_counts.get(m, 0) + count

print("\n--- Monthly Breakdown ---")
for m in sorted(month_counts.keys()):
    print(f"{m}: {month_counts[m]} papers")

print(f"\nGRAND TOTAL: {total}")
