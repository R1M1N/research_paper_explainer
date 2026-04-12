"""
🔧 Paper Harvester Utilities
============================

Utility functions for retry logic, rate limiting, async helpers,
and common operations used throughout the Paper Harvester.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import random
import re
import time
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, TypeVar, Union
from urllib.parse import urlparse, urljoin

import aiohttp
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    before_sleep_log,
)

from .types import (
    SourceType,
    RateLimitError,
    DownloadError,
    SourceUnavailableError,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


# =============================================================================
# Rate Limiting
# =============================================================================

class RateLimiter:
    """
    Async rate limiter with per-source tracking and exponential backoff.
    
    Features:
    - Per-source rate limiting
    - Jitter to prevent thundering herd
    - Daily budget tracking
    - Exponential backoff on failures
    """
    
    def __init__(
        self,
        min_delay: float = 1.0,
        max_concurrent: int = 3,
        backoff_base: float = 2.0,
        backoff_max: float = 120.0,
        jitter: float = 0.3,
        daily_budget: int = 0,
    ):
        self.min_delay = min_delay
        self.max_concurrent = max_concurrent
        self.backoff_base = backoff_base
        self.backoff_max = backoff_max
        self.jitter = jitter
        self.daily_budget = daily_budget
        
        # Tracking state
        self._last_request: Dict[str, float] = {}
        self._request_counts: Dict[str, int] = {}
        self._day_start: datetime = datetime.utcnow().replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        self._semaphores: Dict[str, asyncio.Semaphore] = {}
        self._failure_counts: Dict[str, int] = {}
        self._lock = asyncio.Lock()
        
    def _get_semaphore(self, source: str) -> asyncio.Semaphore:
        """Get or create semaphore for a source."""
        if source not in self._semaphores:
            self._semaphores[source] = asyncio.Semaphore(self.max_concurrent)
        return self._semaphores[source]
    
    def _reset_daily_counts_if_needed(self):
        """Reset daily counts at midnight."""
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if today_start > self._day_start:
            self._day_start = today_start
            self._request_counts.clear()
            logger.info("Daily request counts reset")
    
    def _calculate_delay(self, source: str) -> float:
        """Calculate delay with jitter and backoff."""
        base_delay = self.min_delay
        
        # Add exponential backoff for failures
        failures = self._failure_counts.get(source, 0)
        if failures > 0:
            backoff = min(
                self.backoff_max,
                self.backoff_base ** failures
            )
            base_delay = max(base_delay, backoff)
        
        # Add jitter
        jitter_amount = base_delay * self.jitter * random.random()
        return base_delay + jitter_amount
    
    async def acquire(self, source: str) -> None:
        """
        Acquire rate limit permit for a source.
        
        This will:
        1. Check daily budget
        2. Wait for semaphore (concurrency limit)
        3. Wait for minimum delay since last request
        4. Apply jitter and backoff
        """
        async with self._lock:
            self._reset_daily_counts_if_needed()
            
            # Check daily budget
            if self.daily_budget > 0:
                count = self._request_counts.get(source, 0)
                if count >= self.daily_budget:
                    raise RateLimitError(
                        SourceType(source) if source in SourceType.__members__.values() else SourceType.ARXIV,
                        retry_after=int((self._day_start + timedelta(days=1) - datetime.utcnow()).total_seconds())
                    )
        
        # Wait for semaphore
        semaphore = self._get_semaphore(source)
        await semaphore.acquire()
        
        try:
            # Calculate and apply delay
            delay = self._calculate_delay(source)
            last_request = self._last_request.get(source, 0)
            elapsed = time.time() - last_request
            
            if elapsed < delay:
                wait_time = delay - elapsed
                logger.debug(f"Rate limiting {source}: waiting {wait_time:.2f}s")
                await asyncio.sleep(wait_time)
            
            # Update tracking
            self._last_request[source] = time.time()
            async with self._lock:
                self._request_counts[source] = self._request_counts.get(source, 0) + 1
                
        finally:
            semaphore.release()
    
    def record_success(self, source: str) -> None:
        """Record a successful request, reducing backoff."""
        if source in self._failure_counts:
            self._failure_counts[source] = max(0, self._failure_counts[source] - 1)
    
    def record_failure(self, source: str) -> None:
        """Record a failed request, increasing backoff."""
        self._failure_counts[source] = self._failure_counts.get(source, 0) + 1
        logger.warning(f"Recorded failure for {source}, backoff now {self._failure_counts[source]}")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get rate limiter statistics."""
        return {
            "request_counts": dict(self._request_counts),
            "failure_counts": dict(self._failure_counts),
            "day_start": self._day_start.isoformat(),
        }


# =============================================================================
# Retry Decorators
# =============================================================================

def with_retry(
    max_attempts: int = 3,
    min_sleep: float = 1.0,
    max_sleep: float = 60.0,
    exceptions: tuple = (aiohttp.ClientError, asyncio.TimeoutError),
):
    """
    Decorator for retrying async functions with exponential backoff.
    
    Usage:
        @with_retry(max_attempts=5)
        async def fetch_paper(url):
            ...
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(max_attempts):
                try:
                    return await func(*args, **kwargs)
                except exceptions as e:
                    last_exception = e
                    if attempt < max_attempts - 1:
                        sleep_time = min(
                            max_sleep,
                            min_sleep * (2 ** attempt) + random.random()
                        )
                        logger.warning(
                            f"Attempt {attempt + 1}/{max_attempts} failed: {e}. "
                            f"Retrying in {sleep_time:.1f}s..."
                        )
                        await asyncio.sleep(sleep_time)
                    else:
                        logger.error(f"All {max_attempts} attempts failed: {e}")
                        
            raise last_exception
        
        return wrapper
    return decorator


def tenacity_retry_config(source: SourceType):
    """
    Get tenacity retry configuration for a source.
    
    Usage:
        @retry(**tenacity_retry_config(SourceType.ARXIV))
        async def fetch_from_arxiv():
            ...
    """
    return {
        "stop": stop_after_attempt(5),
        "wait": wait_exponential(multiplier=1, min=2, max=60),
        "retry": retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
        "before_sleep": before_sleep_log(logger, logging.WARNING),
        "reraise": True,
    }


# =============================================================================
# Async HTTP Helpers
# =============================================================================

async def fetch_with_timeout(
    session: aiohttp.ClientSession,
    url: str,
    timeout: int = 30,
    headers: Optional[Dict[str, str]] = None,
    method: str = "GET",
    **kwargs,
) -> aiohttp.ClientResponse:
    """
    Fetch URL with timeout and proper error handling.
    
    Args:
        session: aiohttp session
        url: URL to fetch
        timeout: Request timeout in seconds
        headers: Additional headers
        method: HTTP method
        **kwargs: Additional arguments for request
        
    Returns:
        aiohttp.ClientResponse
        
    Raises:
        DownloadError: On fetch failure
    """
    try:
        async with session.request(
            method,
            url,
            timeout=aiohttp.ClientTimeout(total=timeout),
            headers=headers,
            **kwargs,
        ) as response:
            if response.status == 429:
                retry_after = int(response.headers.get("Retry-After", 60))
                raise RateLimitError(SourceType.ARXIV, retry_after)
            
            if response.status in (503, 502, 504):
                raise SourceUnavailableError(SourceType.ARXIV)
            
            response.raise_for_status()
            return response
            
    except aiohttp.ClientResponseError as e:
        raise DownloadError(url, f"HTTP {e.status}: {e.message}")
    except asyncio.TimeoutError:
        raise DownloadError(url, f"Request timed out after {timeout}s")
    except aiohttp.ClientError as e:
        raise DownloadError(url, str(e))


async def download_file(
    session: aiohttp.ClientSession,
    url: str,
    output_path: Path,
    timeout: int = 120,
    chunk_size: int = 8192,
    progress_callback: Optional[Callable[[int, int], None]] = None,
) -> Path:
    """
    Download a file with progress tracking and chunked writing.
    
    Args:
        session: aiohttp session
        url: URL to download
        output_path: Local path to save file
        timeout: Request timeout in seconds
        chunk_size: Size of chunks to download
        progress_callback: Called with (downloaded_bytes, total_bytes)
        
    Returns:
        Path to downloaded file
        
    Raises:
        DownloadError: On download failure
    """
    try:
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as response:
            response.raise_for_status()
            
            total_size = int(response.headers.get("Content-Length", 0))
            downloaded = 0
            
            # Ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, "wb") as f:
                async for chunk in response.content.iter_chunked(chunk_size):
                    f.write(chunk)
                    downloaded += len(chunk)
                    
                    if progress_callback and total_size > 0:
                        progress_callback(downloaded, total_size)
            
            logger.debug(f"Downloaded {downloaded} bytes to {output_path}")
            return output_path
            
    except Exception as e:
        # Clean up partial download
        if output_path.exists():
            output_path.unlink()
        raise DownloadError(url, str(e))


async def fetch_json(
    session: aiohttp.ClientSession,
    url: str,
    timeout: int = 30,
    headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Fetch and parse JSON from URL."""
    async with session.get(
        url,
        timeout=aiohttp.ClientTimeout(total=timeout),
        headers=headers,
    ) as response:
        response.raise_for_status()
        return await response.json()


# =============================================================================
# Text Processing Utilities
# =============================================================================

def normalize_title(title: str) -> str:
    """
    Normalize paper title for deduplication.
    
    - Lowercase
    - Remove extra whitespace
    - Remove common prefixes/suffixes
    - Unicode normalization
    """
    import unicodedata
    
    # Unicode normalize
    title = unicodedata.normalize("NFKC", title)
    
    # Lowercase and strip
    title = title.lower().strip()
    
    # Remove common prefixes
    prefixes = ["a ", "an ", "the ", "on ", "towards "]
    for prefix in prefixes:
        if title.startswith(prefix):
            title = title[len(prefix):]
    
    # Collapse whitespace
    title = re.sub(r"\s+", " ", title)
    
    return title


def normalize_author_name(name: str) -> str:
    """
    Normalize author name for matching.
    
    Handles various formats:
    - "First Last"
    - "Last, First"
    - "F. Last"
    """
    import unicodedata
    
    # Unicode normalize
    name = unicodedata.normalize("NFKC", name)
    
    # Strip and lowercase
    name = name.lower().strip()
    
    # Remove titles
    titles = ["dr.", "prof.", "professor", "phd", "ph.d."]
    for title in titles:
        name = name.replace(title, "")
    
    # Handle "Last, First" format
    if "," in name:
        parts = name.split(",", 1)
        if len(parts) == 2:
            name = f"{parts[1].strip()} {parts[0].strip()}"
    
    # Collapse whitespace
    name = re.sub(r"\s+", " ", name).strip()
    
    return name


def generate_paper_id(title: str, authors: List[str]) -> str:
    """Generate a unique ID for a paper based on title and authors."""
    title_norm = normalize_title(title)
    authors_norm = "|".join(sorted([normalize_author_name(a) for a in authors[:3]]))
    content = f"{title_norm}::{authors_norm}"
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def extract_arxiv_id(text: str) -> Optional[str]:
    """
    Extract arXiv ID from various formats.
    
    Handles:
    - 2301.01234
    - arXiv:2301.01234
    - https://arxiv.org/abs/2301.01234
    - https://arxiv.org/pdf/2301.01234.pdf
    """
    patterns = [
        r"arxiv[:\s]*(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"arxiv\.org/(?:abs|pdf)/(\d{4}\.\d{4,5}(?:v\d+)?)",
        r"^(\d{4}\.\d{4,5}(?:v\d+)?)$",
    ]
    
    text = text.lower().strip()
    
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return match.group(1)
    
    return None


def extract_doi(text: str) -> Optional[str]:
    """Extract DOI from text."""
    pattern = r"10\.\d{4,}/[^\s]+"
    match = re.search(pattern, text)
    return match.group(0) if match else None


# =============================================================================
# Date Utilities
# =============================================================================

def parse_date(date_str: str) -> Optional[datetime]:
    """
    Parse date from various formats used by different sources.
    
    Handles:
    - ISO 8601: 2024-01-15T10:30:00Z
    - arXiv format: Mon, 15 Jan 2024 10:30:00 GMT
    - Simple: 2024-01-15
    - Year-month: 2024-01
    """
    formats = [
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d",
        "%Y-%m",
        "%a, %d %b %Y %H:%M:%S %Z",
        "%d %b %Y",
        "%B %Y",
    ]
    
    date_str = date_str.strip()
    
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    
    # Try dateutil as fallback
    try:
        from dateutil import parser
        return parser.parse(date_str)
    except (ImportError, ValueError):
        pass
    
    logger.warning(f"Could not parse date: {date_str}")
    return None


def is_recent(dt: datetime, days: int = 7) -> bool:
    """Check if a datetime is within the last N days."""
    if dt is None:
        return False
    return (datetime.utcnow() - dt).days <= days


# =============================================================================
# URL Utilities
# =============================================================================

def get_pdf_url_from_arxiv(arxiv_id: str) -> str:
    """Get PDF download URL for an arXiv paper."""
    # Remove version suffix for consistent URL
    base_id = re.sub(r"v\d+$", "", arxiv_id)
    return f"https://arxiv.org/pdf/{arxiv_id}.pdf"


def get_abs_url_from_arxiv(arxiv_id: str) -> str:
    """Get abstract page URL for an arXiv paper."""
    return f"https://arxiv.org/abs/{arxiv_id}"


def sanitize_filename(name: str, max_length: int = 200) -> str:
    """
    Sanitize a string for use as a filename.
    
    - Remove/replace invalid characters
    - Truncate to max length
    - Handle edge cases
    """
    # Replace invalid characters
    name = re.sub(r'[<>:"/\\|?*]', "_", name)
    
    # Replace whitespace with underscores
    name = re.sub(r"\s+", "_", name)
    
    # Remove leading/trailing dots and spaces
    name = name.strip(". ")
    
    # Truncate
    if len(name) > max_length:
        name = name[:max_length].rsplit("_", 1)[0]
    
    # Ensure not empty
    if not name:
        name = "unnamed"
    
    return name


# =============================================================================
# Batch Processing
# =============================================================================

async def batch_process(
    items: List[T],
    processor: Callable[[T], Any],
    batch_size: int = 10,
    delay_between_batches: float = 1.0,
    max_concurrent: int = 5,
) -> List[Any]:
    """
    Process items in batches with concurrency control.
    
    Args:
        items: Items to process
        processor: Async function to process each item
        batch_size: Number of items per batch
        delay_between_batches: Delay between batches in seconds
        max_concurrent: Maximum concurrent tasks within a batch
        
    Returns:
        List of results (None for failed items)
    """
    results = []
    semaphore = asyncio.Semaphore(max_concurrent)
    
    async def process_with_semaphore(item):
        async with semaphore:
            try:
                return await processor(item)
            except Exception as e:
                logger.error(f"Failed to process item: {e}")
                return None
    
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        batch_results = await asyncio.gather(
            *[process_with_semaphore(item) for item in batch],
            return_exceptions=True
        )
        
        for result in batch_results:
            if isinstance(result, Exception):
                logger.error(f"Batch item failed: {result}")
                results.append(None)
            else:
                results.append(result)
        
        # Delay between batches
        if i + batch_size < len(items):
            await asyncio.sleep(delay_between_batches)
    
    return results


# =============================================================================
# Caching Utilities
# =============================================================================

class SimpleCache:
    """
    Simple in-memory cache with TTL support.
    
    For more robust caching, consider using diskcache or redis.
    """
    
    def __init__(self, ttl_seconds: int = 3600):
        self.ttl = ttl_seconds
        self._cache: Dict[str, tuple[Any, float]] = {}
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired."""
        async with self._lock:
            if key in self._cache:
                value, timestamp = self._cache[key]
                if time.time() - timestamp < self.ttl:
                    return value
                else:
                    del self._cache[key]
        return None
    
    async def set(self, key: str, value: Any) -> None:
        """Set value in cache."""
        async with self._lock:
            self._cache[key] = (value, time.time())
    
    async def invalidate(self, key: str) -> None:
        """Remove key from cache."""
        async with self._lock:
            self._cache.pop(key, None)
    
    async def clear(self) -> None:
        """Clear all cache entries."""
        async with self._lock:
            self._cache.clear()
    
    def size(self) -> int:
        """Get number of cached items."""
        return len(self._cache)
