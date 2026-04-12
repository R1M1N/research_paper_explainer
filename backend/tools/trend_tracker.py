import logging
import requests
from bs4 import BeautifulSoup
import time
import random
import json
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

HF_MODELS_URL = "https://huggingface.co/models"

class TrendTracker:
    def __init__(self, vault_root: Path, orgs_path: Path):
        self.vault_root = vault_root
        self.trends_dir = vault_root / "trends"
        self.trends_dir.mkdir(parents=True, exist_ok=True)
        self.registry_path = self.trends_dir / "master_registry.json"
        self.orgs_path = orgs_path
        self.fav_orgs = self._load_fav_orgs()
        self.registry = self._load_registry()
        
        # Hardware Config
        self.max_params = "32B"
        self.max_gguf_params = 40 # Numeric for comparison if possible, but HF uses strings
        
    def _load_fav_orgs(self) -> List[str]:
        if not self.orgs_path.exists():
            return []
        with open(self.orgs_path, 'r') as f:
            return [line.strip().replace("https://huggingface.co/", "") for line in f if line.strip()]

    def _load_registry(self) -> Dict[str, Any]:
        if self.registry_path.exists():
            try:
                with open(self.registry_path, 'r') as f:
                    return json.load(f)
            except:
                return {"seen_models": {}, "rejected_models": []}
        return {"seen_models": {}, "rejected_models": []}

    def _save_registry(self):
        with open(self.registry_path, 'w') as f:
            json.dump(self.registry, f, indent=2)

    def scrape_trending(self, pages: int = 10) -> List[Dict[str, Any]]:
        """Scrapes trending models with hardware filters."""
        discovered = []
        
        # Base URL with 32B filter
        base_url = f"{HF_MODELS_URL}?num_parameters=min:0,max:32B&sort=trending"
        
        for p in range(pages):
            url = f"{base_url}&p={p}"
            logger.info(f"🔍 Checking Trending Models Page {p+1}: {url}")
            
            try:
                resp = requests.get(url, timeout=20)
                resp.raise_for_status()
                soup = BeautifulSoup(resp.text, 'html.parser')
                
                # Based on audit: a.flex.items-center.justify-between.gap-4.p-2
                cards = soup.select('article a[href^="/"]')
                # Fallback if selectors changed
                if not cards:
                    cards = soup.find_all('article')
                
                for card in cards:
                    repo_id = self._extract_repo_id(card)
                    if not repo_id: continue
                    
                    if repo_id in self.registry["rejected_models"]:
                        continue
                        
                    # Basic metadata
                    metadata = self._extract_metadata(card)
                    
                    # Org Check
                    org = repo_id.split('/')[0] if '/' in repo_id else repo_id
                    is_fav = org in self.fav_orgs
                    
                    model_data = {
                        "repo_id": repo_id,
                        "is_fav_org": is_fav,
                        "url": f"https://huggingface.co/{repo_id}",
                        "metadata": metadata,
                        "discovered_at": time.strftime("%Y-%m-%d %H:%M:%S")
                    }
                    
                    # Logic Check: If GGUF is in name, we might allow more params (handled by HF filter mostly)
                    # but we can do a secondary check here if we scrape params specifically.
                    
                    discovered.append(model_data)
                    self.registry["seen_models"][repo_id] = model_data
                    
                time.sleep(random.uniform(1.0, 3.0)) # Polite scraping
                
            except Exception as e:
                logger.error(f"❌ Error scraping page {p}: {e}")
                break
                
        self._save_registry()
        return discovered

    def _extract_repo_id(self, card) -> Optional[str]:
        # Usually inside h4 or aria-label
        h4 = card.find('h4')
        if h4:
            return h4.get_text(strip=True)
        # Fallback to href
        href = card.get('href')
        if href and href.startswith('/'):
            return href[1:]
        return None

    def _extract_metadata(self, card) -> Dict[str, str]:
        # Look for likes/downloads
        meta = {}
        text = card.get_text(" ", strip=True)
        # Heuristic extraction
        if "•" in text:
            parts = [p.strip() for p in text.split("•")]
            for p in parts:
                if "Updated" in p:
                    meta["updated"] = p
                elif any(char.isdigit() for char in p):
                    if "k" in p or "M" in p or p.isdigit():
                        # Likely likes or downloads
                        if not meta.get("downloads"):
                            meta["downloads"] = p
                        else:
                            meta["likes"] = p
        return meta

if __name__ == "__main__":
    # Test run
    logging.basicConfig(level=logging.INFO)
    root = Path("/home/siya/Documents/native/linux/projects/research_paper_explainer/zenith_output")
    orgs = Path("/home/siya/Documents/native/linux/projects/research_paper_explainer/orgs.txt")
    tt = TrendTracker(root, orgs)
    trending = tt.scrape_trending(pages=2)
    print(f"Discovered {len(trending)} models.")
