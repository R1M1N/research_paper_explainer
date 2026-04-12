"""
Zenith OS — Fara-7B Discovery Test
===================================
Testing Fara-7B on a real-world discovery task:
'find any new image-to-3d models released in this month by famous organizations'
"""

import asyncio
import os
import sys

# Ensure project root is in path
sys.path.append(os.getcwd())

from zenith_browser.orchestrator import ZenithOrchestrator
from zenith_browser.config import get_default_config, MODELS
from zenith_browser.models.fara import FaraAdapter

async def test_fara_discovery():
    print("🚀 Starting Fara-7B Discovery Test...")
    
    # Setup custom config to use Fara ONLY
    config = get_default_config()
    config.navigator_model = "zenith-fara"
    config.agent.use_planner = False      # SKIP PLANNING
    config.agent.use_scout = False        # SKIP SCOUT (API Research)
    config.agent.scout_first = False
    config.safety.max_steps = 15
    
    # Initialize Orchestrator
    orchestrator = ZenithOrchestrator(config)
    
    # Ensure Fara is the navigator and is loaded
    fara_adapter = FaraAdapter()
    print(f"🛠️ Forcing Navigator Model: {fara_adapter.model_id}")
    orchestrator._navigator_model = fara_adapter
    
    # ORIGINAL TASK RESTORED
    task = "Find any new image-to-3d models released in this month (February 2026) by famous organizations like Meta (Facebook), NVIDIA, or Google. Search on their blogs or GitHub."

    print(f"🎯 Search Task: {task}")
    print("🛠️ Configuration: Minimal (Navigator Only)")
    
    # Run the discovery
    result = await orchestrator.run(task)
    
    print("\n--- TEST RESULTS ---")
    if result.get("success"):
        print("✅ Success!")
        print(f"Findings: {result.get('findings', [])}")
    else:
        print("❌ Failed or Max Steps Reached.")
        print(f"Summary: {result.get('session_summary', 'No summary available.')}")

if __name__ == "__main__":
    asyncio.run(test_fara_discovery())
