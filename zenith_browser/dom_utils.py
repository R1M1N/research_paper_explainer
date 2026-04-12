"""
Zenith Browser Agent — DOM Parser & Element Indexer
=====================================================
THE GOLD MINE (from browser-use/dom).

Extracts every interactive element on the page, assigns it
a numeric index [0], [1], [2]..., and produces a text
representation that ANY model can understand — even text-only
models like AgentCPM.

This eliminates coordinate guessing. Instead of:
  "Click at (342, 198)"    ← fragile, breaks with popups
The model says:
  "Click element [5]"      ← always correct

Usage:
    elements = await dom_parser.extract(page)
    text = dom_parser.to_text(elements)
    # text looks like:
    # [0] <button id='search-btn'> "Search"  at (400, 50)
    # [1] <a href='/models'> "Models"  at (200, 30)
    # [2] <input placeholder='Search...'> ""  at (600, 50)
"""

from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from playwright.async_api import Page


@dataclass
class DOMElement:
    """A single interactive element on the page."""
    index: int
    tag: str
    text: str
    center_x: float
    center_y: float
    width: float
    height: float
    attributes: Dict[str, str] = field(default_factory=dict)
    is_visible: bool = True

    def __repr__(self):
        attrs = " ".join(f'{k}="{v}"' for k, v in self.attributes.items() if v)
        return f'[{self.index}] <{self.tag} {attrs}> "{self.text[:50]}" at ({self.center_x:.0f}, {self.center_y:.0f})'


# JavaScript injected into the page to extract elements
JS_EXTRACT_ELEMENTS = """
() => {
    const results = [];
    const selectors = [
        'button', 'a[href]', 'input', 'select', 'textarea',
        '[role="button"]', '[role="link"]', '[role="tab"]',
        '[role="menuitem"]', '[role="checkbox"]', '[role="radio"]',
        '[onclick]', '[tabindex]',
        'summary',          // <details> toggles
        'label[for]',       // clickable labels
    ];
    
    // Deduplicate by using a Set of elements
    const seen = new Set();
    const allElements = [];
    
    for (const selector of selectors) {
        try {
            const els = document.querySelectorAll(selector);
            els.forEach(el => {
                if (!seen.has(el)) {
                    seen.add(el);
                    allElements.push(el);
                }
            });
        } catch(e) {}
    }
    
    let idx = 0;
    for (const el of allElements) {
        const rect = el.getBoundingClientRect();
        const style = window.getComputedStyle(el);
        
        // Skip invisible, zero-size, or off-screen elements
        if (rect.width < 5 || rect.height < 5) continue;
        if (style.visibility === 'hidden' || style.display === 'none') continue;
        if (style.opacity === '0') continue;
        if (rect.bottom < 0 || rect.top > window.innerHeight) continue;
        if (rect.right < 0 || rect.left > window.innerWidth) continue;
        
        // Get meaningful text
        let text = '';
        if (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
            text = el.value || el.placeholder || '';
        } else {
            text = (el.innerText || el.textContent || '').trim();
        }
        // Truncate long text
        if (text.length > 80) text = text.substring(0, 77) + '...';
        
        results.push({
            index: idx++,
            tag: el.tagName.toLowerCase(),
            text: text,
            center_x: rect.left + rect.width / 2,
            center_y: rect.top + rect.height / 2,
            width: rect.width,
            height: rect.height,
            attributes: {
                id: el.id || '',
                name: el.name || '',
                type: el.type || '',
                href: el.href || '',
                placeholder: el.placeholder || '',
                aria_label: el.getAttribute('aria-label') || '',
                role: el.getAttribute('role') || '',
                value: (el.tagName === 'INPUT' ? (el.value || '') : ''),
            }
        });
    }
    return results;
}
"""

# JavaScript to highlight an element with a red border (for debugging)
JS_HIGHLIGHT_ELEMENT = """
(selector) => {
    const el = document.querySelector(selector);
    if (el) {
        el.style.outline = '3px solid red';
        el.style.outlineOffset = '2px';
        setTimeout(() => { el.style.outline = ''; }, 2000);
    }
}
"""


class DOMParser:
    """
    Extracts interactive elements from a Playwright page
    and converts them to indexed text for LLM consumption.
    """

    @staticmethod
    async def extract(page: Page) -> List[DOMElement]:
        """
        Extract all interactive elements from the current page.
        Returns a list of DOMElement objects with indices.
        """
        try:
            raw_elements = await page.evaluate(JS_EXTRACT_ELEMENTS)
        except Exception as e:
            print(f"⚠️ DOM extraction failed: {e}")
            return []

        elements = []
        for raw in raw_elements:
            elements.append(DOMElement(
                index=raw["index"],
                tag=raw["tag"],
                text=raw["text"],
                center_x=raw["center_x"],
                center_y=raw["center_y"],
                width=raw["width"],
                height=raw["height"],
                attributes=raw.get("attributes", {}),
            ))

        return elements

    @staticmethod
    def to_text(elements: List[DOMElement], max_elements: int = 50) -> str:
        """
        Convert elements to a numbered text list for the LLM.
        
        Example output:
            # Interactive Elements on Page (42 total):
            [0] <button id="search-btn"> "Search"  (400, 50)
            [1] <a href="/models"> "Models"  (200, 30)
            [2] <input placeholder="Type here..."> ""  (600, 50)
        """
        if not elements:
            return "# No interactive elements found on this page."

        visible = [e for e in elements if e.is_visible][:max_elements]
        
        lines = [f"# Interactive Elements on Page ({len(elements)} total, showing {len(visible)}):"]
        
        for el in visible:
            # Build a compact attribute string
            attr_parts = []
            for key in ["id", "name", "type", "placeholder", "aria_label", "role"]:
                val = el.attributes.get(key, "")
                if val:
                    attr_parts.append(f'{key}="{val}"')
            
            # Add href but truncate long URLs
            href = el.attributes.get("href", "")
            if href:
                if len(href) > 60:
                    href = href[:57] + "..."
                attr_parts.append(f'href="{href}"')
            
            attrs = " ".join(attr_parts)
            lines.append(
                f'[{el.index}] <{el.tag} {attrs}> "{el.text}"  ({el.center_x:.0f}, {el.center_y:.0f})'
            )

        return "\n".join(lines)

    @staticmethod
    def find_by_text(elements: List[DOMElement], text: str) -> Optional[DOMElement]:
        """Find an element by its visible text (case-insensitive partial match)."""
        text_lower = text.lower()
        for el in elements:
            if text_lower in el.text.lower():
                return el
        return None

    @staticmethod
    def find_by_id(elements: List[DOMElement], element_id: str) -> Optional[DOMElement]:
        """Find an element by its HTML id attribute."""
        for el in elements:
            if el.attributes.get("id") == element_id:
                return el
        return None

    @staticmethod
    def find_by_index(elements: List[DOMElement], index: int) -> Optional[DOMElement]:
        """Find an element by its numeric index."""
        for el in elements:
            if el.index == index:
                return el
        return None

    @staticmethod
    def get_inputs(elements: List[DOMElement]) -> List[DOMElement]:
        """Get all input/textarea elements (for form filling)."""
        return [e for e in elements if e.tag in ("input", "textarea", "select")]

    @staticmethod
    def get_links(elements: List[DOMElement]) -> List[DOMElement]:
        """Get all link elements."""
        return [e for e in elements if e.tag == "a" and e.attributes.get("href")]

    @staticmethod
    def get_buttons(elements: List[DOMElement]) -> List[DOMElement]:
        """Get all button-like elements."""
        return [e for e in elements if e.tag == "button" or e.attributes.get("role") == "button"]
