"""
Zenith Browser Agent — Browser Controller (V2)
================================================
Playwright wrapper with:
  - Smart waiting + network idle detection
  - Screenshot management
  - DOM element extraction (THE GOLD MINE)
  - Click-by-index (no more coordinate guessing)
  - Time-aware search URLs
  - Headless mode support

Upgraded from V1 with:
  - dom_capture() → returns indexed elements as text
  - click_element() → clicks by DOM index
  - search_url() → builds time-aware search queries
"""

import asyncio
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Tuple, Dict, Any, List
from urllib.parse import quote_plus
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from PIL import Image
from io import BytesIO

from .config import BrowserConfig, SCREENSHOTS_DIR
from .dom_utils import DOMParser, DOMElement


class BrowserController:
    """
    Manages the Playwright browser lifecycle, page interactions,
    screenshot capture, and DOM element extraction.
    """

    def __init__(self, config: Optional[BrowserConfig] = None):
        self.config = config or BrowserConfig()
        self._playwright = None
        self._browser: Optional[Browser] = None
        self._context: Optional[BrowserContext] = None
        self._page: Optional[Page] = None
        self._step_count = 0
        
        # DOM state (cached between calls)
        self._dom_elements: List[DOMElement] = []
        self._dom_text: str = ""

    async def start(self) -> "BrowserController":
        """Launch browser and create a new page."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.config.headless,
            args=[
                "--no-sandbox",
                "--disable-blink-features=AutomationControlled",
                "--disable-infobars",
            ]
        )
        self._context = await self._browser.new_context(
            viewport={
                "width": self.config.viewport_width,
                "height": self.config.viewport_height,
            },
            user_agent=self.config.user_agent,
        )
        self._page = await self._context.new_page()
        self._page.set_default_timeout(self.config.default_timeout)
        self._page.set_default_navigation_timeout(self.config.navigation_timeout)

        # Navigate to start URL
        await self.goto(self.config.start_url)
        return self

    async def stop(self):
        """Close browser and cleanup."""
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        self._page = None
        self._context = None
        self._browser = None
        self._playwright = None

    @property
    def page(self) -> Page:
        if self._page is None:
            raise RuntimeError("Browser not started. Call start() first.")
        return self._page

    # ─── Navigation ────────────────────────────────────────────

    async def goto(self, url: str) -> str:
        """Navigate to URL with smart waiting."""
        try:
            await self.page.goto(url, wait_until="domcontentloaded")
            if self.config.wait_for_network_idle:
                try:
                    await self.page.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    pass  # Timeout is OK, page might have streaming content
            # Auto-refresh DOM after navigation
            await self._refresh_dom()
        except Exception as e:
            print(f"⚠️ Navigation error: {e}")
        return self.page.url

    async def go_back(self) -> str:
        """Go back in browser history."""
        await self.page.go_back(wait_until="domcontentloaded")
        await self._refresh_dom()
        return self.page.url

    async def reload(self) -> str:
        """Reload current page."""
        await self.page.reload(wait_until="domcontentloaded")
        await self._refresh_dom()
        return self.page.url

    async def search_url(self, query: str, time_filter: str = "none") -> str:
        """
        Navigate directly to a search URL with the query pre-filled.
        Solves: "it should start with duckduckgo.com/q=? and insert its query"
        
        Args:
            query: Search query
            time_filter: "day", "week", "month", "year", or "none"
            
        Returns:
            The resulting URL
        """
        encoded = quote_plus(query)
        
        # DuckDuckGo time filters
        time_params = {
            "day": "&df=d",
            "week": "&df=w",
            "month": "&df=m",
            "year": "&df=y",
            "none": "",
        }
        time_param = time_params.get(time_filter, "")
        
        url = f"https://duckduckgo.com/?q={encoded}{time_param}"
        return await self.goto(url)

    # ─── Actions (Coordinate-based) ───────────────────────────

    async def click(self, x: float, y: float):
        """Click at absolute coordinates with a visual red dot marker."""
        # Visual Red Dot for better loop detection and debugging
        marker_js = f"""
            (() => {{
                const dot = document.createElement('div');
                dot.style.position = 'fixed';
                dot.style.left = '{x - 5}px';
                dot.style.top = '{y - 5}px';
                dot.style.width = '10px';
                dot.style.height = '10px';
                dot.style.backgroundColor = 'red';
                dot.style.borderRadius = '50%';
                dot.style.zIndex = '999999';
                dot.style.pointerEvents = 'none';
                dot.id = 'zenith-click-marker';
                
                // Remove existing marker
                const existing = document.getElementById('zenith-click-marker');
                if (existing) existing.remove();
                
                document.body.appendChild(dot);
                
                // Keep it for a short while so it's visible in the screenshot
                setTimeout(() => {{ if(dot) dot.remove(); }}, 2000);
            }})();
        """
        try:
            await self.page.evaluate(marker_js)
        except Exception:
            pass # Non-critical
            
        await self.page.mouse.click(x, y)
        await self._wait_after_action()
        await self._refresh_dom()

    async def click_normalized(self, nx: float, ny: float):
        """Click at normalized coordinates (0-1000 range → pixel coords)."""
        vp = self.page.viewport_size or {"width": 1280, "height": 800}
        x = (nx / 1000) * vp["width"]
        y = (ny / 1000) * vp["height"]
        await self.click(x, y)

    # ─── Actions (Index-based — THE GOLD MINE) ───────────────

    async def click_element(self, index: int) -> bool:
        """
        Click an element by its DOM index number.
        
        This is THE core upgrade from FOLDER_ANALYSIS.md.
        Instead of "click at (342, 198)" (can miss),
        we do "click element [5]" (always hits).
        
        Returns True if the element was found and clicked.
        """
        element = DOMParser.find_by_index(self._dom_elements, index)
        if element:
            await self.page.mouse.click(element.center_x, element.center_y)
            await self._wait_after_action()
            await self._refresh_dom()
            return True
        else:
            print(f"⚠️ Element [{index}] not found in DOM. Refreshing...")
            await self._refresh_dom()
            element = DOMParser.find_by_index(self._dom_elements, index)
            if element:
                await self.page.mouse.click(element.center_x, element.center_y)
                await self._wait_after_action()
                await self._refresh_dom()
                return True
            return False

    async def click_element_by_text(self, text: str) -> bool:
        """
        Click the first element whose visible text contains the given string.
        Useful for: "Click the 'Models' tab"
        """
        element = DOMParser.find_by_text(self._dom_elements, text)
        if element:
            await self.page.mouse.click(element.center_x, element.center_y)
            await self._wait_after_action()
            await self._refresh_dom()
            return True
        return False

    async def type_into_element(self, index: int, text: str, press_enter: bool = True):
        """
        Click an input element by index and type into it.
        Handles: click to focus → clear → type → optional Enter.
        """
        element = DOMParser.find_by_index(self._dom_elements, index)
        if element:
            await self.page.mouse.click(element.center_x, element.center_y)
            await asyncio.sleep(0.3)
            await self.page.keyboard.press("Control+a")
            await self.page.keyboard.type(text, delay=30)
            if press_enter:
                await self.page.keyboard.press("Enter")
            await self._wait_after_action()
            await self._refresh_dom()
            return True
        return False

    # ─── Actions (Raw keyboard/mouse) ─────────────────────────

    async def type_text(self, text: str, press_enter: bool = True, delay: int = 30):
        """Type text with optional Enter press."""
        await self.page.keyboard.type(text, delay=delay)
        if press_enter:
            await self.page.keyboard.press("Enter")
        await self._wait_after_action()

    async def press_key(self, key: str):
        """Press a keyboard key (Enter, Escape, Tab, etc.)."""
        await self.page.keyboard.press(key)
        await self._wait_after_action()

    async def scroll(self, direction: str = "down", amount: int = 600):
        """Scroll the page."""
        delta = amount if direction == "down" else -amount
        await self.page.mouse.wheel(0, delta)
        await self._wait_after_action()
        await self._refresh_dom()  # Elements change after scroll!

    async def select_all_and_type(self, text: str):
        """Select all text in focused element and replace."""
        await self.page.keyboard.press("Control+a")
        await self.page.keyboard.type(text, delay=30)

    # ─── DOM Capture (THE BACKEND PATCH) ──────────────────────

    async def dom_capture(self) -> str:
        """
        Extract all interactive elements and return as text.
        This is what the "Brain" (Scout/AgentCPM) reads
        instead of looking at a screenshot.
        
        Returns text like:
            # Interactive Elements on Page (42 total):
            [0] <button id="search-btn"> "Search"  (400, 50)
            [1] <a href="/models"> "Models"  (200, 30)
        """
        await self._refresh_dom()
        return self._dom_text

    async def get_dom_elements(self) -> List[DOMElement]:
        """Get raw DOM elements (for programmatic use)."""
        await self._refresh_dom()
        return self._dom_elements

    # ─── Page State ────────────────────────────────────────────

    async def get_url(self) -> str:
        """Get current page URL."""
        return self.page.url

    async def get_title(self) -> str:
        """Get current page title."""
        return await self.page.title()

    async def get_text_content(self) -> str:
        """Get visible text content of the page (truncated)."""
        try:
            text = await self.page.evaluate("document.body.innerText")
            return text[:5000] if text else ""
        except Exception:
            return ""

    async def get_page_info(self) -> Dict[str, Any]:
        """Get structured page state information including DOM."""
        return {
            "url": await self.get_url(),
            "title": await self.get_title(),
            "viewport": self.page.viewport_size,
            "dom_elements_count": len(self._dom_elements),
            "dom_text": self._dom_text,
        }

    async def get_full_context(self) -> str:
        """
        Get EVERYTHING about the current page as text.
        This is injected into the Brain's prompt.
        
        Returns a combined string with:
          - URL + title
          - DOM elements list
          - Page text content (truncated)
          - Current date/time (for time-awareness)
        """
        url = await self.get_url()
        title = await self.get_title()
        dom = await self.dom_capture()
        text = await self.get_text_content()
        now = datetime.now()

        return (
            f"# Current Page State\n"
            f"URL: {url}\n"
            f"Title: {title}\n"
            f"Current Date: {now.strftime('%B %d, %Y')} ({now.strftime('%A')})\n"
            f"Current Time: {now.strftime('%H:%M')}\n"
            f"\n{dom}\n"
            f"\n# Page Text (first 2000 chars):\n{text[:2000]}\n"
        )

    # ─── Screenshots ──────────────────────────────────────────

    async def take_screenshot(self, save: bool = True) -> Tuple[bytes, Optional[Path]]:
        """
        Take a screenshot and optionally save it.
        Returns (raw_bytes, save_path).
        """
        self._step_count += 1
        screenshot_bytes = await self.page.screenshot(type="png")

        save_path = None
        if save:
            save_path = SCREENSHOTS_DIR / f"step_{self._step_count:03d}.png"
            with open(save_path, "wb") as f:
                f.write(screenshot_bytes)

        return screenshot_bytes, save_path

    async def take_screenshot_pil(self, save: bool = True) -> Tuple[Image.Image, Optional[Path]]:
        """Take screenshot as PIL Image."""
        raw_bytes, save_path = await self.take_screenshot(save=save)
        image = Image.open(BytesIO(raw_bytes)).convert("RGB")
        return image, save_path

    # ─── Internal ──────────────────────────────────────────────

    async def _refresh_dom(self):
        """Re-extract DOM elements from the current page."""
        try:
            self._dom_elements = await DOMParser.extract(self.page)
            self._dom_text = DOMParser.to_text(self._dom_elements)
        except Exception as e:
            print(f"⚠️ DOM refresh error: {e}")
            self._dom_elements = []
            self._dom_text = "# DOM extraction failed"

    async def _wait_after_action(self):
        """Wait after an action for page to settle."""
        await asyncio.sleep(self.config.wait_after_action)

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, *args):
        await self.stop()
