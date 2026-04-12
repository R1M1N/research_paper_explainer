import asyncio
import logging
import re
import time
import random
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import aiohttp

logger = logging.getLogger(__name__)

class RateLimiter:
    def __init__(self, min_delay: float = 1.0, max_concurrent: int = 3):
        self.min_delay = min_delay
        self.max_concurrent = max_concurrent
        self._last_request: Dict[str, float] = {}
        self._semaphores: Dict[str, asyncio.Semaphore] = {}
        self._lock = asyncio.Lock()

    def _get_semaphore(self, source: str) -> asyncio.Semaphore:
        if source not in self._semaphores:
            self._semaphores[source] = asyncio.Semaphore(self.max_concurrent)
        return self._semaphores[source]

    async def acquire(self, source: str) -> None:
        semaphore = self._get_semaphore(source)
        await semaphore.acquire()
        try:
            delay = self.min_delay + (self.min_delay * 0.3 * random.random())
            last_request = self._last_request.get(source, 0)
            elapsed = time.time() - last_request
            if elapsed < delay:
                await asyncio.sleep(delay - elapsed)
            self._last_request[source] = time.time()
        finally:
            semaphore.release()

    def record_success(self, source: str): pass
    def record_failure(self, source: str): pass

class SimpleCache:
    def __init__(self, ttl_seconds: int = 3600):
        self.ttl = ttl_seconds
        self._cache = {}
    async def get(self, key): return self._cache.get(key)
    async def set(self, key, val): self._cache[key] = val

def parse_date(date_str: str) -> Optional[datetime]:
    formats = ["%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %Z"]
    for fmt in formats:
        try: return datetime.strptime(date_str, fmt)
        except: continue
    return None

def extract_arxiv_id(text: str) -> Optional[str]:
    match = re.search(r"(\d{4}\.\d{4,5})", text)
    return match.group(1) if match else None

def get_pdf_url_from_arxiv(arxiv_id: str) -> str:
    return f"https://arxiv.org/pdf/{arxiv_id}.pdf"

def generate_paper_id(title: str, authors: List[str]) -> str:
    content = f"{title.lower()}::{'|'.join(authors).lower()}"
    import hashlib
    return hashlib.sha256(content.encode()).hexdigest()[:16]
