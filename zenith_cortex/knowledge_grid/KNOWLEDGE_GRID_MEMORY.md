# 🕸️ KNOWLEDGE_GRID_MEMORY (The Bridge)
**Date:** 2026-02-06
**Project:** ZenithOS Knowledge Grid (Crawler)
**Status:** **Phase 1 Complete - Stealth Layer Synthesized**

---

## 1. Current State (The Anchor)
*   **Core Engine:** `HybridScraper` orchestrating Playwright, Scrapling, Crawlee, and Firecrawl.
*   **Navigation:** BFS (Breadth-First Search) crawler with recursion depth and exclusion patterns.
*   **Capabilities:**
    - ✅ **UPGRADED: Multi-Layer Stealth (StealthEngine)** - See Section 5.
    - Metadata extraction (JSON-LD, OpenGraph).
    - Media extraction (Image/Video/Audio).
    - RAG Ready: Integrated with VectorStore (ChromaDB) and TextChunker.

---

## 2. Gap Status Matrix
| Feature | Status | Details |
|---|---|---|
| **Evasion / Stealth** | ✅ **CLOSED** | `StealthEngine` synthesized from 22k+ evasion snippets. Dual-backend (Playwright/Malenia + Selenium/UC). |
| **Navigation (VLM)** | 🔴 **OPEN** | CSS/XPath still primary. Need **VisualNavigator** to map OCR bboxes to `page.mouse.click(x, y)`. |
| **Auth/Captcha** | 🟡 **PARTIAL** | Basic session handling. Need to fuse top 20 captcha solver patterns from harvested auth snippets. |
| **Search** | 🟡 **PARTIAL** | SearXNG wrapper functional. Need raw browser-driven organic discovery. |
| **Logic (Agentic)** | 🔴 **OPEN** | Still scripted BFS. Need Cortex Kernel integration for self-correcting paths. |

---

## 3. The Harvest Roster (Mission-Critical Clusters)
From the **1.2M nodes** archived in `zenith_cortex/knowledge_grid/raw_harvest/`, these are the clusters to fuse next:

| Category | Snippets | Priority | Target Capability |
|---|---|---|---|
| **Auth** | 269,422 | HIGH | Captcha Evasion, Dynamic Login, 2FA Recovery |
| **Navigation** | 89,359 | **CRITICAL** | Visual Coordinate Clickers, Infinite Scroll Simulators |
| **Evasion** | 22,319 | ✅ DONE | Header Spoofing, Browser Fingerprinting, Human Mimicry |
| **Extraction** | 127,890 | MEDIUM | Shadow DOM, Lazy-Load Triggers, Structured Data |
| **Networking** | 95,203 | LOW | Proxy Rotation, Request Throttling |

---

## 4. Synthesis Goal (Master Crawler Vision)
Build the `ZenithCrawler` class which:
1.  Takes a screenshot.
2.  Identifies clickable element coordinates via **Viseon (Visual Cortex)**.
3.  Uses **Knowledge Grid** logic (StealthEngine) to execute the click/interaction.
4.  Uses **Cortex Kernel** logic to evaluate if the goal was met.

---

## 5. Synthesis Log

### 🏆 SYNTHESIS #1: StealthEngine (The Ghost)
**Date:** 2026-02-06
**Source Snippets:**
- `chromium_py_73411fb5.py` → Malenia stealth patches, async scrolling, Playwright context building.
- `browser_py_b3b30d3d.py` → `selenium_stealth` patterns, fingerprint spoofing (WebGL, Vendor), human scroll/move.

**Output File:** `/home/siya/Documents/native/linux/projects/crawler/crawler_ai/scraper/core/scrapling_wrapper.py`

**Features Implemented:**
- ✅ `StealthProfile` dataclass for dynamic fingerprint rotation.
- ✅ `scrape_playwright()` with Malenia patches and lazy-load scrolling.
- ✅ `scrape_selenium()` with undetected_chromedriver and `selenium_stealth`.
- ✅ Unified `scrape()` method with automatic backend fallback (Playwright → Selenium).
- ✅ Human-like interaction patterns (random scroll, occasional scroll-up).
- ✅ Backwards-compatible `ScraplingWrapper` alias.

---

## 6. Next Synthesis Targets

### 🎯 NEXT: VisualNavigator (The Eyes)
**Goal:** Create `VisualNavigator` class that:
1. Takes a screenshot from StealthEngine's page.
2. Calls OCR processor to get bounding boxes with text labels.
3. Exposes `click_by_text("Login")` → translates to `page.mouse.click(center_x, center_y)`.

**Source Snippets to Mine:**
- `ocr_processor.py` (lines 320-432) → Layout extraction with bboxes.
- `enhanced_extraction.py` → `scroll_and_load` patterns.

### 🎯 NEXT: AuthRecovery (The Lockpick)
**Goal:** Fuse the top 20 auth patterns for automated CAPTCHA solving and 2FA bypass.

**Source Snippets to Mine:**
- `zenith_cortex/knowledge_grid/raw_harvest/auth/` (269k snippets)
