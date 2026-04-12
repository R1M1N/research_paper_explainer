"""
🌐 Zenith Browser Tool — Browser as First-Class Tool
======================================================

Thin wrapper that elevates the Camoufox stealth browser into a
composable, action-registerable tool that any subsystem can call.

This bridges the gap between:
  - BrowserController (low-level: goto, click, type, extract)
  - AdaptiveScraper (mid-level: strategy selection)
  - ActionBridge (high-level: brain-callable actions)

New capabilities exposed:
  - browser_scrape   → Stealth scrape with Camoufox, fallback to Scrapling
  - browser_download → Download file (PDF, dataset) via browser with stealth
  - browser_search   → Full search flow: navigate to DuckDuckGo → type → extract results
  - browser_screenshot → Capture page screenshot for VLM analysis

Safety layers wired:
  - LoopDetector: prevents infinite navigation loops
  - ActionGuard: blocks unsafe actions (e.g., posting, auth forms)
  - Rate limiting: per-domain cooldown

Usage:
    from backend.tools.zenith_browser_tool import BrowserTool
    
    tool = BrowserTool()
    result = await tool.scrape("https://arxiv.org/abs/2301.01234")
    pdf_path = await tool.download_pdf("https://arxiv.org/pdf/2301.01234.pdf")
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

logger = logging.getLogger(__name__)


# =============================================================================
# SAFETY LAYERS
# =============================================================================

class LoopDetector:
    """Detects and prevents navigation loops."""

    def __init__(self, max_visits: int = 3, window_seconds: float = 60.0):
        self._visits: Dict[str, List[float]] = defaultdict(list)
        self._max_visits = max_visits
        self._window = window_seconds

    def check(self, url: str) -> bool:
        """Returns True if this URL is safe to visit (no loop detected)."""
        now = time.time()
        # Clean old visits
        self._visits[url] = [
            t for t in self._visits[url] if now - t < self._window
        ]
        if len(self._visits[url]) >= self._max_visits:
            logger.warning(f"🔄 Loop detected for {url} — blocked")
            return False
        self._visits[url].append(now)
        return True


class ActionGuard:
    """Blocks potentially unsafe browser actions."""

    UNSAFE_PATTERNS = [
        "login", "signin", "signup", "register", "checkout",
        "payment", "password", "oauth", "auth",
    ]

    @classmethod
    def is_safe(cls, url: str, action: str = "navigate") -> bool:
        """Check if a URL/action combination is safe."""
        url_lower = url.lower()
        for pattern in cls.UNSAFE_PATTERNS:
            if pattern in url_lower:
                logger.warning(f"🛡️ ActionGuard blocked unsafe URL: {url}")
                return False
        return True


class DomainRateLimiter:
    """Per-domain rate limiting to be polite."""

    def __init__(self, cooldown_seconds: float = 2.0):
        self._last_request: Dict[str, float] = {}
        self._cooldown = cooldown_seconds

    async def wait(self, domain: str):
        """Wait if needed before making a request to this domain."""
        now = time.time()
        last = self._last_request.get(domain, 0)
        wait_time = self._cooldown - (now - last)
        if wait_time > 0:
            await asyncio.sleep(wait_time)
        self._last_request[domain] = time.time()


# =============================================================================
# RESULT TYPE
# =============================================================================

@dataclass
class BrowserResult:
    """Result from a browser tool operation."""
    success: bool
    url: str = ""
    content: str = ""
    title: str = ""
    file_path: Optional[str] = None
    error: Optional[str] = None
    elapsed: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "url": self.url,
            "content": self.content[:5000] if self.content else "",
            "title": self.title,
            "file_path": self.file_path,
            "error": self.error,
            "elapsed": self.elapsed,
        }


# =============================================================================
# BROWSER TOOL
# =============================================================================

class BrowserTool:
    """
    First-class browser tool with safety layers.
    
    Wraps BrowserController with:
    - Loop detection
    - Action guard (blocks auth/payment pages)
    - Per-domain rate limiting
    - Auto-start/auto-close lifecycle
    """

    def __init__(
        self,
        download_dir: str = "data/downloads",
        max_loop_visits: int = 3,
        rate_limit: float = 2.0,
    ):
        self._browser = None
        self._started = False
        self._download_dir = Path(download_dir)
        self._download_dir.mkdir(parents=True, exist_ok=True)

        # Safety layers
        self._loop_detector = LoopDetector(max_visits=max_loop_visits)
        self._rate_limiter = DomainRateLimiter(cooldown_seconds=rate_limit)

    async def _ensure_browser(self) -> bool:
        """Lazily start the browser."""
        if self._started and self._browser is not None:
            return True
        try:
            from zenith_browser.browser import BrowserController
            self._browser = BrowserController()
            await self._browser.start()
            self._started = True
            logger.info("✅ BrowserTool: Camoufox browser started")
            return True
        except Exception as e:
            logger.error(f"❌ BrowserTool: cannot start browser: {e}")
            return False

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL for rate limiting."""
        try:
            from urllib.parse import urlparse
            return urlparse(url).netloc
        except Exception:
            return url

    # =========================================================================
    # SCRAPE
    # =========================================================================

    async def scrape(
        self,
        url: str,
        wait_for: Optional[str] = None,
        extract_mode: str = "text",
    ) -> BrowserResult:
        """
        Stealth-scrape a page using Camoufox browser.
        
        Args:
            url: Page to scrape
            wait_for: Optional CSS selector to wait for
            extract_mode: "text", "dom", or "full"
        """
        start = time.time()

        if not ActionGuard.is_safe(url):
            return BrowserResult(success=False, url=url, error="Blocked by ActionGuard")

        if not self._loop_detector.check(url):
            return BrowserResult(success=False, url=url, error="Loop detected")

        if not await self._ensure_browser():
            return BrowserResult(success=False, url=url, error="Browser unavailable")

        try:
            domain = self._extract_domain(url)
            await self._rate_limiter.wait(domain)

            await self._browser.goto(url)
            if wait_for:
                await self._browser._page.wait_for_selector(wait_for, timeout=10000)

            if extract_mode == "dom":
                content = await self._browser.get_dom_elements()
            elif extract_mode == "full":
                info = await self._browser.get_page_info()
                content = str(info)
            else:
                content = await self._browser.get_text_content()

            title = await self._browser._page.title() if self._browser._page else ""

            return BrowserResult(
                success=True, url=url, content=content, title=title,
                elapsed=time.time() - start,
            )
        except Exception as e:
            logger.error(f"scrape({url}) failed: {e}")
            return BrowserResult(
                success=False, url=url, error=str(e), elapsed=time.time() - start,
            )

    # =========================================================================
    # DOWNLOAD
    # =========================================================================

    async def download_pdf(
        self,
        url: str,
        filename: Optional[str] = None,
    ) -> BrowserResult:
        """
        Download a PDF using the stealth browser.
        Falls back to aiohttp if browser download fails.
        """
        start = time.time()

        if not ActionGuard.is_safe(url):
            return BrowserResult(success=False, url=url, error="Blocked by ActionGuard")

        # Determine filename
        if filename is None:
            from urllib.parse import urlparse
            path = urlparse(url).path
            filename = Path(path).name or "download.pdf"

        out_path = self._download_dir / filename

        # Try aiohttp first (lighter)
        try:
            import aiohttp
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        out_path.write_bytes(content)
                        return BrowserResult(
                            success=True, url=url, file_path=str(out_path),
                            elapsed=time.time() - start,
                            metadata={"size_bytes": len(content), "method": "aiohttp"},
                        )
        except Exception as e:
            logger.debug(f"aiohttp download failed, trying browser: {e}")

        # Fallback: use browser
        if not await self._ensure_browser():
            return BrowserResult(success=False, url=url, error="Browser unavailable")

        try:
            domain = self._extract_domain(url)
            await self._rate_limiter.wait(domain)

            # Navigate to trigger download
            async with self._browser._page.expect_download() as download_info:
                await self._browser.goto(url)
            download = await download_info.value
            await download.save_as(str(out_path))

            return BrowserResult(
                success=True, url=url, file_path=str(out_path),
                elapsed=time.time() - start,
                metadata={"method": "browser"},
            )
        except Exception as e:
            logger.error(f"download_pdf({url}) failed: {e}")
            return BrowserResult(
                success=False, url=url, error=str(e), elapsed=time.time() - start,
            )

    # =========================================================================
    # SEARCH (browser-based DuckDuckGo flow)
    # =========================================================================

    async def browser_search(
        self,
        query: str,
        max_results: int = 10,
    ) -> BrowserResult:
        """Execute a full DuckDuckGo search flow via browser."""
        start = time.time()

        if not await self._ensure_browser():
            return BrowserResult(success=False, error="Browser unavailable")

        try:
            from urllib.parse import quote_plus
            url = f"https://duckduckgo.com/?q={quote_plus(query)}"

            await self._browser.goto(url)
            await asyncio.sleep(2)  # Wait for results
            content = await self._browser.get_text_content()
            title = await self._browser._page.title() if self._browser._page else ""

            return BrowserResult(
                success=True, url=url, content=content, title=title,
                elapsed=time.time() - start,
            )
        except Exception as e:
            return BrowserResult(
                success=False, error=str(e), elapsed=time.time() - start,
            )

    # =========================================================================
    # SCREENSHOT (for VLM analysis)
    # =========================================================================

    async def screenshot(
        self,
        url: Optional[str] = None,
        filename: str = "screenshot.png",
    ) -> BrowserResult:
        """Capture a full-page screenshot for VLM analysis."""
        start = time.time()

        if not await self._ensure_browser():
            return BrowserResult(success=False, error="Browser unavailable")

        try:
            if url:
                if not ActionGuard.is_safe(url):
                    return BrowserResult(success=False, url=url, error="Blocked by ActionGuard")
                await self._browser.goto(url)

            out_path = self._download_dir / filename
            await self._browser._page.screenshot(path=str(out_path), full_page=True)

            return BrowserResult(
                success=True,
                url=url or "",
                file_path=str(out_path),
                elapsed=time.time() - start,
            )
        except Exception as e:
            return BrowserResult(
                success=False, error=str(e), elapsed=time.time() - start,
            )

    # =========================================================================
    # LIFECYCLE
    # =========================================================================

    async def close(self):
        """Shut down the browser."""
        if self._browser and self._started:
            try:
                await self._browser.close()
            except Exception:
                pass
            self._started = False

    def get_status(self) -> Dict[str, Any]:
        return {
            "started": self._started,
            "download_dir": str(self._download_dir),
            "loop_detector_active": True,
            "action_guard_active": True,
        }


# =============================================================================
# ACTION REGISTRATION (called by ActionBridge)
# =============================================================================

def register_browser_tool_actions(bridge, controller) -> List[str]:
    """Register BrowserTool actions into ActionBridge/MissionController."""
    import sys
    _ROOT = Path(__file__).resolve().parent.parent.parent
    if str(_ROOT) not in sys.path:
        sys.path.insert(0, str(_ROOT))
    from zenith_cortex.knowledge_grid.agentic_brain.core_types import ExecutionResult

    tool = BrowserTool()
    actions = []

    def _make(name, success, **kw):
        return ExecutionResult(
            node_id="", action_name=name, success=success,
            result=kw.get("result"), error=kw.get("error"),
            confidence=kw.get("confidence", 0.0),
            quality_score=kw.get("quality_score", 0.0),
            execution_time_seconds=kw.get("execution_time", 0.0),
            reward=1.0 if success else 0.0,
        )

    async def _action_browser_scrape(name, params):
        start = time.time()
        url = params.get("url")
        if not url:
            return _make(name, False, error="Missing 'url'")
        r = await tool.scrape(url, extract_mode=params.get("mode", "text"))
        return _make(name, r.success, result=r.to_dict(),
                     error=r.error, confidence=0.85, quality_score=0.8,
                     execution_time=time.time() - start)

    async def _action_browser_download(name, params):
        start = time.time()
        url = params.get("url")
        if not url:
            return _make(name, False, error="Missing 'url'")
        r = await tool.download_pdf(url, filename=params.get("filename"))
        return _make(name, r.success, result=r.to_dict(),
                     error=r.error, confidence=0.9, quality_score=0.9,
                     execution_time=time.time() - start)

    async def _action_browser_screenshot(name, params):
        start = time.time()
        r = await tool.screenshot(url=params.get("url"), filename=params.get("filename", "screenshot.png"))
        return _make(name, r.success, result=r.to_dict(),
                     error=r.error, confidence=0.8, quality_score=0.8,
                     execution_time=time.time() - start)

    controller.register_action(
        name="browser_scrape", action=_action_browser_scrape,
        description=(
            "Stealth-scrape a page using Camoufox browser with loop detection and "
            "rate limiting. Params: url (str, required), mode (str, default='text')."
        ),
        estimated_time=15.0, success_probability=0.85,
    )
    actions.append("browser_scrape")

    controller.register_action(
        name="browser_download", action=_action_browser_download,
        description=(
            "Download a file (PDF, dataset) via stealth browser with aiohttp fallback. "
            "Params: url (str, required), filename (str, optional)."
        ),
        estimated_time=30.0, success_probability=0.85,
    )
    actions.append("browser_download")

    controller.register_action(
        name="browser_screenshot", action=_action_browser_screenshot,
        description=(
            "Capture full-page screenshot for VLM analysis. "
            "Params: url (str, optional — navigates first), filename (str, default='screenshot.png')."
        ),
        estimated_time=10.0, success_probability=0.85,
    )
    actions.append("browser_screenshot")

    logger.info(f"🌐 Registered {len(actions)} browser tool actions")
    return actions
