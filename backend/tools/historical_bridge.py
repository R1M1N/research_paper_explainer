import os
import json
import logging
from pathlib import Path
from datetime import datetime
from collections import defaultdict
from typing import List, Dict, Any

# Zenith Imports
from backend.model_manager import get_model_manager, TaskType

logger = logging.getLogger(__name__)

class HistoricalBridge:
    def __init__(self, vault_root: Path):
        self.root = vault_root
        self.papers_dir = vault_root / "papers"
        self.bridge_dir = vault_root / "reports" / "bridge"
        self.bridge_dir.mkdir(parents=True, exist_ok=True)
        self.model_manager = get_model_manager()
        
    def build_timeline(self):
        """Processes all harvested papers to create an evolutionary timeline."""
        logger.info("🌉 Building the Historical Knowledge Bridge (Oct 2024 -> Present)...")
        
        # 1. Collect and filter papers
        all_papers = self._load_all_papers()
        logger.info(f"📚 Loaded {len(all_papers)} papers. Filtering for pivotal updates...")
        
        # Priority: Oct 2024 (Essential) + 2025 -> Present
        filtered = [
            p for p in all_papers 
            if self._is_pivotal(p)
        ]
        logger.info(f"💎 Found {len(filtered)} pivotal papers for analysis.")
        
        # 2. Group by Quarter/Month
        timeline = defaultdict(list)
        for p in filtered:
            dt = datetime.fromisoformat(p['published_at'].replace('Z', '+00:00'))
            key = f"{dt.year}-Q{(dt.month-1)//3 + 1}"
            timeline[key].append(p)
            
        # 3. Process each period with Local LLM
        evolution_report = "# 🌉 Evolution of AI: The Knowledge Bridge (2025-Now)\n\n"
        
        for period in sorted(timeline.keys()):
            logger.info(f"⏳ Analyzing period: {period}...")
            period_data = timeline[period]
            # Prioritize by upvotes
            top_papers = sorted(period_data, key=lambda x: x.get('upvotes', 0), reverse=True)[:15]
            
            summary = self._synthesize_period(period, top_papers)
            evolution_report += f"## {period}\n{summary}\n\n---\n"
            
        # 4. Save Final Report
        report_path = self.bridge_dir / "evolution_timeline.md"
        with open(report_path, 'w') as f:
            f.write(evolution_report)
            
        logger.info(f"✅ Historical Bridge complete: {report_path}")
        return report_path

    def _load_all_papers(self) -> List[Dict[str, Any]]:
        papers = []
        for file in self.papers_dir.glob("*.json"):
            try:
                with open(file, 'r') as f:
                    papers.append(json.load(f))
            except:
                continue
        return papers

    def _is_pivotal(self, paper: Dict[str, Any]) -> bool:
        """Heuristic to find 'Essential' papers."""
        dt_str = paper.get('published_at', '')
        if not dt_str: return False
        
        dt = datetime.fromisoformat(dt_str.replace('Z', '+00:00'))
        
        # User explicitly mentioned Oct 2024 as max back date
        oct_2024 = datetime(2024, 10, 1, tzinfo=dt.tzinfo)
        if dt < oct_2024: return False
        
        # Heuristics: high upvotes, or official org, or has github
        if paper.get('upvotes', 0) > 20: return True
        if paper.get('org'): return True
        if paper.get('github_url'): return True
        
        return False

    def _synthesize_period(self, period: str, papers: List[Dict[str, Any]]) -> str:
        brain_id = "huihui_ai/mirothinker1-abliterated:30b"
        
        # Prepare context
        context = []
        for p in papers:
            context.append(f"TITLE: {p['title']}\nMETRICS: Upvotes {p.get('upvotes', 0)}\nABSTRACT: {p['abstract'][:300]}...")

        prompt = f"""
You are the Zenith Historical Analyst. Summarize the technical evolution for {period}.

DATA:
{chr(10).join(context[:10])}

TASK:
1. What was the "Vibe" of this period? (e.g., "The rise of 4B models replacing 14B ones").
2. Key Breakthrough Techniques: [Explain in simple terms].
3. Model Replacement Alerts: [Which old models became obsolete in this period?]
4. Architectural Impact: [How does this change ZenithOS organs?]
"""
        try:
            summary = self.model_manager.call_ollama(
                model_id=brain_id,
                prompt=prompt,
                system_prompt="Be concise and focus on model efficiency and architectural shifts."
            )
            return summary
        except Exception as e:
            return f"Analysis failed: {e}"

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    root = Path("/home/siya/Documents/native/linux/projects/research_paper_explainer/zenith_output")
    bridge = HistoricalBridge(root)
    bridge.build_timeline()
