import logging
import json
import time
from datetime import date, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional

# Zenith Imports
from backend.tools.hf_harvester import HFHarvester
from backend.tools.trend_tracker import TrendTracker
from backend.model_manager import get_model_manager, TaskType

logger = logging.getLogger(__name__)

class MorningIntelligence:
    def __init__(self, vault_root: Optional[Path] = None):
        self.root = vault_root or Path("/home/siya/Documents/native/linux/projects/research_paper_explainer/zenith_output")
        self.orgs_path = Path("/home/siya/Documents/native/linux/projects/research_paper_explainer/orgs.txt")
        self.reports_dir = self.root / "reports" / "digests"
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        self.harvester = HFHarvester()
        self.tracker = TrendTracker(self.root, self.orgs_path)
        self.model_manager = get_model_manager()
        
    def run_daily_loop(self):
        """Runs the complete morning intelligence workflow."""
        logger.info("🌅 Starting Zenith Morning Intelligence Loop...")
        
        # 1. Scrape Trending Models (Pages 1-10)
        trending = self.tracker.scrape_trending(pages=10)
        logger.info(f"📈 Analyzed 10 pages of trending models. Discovered {len(trending)} candidates.")
        
        # 2. Scrape Yesterday's and Today's Papers
        combined_papers = []
        for offset in [1, 0]:  # 1 day ago (yesterday), then 0 days ago (today)
            target_date = date.today() - timedelta(days=offset)
            url = f"https://huggingface.co/papers?date={target_date.isoformat()}"
            logger.info(f"📄 Fetching papers for {target_date}...")
            papers = self.harvester.extract_papers(url)
            if papers:
                logger.info(f"✅ Found {len(papers)} papers for {target_date}.")
                combined_papers.extend(papers)
        
        logger.info(f"📚 Total papers collected for analysis: {len(combined_papers)}")
        
        # 3. Filter and Categorize
        fav_papers = [p for p in combined_papers if p.get('org') in self.tracker.fav_orgs]
        # Remove duplicates if any (papers appearing on both days)
        seen_ids = set()
        unique_combined = []
        for p in combined_papers:
            pid = p.get('id')
            if pid not in seen_ids:
                unique_combined.append(p)
                seen_ids.add(pid)
        
        other_papers = [p for p in unique_combined if p not in fav_papers]
        
        # 3.5 Persist results to Vault/Memory
        logger.info(f"💾 Persisting {len(unique_combined)} unique papers to Zenith Vault...")
        results = {
            "papers": unique_combined,
            "summary": {
                "total_papers": len(unique_combined),
                "days_processed": 2
            }
        }
        self.harvester._persist_results(results)
        
        # 4. Generate Architect's Digest using Local LLM
        digest_md = self._generate_digest(trending, fav_papers, other_papers, date.today())
        
        # 5. Save Report
        report_path = self.reports_dir / f"digest_{date.today().isoformat()}.md"
        with open(report_path, 'w') as f:
            f.write(digest_md)
            
        logger.info(f"🏁 Morning Intelligence Digest complete: {report_path}")
        return report_path

    def _generate_digest(self, models, fav_papers, others, report_date) -> str:
        """Synthesizes the final MD report using a local reasoning model."""
        
        # Select the 'Brain' (User preferred 8B for stability/speed in daily tasks)
        brain_id_ollama = "huihui_ai/deepseek-r1-abliterated:8b-0528-qwen3" 
        
        prompt = f"""
You are the Zenith Intelligence Officer. Your goal is to provide a "Decision Support Feed" for the Architect.
Focus on: AI Architecture, Agentic Workflows, and Model Swaps.

DATA FOR {report_date}:
- TRENDING MODELS (Top filtered): {json.dumps(models[:15], indent=2)}
- PRIORITY PAPERS (Fav Orgs): {json.dumps(fav_papers, indent=2)}
- OTHER TRENDING PAPERS: {json.dumps(others[:10], indent=2)}

FORMAT:
# 🏛️ Architect's Daily Digest: {report_date}

## ⚡ The Headliners (High Impact)
[Summarize the most important discovery of the day. Use ELI5 for complex terms.]

## 🧠 Zenith Organ Mapping
- **Brain**: [Which paper/model improves reasoning?]
- **Knowledge Grid**: [Which discovery improves browsing/scraping?]
- **Context Fabric**: [Which discovery improves memory/RAG?]

## 🔄 Model Swap Advice
[Look at the trending models. Compare them to existing standards. Recommend if the Architect should 'Pull' or 'Ignore'.]

## 📜 Daily Intelligence Recap
[List the papers with a brief "Why this matters" for each.]

## ❓ Q&A Starters
1. ...
2. ...
3. ...
"""
        
        logger.info(f"🧠 Synthesizing digest using {brain_id_ollama}...")
        
        for attempt in range(3):
            try:
                digest = self.model_manager.call_ollama(
                    model_id=brain_id_ollama,
                    prompt=prompt,
                    system_prompt="You are a senior AI architect and intelligence officer. Be precise, opinionated, and visionary."
                )
                if digest and "Error" not in digest:
                    return digest
                logger.warning(f"⚠️ Synthesis attempt {attempt + 1} produced error/empty result. Retrying...")
            except Exception as e:
                logger.error(f"❌ Synthesis attempt {attempt + 1} failed: {e}")
                time.sleep(5)
                
        return f"# Digest for {report_date} (Synthesis Failed after 3 attempts)\n\nData was collected but local LLM ({brain_id_ollama}) timed out or failed."

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    mi = MorningIntelligence()
    mi.run_daily_loop()
