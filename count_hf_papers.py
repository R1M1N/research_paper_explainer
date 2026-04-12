import requests
from datetime import date, timedelta
import time
import sys

def get_total_count(start_date, end_date):
    current = start_date
    total = 0
    print(f"📅 Checking range: {start_date} to {end_date}")
    print("-" * 40)
    
    while current <= end_date:
        url = f"https://huggingface.co/api/daily_papers?date={current.isoformat()}"
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                count = len(response.json())
                total += count
                print(f"✅ {current.isoformat()}: {count} papers")
            elif response.status_code == 429:
                print(f"⚠️ Rate limited! Sleeping for 30s...")
                time.sleep(30)
                continue
            else:
                print(f"❌ {current.isoformat()}: Error {response.status_code}")
        except Exception as e:
            print(f"❌ {current.isoformat()}: {str(e)}")
        
        current += timedelta(days=1)
        time.sleep(0.5) # Gentle pacing
    
    print("-" * 40)
    print(f"📊 TOTAL PAPERS ON HF: {total}")

if __name__ == "__main__":
    start = date(2025, 1, 1)
    end = date(2026, 2, 20)
    get_total_count(start, end)
