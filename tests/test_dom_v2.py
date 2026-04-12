"""
Test Script: Verify DOM Extraction V2
=======================================
Navigate to ArXiv, extract DOM elements, and print them.
Verifies: Playwright + JS Injection + Element Indexing
"""

import asyncio
import os
import sys

# Add project root to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from zenith_browser.browser import BrowserController
from zenith_browser.config import BrowserConfig

async def test_dom_extraction():
    print("🌐 Starting Browser...")
    config = BrowserConfig(headless=True) # Run headless for speed
    browser = BrowserController(config)
    
    try:
        await browser.start()
        
        url = "https://arxiv.org/abs/1706.03762" # Attention Is All You Need
        print(f"🚀 Navigating to: {url}")
        await browser.goto(url)
        
        print("🔍 Extracting DOM Elements...")
        dom_text = await browser.dom_capture()
        
        print("\n--- EXTRACTED DOM (First 20 Elements) ---")
        lines = dom_text.split("\n")
        for line in lines[:25]:
            print(line)
        
        print("\n--- END OF SAMPLE ---")
        
        count = len(browser._dom_elements)
        print(f"✅ Found {count} interactive elements.")
        
        if count > 0:
            # Test finding element by index
            el = browser._dom_elements[0]
            print(f"🧪 Test Find Index [0]: {el.text} at ({el.center_x}, {el.center_y})")
            print("✅ TEST SUCCESSFUL")
        else:
            print("❌ NO ELEMENTS FOUND")
            
    except Exception as e:
        print(f"❌ ERROR: {e}")
    finally:
        await browser.stop()

if __name__ == "__main__":
    asyncio.run(test_dom_extraction())
