"""
Integration test for SearchAggregator and API Keys.
This script checks which search engines are available (keys loaded)
and attempts a real search with each to verify the key works.
"""

import os
import sys
import logging
from dotenv import load_dotenv

# Ensure backend modules are found
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.tools.search_aggregator import SearchAggregator

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def test_search_integration():
    print("--- Loading Environment ---")
    load_dotenv()
    
    print("\n--- Initializing Aggregator ---")
    agg = SearchAggregator()
    
    engines = agg.get_available_engines()
    print(f"Available Engines (keys found/service checks): {engines}")
    
    if not engines:
        print("CRITICAL: No search engines are available! Check .env.keys")
        return

    query = "latest advances in semiconductor manufacturing 2024"
    print(f"\n--- Testing Search Engines with query: '{query}' ---")
    
    results_summary = {}
    
    # Test each engine explicitly to verify its key
    engine_list = [
        "searxng", "tavily", "serper", "google_cse", 
        "linkup", "exa", "jina", "duckduckgo"
    ]
    
    for engine_name in engine_list:
        print(f"\nTesting {engine_name}...")
        
        # Manually instantiate to force check availability even if not in aggregator's 'available' list yet
        tool = agg._get_engine(engine_name)
        
        if not tool:
            print(f"  -> Could not load tool module for {engine_name}")
            results_summary[engine_name] = "Load Failed"
            continue
            
        if hasattr(tool, 'is_available') and not tool.is_available():
            print(f"  -> Not available (Missing Key/Service down)")
            results_summary[engine_name] = "Skipped (No Key)"
            continue
            
        try:
            # Run actual search (limit 1 to save credits)
            results = tool.search(query, max_results=1)
            if results:
                print(f"  -> SUCCESS: Found {len(results)} results")
                print(f"     Title: {results[0].title}")
                print(f"     Link: {results[0].link}")
                results_summary[engine_name] = "SUCCESS"
            else:
                print(f"  -> FAILURE: Returned 0 results (Key might be invalid or quota exceeded)")
                results_summary[engine_name] = "Failed (0 results)"
        except Exception as e:
            print(f"  -> ERROR: {e}")
            results_summary[engine_name] = f"Error: {str(e)}"

    print("\n--- Summary ---")
    for eng, status in results_summary.items():
        print(f"{eng.ljust(15)}: {status}")

if __name__ == "__main__":
    test_search_integration()
