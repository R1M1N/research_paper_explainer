#!/usr/bin/env python3
"""
ZenithOS - Hugging Face Harvester (The "Intelligence Cache")
=========================================================
Consolidated harvester that scrapes HF papers from 2025-01-01 
to Present. Extracts full abstracts and metadata directly from 
HF data-props for high-speed, accurate indexing.

Update: Implements "Stealth Patience" mode to bypass 429 errors.
"""

import os
import re
import json
import time
import random
import requests
import logging
import html
from datetime import datetime, date, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from bs4 import BeautifulSoup
from urllib.parse import urljoin

# Zenith Imports
try:
    from backend.tools.evidence_vault import EvidenceVault
    from backend.memory.vector_store import UnifiedVectorStore
    from backend.tools.adaptive_scraper import AdaptiveScraper, ScraperStrategy
    from zenith_cortex.knowledge_grid.paper_harvester.storage.citation_graph import CitationGraph
    from zenith_cortex.knowledge_grid.agentic_brain.core_types import ExecutionResult
except ImportError as e:
    EvidenceVault = None
    UnifiedVectorStore = None
    AdaptiveScraper = None
    CitationGraph = None
    ExecutionResult = None

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - 🏛️  HF-HARVESTER - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
HF_ROOT = "https://huggingface.co"
HARVEST_START_DATE = date(2025, 1, 1)

class HFHarvester:
    def __init__(self, vault: Optional[Any] = None, memory: Optional[Any] = None, graph: Optional[Any] = None):
        self._rotate_session()
        self.vault = vault or (EvidenceVault() if EvidenceVault else None)
        self.memory = memory or (UnifiedVectorStore() if UnifiedVectorStore else None)
        self.scraper = AdaptiveScraper() if AdaptiveScraper else None
        
        # Initialize Graph
        graph_path = Path("zenith_output/memory/citation_graph")
        if not graph:
            try:
                self.graph = CitationGraph(graph_path=graph_path)
            except Exception as e:
                logger.warning(f"⚠️ CitationGraph initialization failed: {e}")
                self.graph = None
        else:
            self.graph = graph
            
        self._processed_ids: Set[str] = set()
        self.failures: List[Dict[str, Any]] = []
        
    def _rotate_session(self):
        """Creates a fresh session with a random realistic User-Agent."""
        agents = [
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
            "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0"
        ]
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": random.choice(agents),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Upgrade-Insecure-Requests": "1"
        })

    def harvest_range(self, start_date: date = HARVEST_START_DATE, end_date: date = None) -> Dict[str, Any]:
        """Harvest daily papers from start_date to end_date with high-patience stealth."""
        if end_date is None:
            end_date = date.today()
            
        daily_urls = self._generate_daily_urls(start_date, end_date)
        
        results = {
            "papers": [],
            "summary": {
                "total_papers": 0,
                "days_processed": 0,
                "failures": 0,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat()
            },
            "failures": []
        }
        
        logger.info(f"🚀 Starting STEALTH Daily Harvest: {start_date} -> {end_date} ({len(daily_urls)} days)")
        
        for idx, url in enumerate(daily_urls):
            try:
                # 1. Harvest Strategy - Paced
                papers = self.extract_papers(url)
                if papers:
                    logger.info(f"🧠 Indexing {len(papers)} papers from {url}...")
                    results["papers"].extend(papers)
                    results["summary"]["total_papers"] += len(papers)
                    # Incremental Persistence
                    day_results = {"papers": papers}
                    self._persist_results(day_results)
                
                results["summary"]["days_processed"] += 1
                
                # 2. Stealth Delays
                # Standard delay between days
                base_sleep = random.uniform(4.0, 9.0)
                
                # Periodically take a longer break (every 5 requests)
                if (idx + 1) % 5 == 0:
                    base_sleep += random.uniform(30.0, 60.0)
                    logger.info(f"☕ Taking a 429-prevention break... (Processed {idx+1} days)")
                
                if idx < len(daily_urls) - 1:
                    time.sleep(base_sleep)

            except Exception as e:
                logger.error(f"❌ Unhandled error processing {url}: {e}")
                self.failures.append({"url": url, "reason": str(e), "type": "critical_error"})
            
        # 3. Batch Ingestion
        if results["papers"]:
            logger.info(f"🧠 Indexing {len(results['papers'])} papers to 3-Tier DBs...")
            self._persist_results(results)
            
        results["failures"] = self.failures
        results["summary"]["failures"] = len(self.failures)
        return results

    def _generate_daily_urls(self, start: date, end: date) -> List[str]:
        urls = []
        curr = start
        while curr <= end:
            url = f"{HF_ROOT}/papers?date={curr.isoformat()}"
            urls.append(url)
            curr += timedelta(days=1)
        return urls

    def _get_with_retry(self, url: str, max_retries: int = 4) -> Optional[str]:
        """GET request with progressive standoff and Browser Fallback."""
        retries = 0
        wait_times = [10, 60, 300, 600]
        
        while retries < max_retries:
            try:
                resp = self.session.get(url, timeout=30)
                
                if resp.status_code == 429:
                    # If blocked, try Browser Fallback once
                    if self.scraper and retries == 1:
                        logger.warning(f"🕵️  Requests blocked (429). Deploying Stealth Browser for {url}...")
                        try:
                            import asyncio
                            scraped = asyncio.run(self.scraper.scrape(url, strategy=ScraperStrategy.SCRAPLING))
                            if scraped.raw_html:
                                logger.info(f"✅ Browser successfully bypassed 429 for {url}")
                                return scraped.raw_html
                        except Exception as se:
                            logger.error(f"❌ Browser bypass failed: {se}")

                    wait_sec = wait_times[retries]
                    logger.warning(f"⚠️  Rate Limited. Standoff: {wait_sec}s...")
                    time.sleep(wait_sec + random.uniform(2.0, 10.0))
                    self._rotate_session()
                    retries += 1
                    continue
                
                resp.raise_for_status()
                return resp.text
                
            except Exception as e:
                logger.error(f"❌ Connection error for {url}: {e}")
                time.sleep(5)
                retries += 1
                
        if self.scraper:
            try:
                import asyncio
                logger.info(f"🎭 Final Attempt: Headless Browser for {url}")
                scraped = asyncio.run(self.scraper.scrape(url, strategy=ScraperStrategy.SCRAPLING))
                return scraped.raw_html
            except Exception as e:
                logger.error(f"❌ Ultimate failure: {e}")
                return None
        return None

    def extract_papers(self, url: str) -> List[Dict[str, Any]]:
        """Scrapes HF Daily feed with existence checks and data-props parsing."""
        logger.info(f"📄 Scraping: {url}")
        papers_found = []
        
        html_content = self._get_with_retry(url)
        if not html_content:
            return []
            
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            target = None
            all_props = soup.find_all(attrs={'data-props': True})
            for p in all_props:
                try:
                    props_str = html.unescape(p['data-props'])
                    if '"dailyPapers":' in props_str:
                        target = p
                        break
                except:
                    continue
            
            if not target:
                return []
            
            data = json.loads(html.unescape(target['data-props']))
            daily_entries = data.get('dailyPapers', [])
            
            for entry in daily_entries:
                p = entry.get('paper')
                if not p: continue
                
                paper_id = p.get('id')
                if not paper_id or paper_id in self._processed_ids:
                    continue
                
                # IDEMPOTENCY CHECK: Skip if already in database (unless re-harvesting)
                if self.vault and self.vault.is_stored(paper_id, search_type="paper_id"):
                    logger.debug(f"⏭️  Already indexed: {paper_id}")
                    continue

                title = p.get('title')
                if not title or title == "Unknown Title":
                    continue

                paper_data = {
                    "id": paper_id,
                    "title": title,
                    "abstract": p.get('summary') or p.get('abstract') or 'No abstract available.',
                    "hf_url": f"{HF_ROOT}/papers/{paper_id}",
                    "arxiv_url": f"https://arxiv.org/abs/{paper_id}",
                    "published_at": p.get('publishedAt'),
                    "upvotes": p.get('upvotes', 0),
                    "github_url": p.get('githubRepo'),
                    "org": (p.get('organization') or {}).get('name') if isinstance(p.get('organization'), dict) else str(p.get('organization')) if p.get('organization') else None,
                    "tags": p.get('ai_keywords', []),
                    "authors": [a.get('name') for a in p.get('authors', []) if isinstance(a, dict) and a.get('name')]
                }
                
                papers_found.append(paper_data)
                self._processed_ids.add(paper_id)
                
            if papers_found:
                logger.info(f"✅ Found {len(papers_found)} papers.")
            
        except Exception as e:
            logger.error(f"❌ Parse error for {url}: {e}")
            
        return papers_found

    def _persist_results(self, results: Dict[str, Any]):
        """Syncs findings to Document, Vector, and Graph layers."""
        if not self.vault:
            logger.warning("No Evidence Vault available. Local skip.")
            return

        for paper in results["papers"]:
            try:
                # 1. Evidence Vault
                safe_title = re.sub(r'[^\w\-]', '_', paper['title'][:30])
                filename = f"hf_{paper['id']}_{safe_title}.json"
                
                record = self.vault.store(
                    category="papers",
                    content=paper,
                    filename=filename,
                    metadata={
                        "source": "huggingface_harvester_stealth",
                        "arxiv_id": paper["id"],
                        "org": paper["org"],
                        "is_sota_candidate": paper["upvotes"] > 100
                    },
                    tags=paper["tags"] + [paper["org"]] if paper["org"] else paper["tags"]
                )

                # 2. Unified Vector Store (Qwen3)
                if self.memory:
                    try:
                        self.memory.add(
                            content=f"Title: {paper['title']}\nAbstract: {paper['abstract']}",
                            metadata=[{
                                "evidence_id": record.evidence_id,
                                "arxiv_id": paper["id"],
                                "type": "paper_abstract",
                                "tags": paper["tags"]
                            }],
                            layer="cold"
                        )
                    except Exception as ve:
                        logger.error(f"Vector Error {paper['id']}: {ve}")

                # 3. Citation Graph (Relational)
                if self.graph:
                    try:
                        self.graph.add_paper(
                            paper_id=paper["id"],
                            title=paper["title"],
                            year=int(paper["published_at"][:4]) if paper["published_at"] else 2025,
                            citation_count=paper["upvotes"],
                            categories=paper["tags"]
                        )
                    except Exception as ge:
                        logger.error(f"Graph Error {paper['id']}: {ge}")

            except Exception as e:
                logger.error(f"Critical Persistence Error {paper['id']}: {e}")

        # Final Snapshots
        if self.graph:
            self.graph.save()
            
        report_filename = f"hf_stealth_harvest_{date.today().isoformat()}.json"
        self.vault.store(
            category="reports",
            content=results,
            filename=report_filename,
            metadata={"type": "stealth_harvest_summary", "count": results["summary"]["total_papers"]}
        )
        
        logger.info(f"🏛️  Database Sync Complete. {results['summary']['total_papers']} papers integrated.")

def register_hf_harvester_actions(bridge: Any, controller: Any):
    """Register harvest_huggingface to the mission controller."""
    
    def run_hf_harvest(action_input: Dict[str, Any]) -> ExecutionResult:
        """Action: Perform a stealthy daily HF paper harvest."""
        start_date_str = action_input.get("start_date", "2025-01-01")
        try:
            start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        except:
            start_date = HARVEST_START_DATE
            
        harvester = HFHarvester(
            vault=getattr(bridge, 'vault', None),
            memory=getattr(bridge, 'memory', None),
            graph=getattr(bridge, 'graph', None)
        )
        results = harvester.harvest_range(start_date=start_date)
        
        return ExecutionResult(
            success=True,
            output=f"Harvest complete. Collected {results['summary']['total_papers']} papers.",
            data={"count": results['summary']['total_papers']}
        )

    controller.register_action(
        "harvest_huggingface",
        run_hf_harvest,
        description="Scrapes HF Daily feed using Stealth Patience mode to avoid 429s."
    )

if __name__ == "__main__":
    # verification
    harvester = HFHarvester()
    harvester.harvest_range(start_date=date(2026, 2, 10), end_date=date(2026, 2, 18))
