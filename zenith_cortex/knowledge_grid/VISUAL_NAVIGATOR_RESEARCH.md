# 👁️ Visual Navigator Deep Research
**Research Phase Start:** 2026-02-06
**Status:** 🔄 IN PROGRESS
**Goal:** Design a Sentient-Grade Visual Navigator for the Knowledge Grid Organ

---

## 📚 Executive Summary

The VisualNavigator ("The Eyes") is a VLM-first navigation component that enables the Knowledge Grid to:
1. **See** web pages through screenshots
2. **Understand** UI elements via Vision-Language Models
3. **Ground** natural language to precise (x, y) coordinates
4. **Act** with human-like mouse movements via the Stealth Engine

This research document synthesizes findings from:
- 6 SOTA VLM Agent Models (UI-TARS, Fara, BU-30B, Holo2, gWorld, M3-Agent)
- Browser-Use library architecture
- Academic papers (arXiv)
- Code harvest from 437k+ Knowledge Grid snippets

---

## 🧠 SOTA Model Analysis

### 1. ByteDance UI-TARS-1.5-7B ⭐ TOP CANDIDATE
**Architecture:** Qwen2.5-VL based (Image-Text-to-Text)
**Key Innovations:**
- **Enhanced Perception:** Context-aware GUI understanding from large-scale screenshot datasets
- **Unified Action Modeling:** Standardized actions across platforms (Web/Desktop/Mobile)
- **System-2 Reasoning:** Deliberate reasoning before action (task decomposition, reflection, milestone recognition)
- **Iterative Training:** Reflective online traces from 100s of VMs

**Benchmarks:**
- OSWorld: 24.6 (50 steps), 22.7 (15 steps) — Beats Claude (22.0/14.9)
- AndroidWorld: 46.6 — Beats GPT-4o (34.5)
- ScreenSpotPro: SOTA grounding accuracy

**Input:** Screenshot only (no DOM)
**Output:** Thought → Action with coordinates

**GitHub:** https://github.com/bytedance/UI-TARS
**Desktop App:** https://github.com/bytedance/UI-TARS-desktop

---

### 2. Microsoft Fara-7B ⭐ TOP CANDIDATE
**Architecture:** Qwen2.5-VL-7B fine-tuned
**Key Features:**
- **7B Parameters:** Ultra-compact but competitive with larger models
- **Synthetic Training:** Multi-agent pipeline generates verified action trajectories
- **Screenshot + History:** Perceives via screenshots, maintains textual action history
- **Critical Point Detection:** Stops at sensitive actions (checkout, payment, login)

**Action Space:**
```json
{
  "action": "left_click" | "type" | "key" | "scroll" | "mouse_move" | ...,
  "coordinate": [x, y],
  "text": "...",
  "keys": ["Enter", "Tab", ...]
}
```

**Benchmarks:** SOTA within 7B class, competitive with larger models

**GitHub:** https://github.com/microsoft/fara
**Serving:** `vllm serve microsoft/Fara-7B --port 5000`

---

### 3. Browser-Use BU-30B-A3B ⭐ OPTIMIZED FOR BROWSER-USE
**Architecture:** Qwen3-VL-30B-A3B base, browser-task fine-tuned
**Key Features:**
- **Native browser-use integration:** Drop-in replacement for ChatGPT/Claude
- **Flash Mode:** Speed-optimized inference
- **vLLM compatible:** Self-host with `vllm serve browser-use/bu-30b-a3b-preview`

**Usage Pattern:**
```python
from browser_use import Agent, ChatBrowserUse
llm = ChatBrowserUse(model='browser-use/bu-30b-a3b-preview')
agent = Agent(task='Find the price of...', llm=llm, flash_mode=True)
agent.run_sync()
```

---

### 4. Hcompany Holo2-30B-A3B
**Architecture:** Qwen3-VL-30B-A3B-Thinking base
**Key Features:**
- **SOTA UI Localization:** Best-in-class element detection
- **Multi-domain:** Web, Desktop, Mobile
- **GRPO Training:** Supervised fine-tuning + Online RL

**Model Sizes:** 4B (Apache 2.0), 8B (Apache 2.0), 30B (Research-only)

---

### 5. TrillionLabs gWorld-32B (World Model)
**Architecture:** Qwen3-VL-32B
**Unique Feature:** **Predicts NEXT STATE** not just actions
**Input:** Current screenshot + Action
**Output:** Reasoning + Renderable HTML of next state

**Key Innovation:** Visual Code Rendering — Outputs HTML/CSS, rendered via Playwright (~0.3s)

**Use Case:** Action verification, rollout simulation

---

### 6. ByteDance M3-Agent-Control
**Paper:** "Seeing, Listening, Remembering, and Reasoning: A Multimodal Agent with Long-Term Memory"
**Key Feature:** Long-term memory integration for persistent agents

---

## 🎯 Core Architecture Patterns

### Pattern 1: VLM-First (Screenshot Only)
```
Screenshot → VLM → Thought + Action(x, y)
```
**Models:** UI-TARS, Fara
**Pros:** No DOM dependency, works on any UI
**Cons:** Coordinate precision varies

### Pattern 2: DOM + Screenshot Hybrid
```
Screenshot + DOM Tree → VLM → Action(selector/coords)
```
**Libraries:** Browser-Use, ByteBot
**Pros:** Precise element targeting, fallback options
**Cons:** DOM extraction overhead

### Pattern 3: Set-of-Mark (SoM) Grounding
```
Screenshot → Segmentation → Mark Overlay → VLM → Action(mark_id)
```
**Key Innovation:** Overlay numbered bounding boxes on screenshot
**Pros:** VLM references marks by ID, not coordinates
**Cons:** Extra pre-processing step

### Pattern 4: Region-Based Grounding (R-VLM)
```
Screenshot → Region Proposals → Zoomed ROIs → VLM → IoU-aware selection
```
**Pros:** Sub-pixel precision
**Cons:** Multi-step, slower

---

## 🔧 Browser-Use DOM Architecture (From Harvest)

### EnhancedDOMTreeNode
Core data structure for DOM elements with bounding boxes:
```python
from browser_use.dom.views import DOMSelectorMap, EnhancedDOMTreeNode
# Each node contains:
# - tag_name, text, attributes
# - bounding_box: (x, y, width, height)
# - backend_node_id for precise targeting
# - children: nested nodes
```

### Highlighting System (from harvest)
```python
# From python_highlights_py_323aefe9.py
ELEMENT_COLORS = {
    'button': '#FF6B6B',   # Red
    'input': '#4ECDC4',    # Teal
    'select': '#45B7D1',   # Blue
    'a': '#96CEB4',        # Green (links)
    'textarea': '#FF8C42', # Orange
    'default': '#DDA0DD',  # Purple
}

def draw_enhanced_bounding_box_with_text(draw, bbox, color, text):
    # Draws dashed bounding box with index label
    # Uses Pillow (PIL) for fast Python-based rendering
```

### ElementSelector Enum (from harvest)
```python
class ElementSelector(Enum):
    COORDINATES = "coordinates"     # (x, y)
    TEXT = "text"                   # Element with text
    ROLE = "role"                   # By role (button, link, etc)
    DESCRIPTION = "description"     # VLM description
    ACCESSIBILITY = "accessibility" # a11y selector
    CSS = "css"                     # CSS selector
    XPATH = "xpath"                 # XPath
```

---

## 🏗️ Proposed VisualNavigator Architecture

### Layers

```
┌─────────────────────────────────────────────────────────────┐
│                     VISUAL NAVIGATOR                         │
├─────────────────────────────────────────────────────────────┤
│  LAYER 4: Agentic Logic (Task Planning & Reasoning)         │
│    - Task decomposition                                      │
│    - Multi-step planning                                     │
│    - Error recovery                                          │
├─────────────────────────────────────────────────────────────┤
│  LAYER 3: VLM Grounding Engine                               │
│    - UI-TARS / Fara / BU-30B inference                      │
│    - Action prediction: Click(x,y), Type(text), Scroll(px)  │
│    - Chain-of-Thought reasoning                              │
├─────────────────────────────────────────────────────────────┤
│  LAYER 2: Visual Perception                                  │
│    - Screenshot capture (from StealthEngine/page)            │
│    - Set-of-Mark (SoM) overlay generation                   │
│    - DOM extraction (optional hybrid mode)                   │
├─────────────────────────────────────────────────────────────┤
│  LAYER 1: Action Execution                                   │
│    - Bezier-curve mouse movement (from StealthEngine)        │
│    - Human-like typing with delays                           │
│    - Scroll patterns                                         │
└─────────────────────────────────────────────────────────────┘
```

### Key Classes

```python
class VisualNavigator:
    """The Eyes of the Knowledge Grid"""
    
    def __init__(self, vlm_backend: str = "ui-tars", stealth_engine: StealthEngine):
        self.vlm = VLMGroundingEngine(backend=vlm_backend)
        self.perception = VisualPerception()
        self.executor = ActionExecutor(stealth_engine)
    
    async def navigate_by_intent(self, intent: str, page: Page) -> ActionResult:
        """Natural language navigation: 'Click the Login button'"""
        screenshot = await self.perception.capture(page)
        marked_screenshot = await self.perception.apply_som_overlay(screenshot, page)
        action = await self.vlm.predict_action(marked_screenshot, intent)
        return await self.executor.execute(action, page)

class VLMGroundingEngine:
    """Interfaces with VLM models for action prediction"""
    BACKENDS = ["ui-tars", "fara", "bu-30b", "holo2", "local-ollama"]
    
    async def predict_action(self, screenshot: bytes, task: str) -> Action:
        # Send to VLM, get structured action output
        pass

class VisualPerception:
    """Captures and processes visual input"""
    
    async def capture(self, page: Page) -> bytes:
        return await page.screenshot(type='png')
    
    async def apply_som_overlay(self, screenshot: bytes, page: Page) -> bytes:
        """Add numbered bounding boxes to interactive elements"""
        # 1. Extract DOM tree
        # 2. Get bounding boxes for interactive elements
        # 3. Draw numbered marks using Pillow
        pass
    
    async def extract_dom_tree(self, page: Page) -> List[EnhancedDOMTreeNode]:
        # JavaScript injection to extract DOM with bounding boxes
        pass

class ActionExecutor:
    """Executes actions with human-like behavior"""
    
    async def click(self, x: int, y: int, page: Page):
        # Use Bezier-curve movement from StealthEngine
        path = HumanMovement.generate_path(current_pos, (x, y))
        for px, py in path:
            await page.mouse.move(px, py)
            await asyncio.sleep(random.uniform(0.01, 0.03))
        await page.mouse.click(x, y)
    
    async def type_text(self, text: str, page: Page):
        # Human-like typing with variable delays
        for char in text:
            await page.keyboard.type(char)
            await asyncio.sleep(random.uniform(0.05, 0.15))
```

---

## 🎯 Model Selection Matrix

| Model | Size | Precision | Speed | Self-Host? | Best For |
|-------|------|-----------|-------|------------|----------|
| UI-TARS-1.5-7B | 7B | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ✅ | General GUI automation |
| Fara-7B | 7B | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ✅ | Web tasks, production |
| BU-30B-A3B | 30B | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ✅ (vLLM) | Browser-use integration |
| Holo2-30B | 30B | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ✅ | UI localization |
| gWorld-32B | 32B | N/A | ⭐⭐ | ✅ | World modeling/verification |

### **Recommendation for ZenithOS:**
1. **Primary:** UI-TARS-1.5-7B (balanced precision/speed)
2. **Production:** Fara-7B (MIT license, compact)
3. **Fallback:** BU-30B-A3B (for complex tasks)

---

## 📋 Implementation Checklist

### Phase 1: Core Perception (Priority: HIGH)
- [ ] Screenshot capture integration with StealthEngine
- [ ] DOM tree extraction via JavaScript injection
- [ ] Bounding box calculation for interactive elements
- [ ] Set-of-Mark (SoM) overlay generation

### Phase 2: VLM Integration (Priority: HIGH)
- [ ] VLM inference abstraction layer (support multiple backends)
- [ ] UI-TARS-1.5-7B local inference via vLLM/transformers
- [ ] Fara-7B integration as alternative
- [ ] Action parsing (JSON → typed Python objects)

### Phase 3: Action Execution (Priority: MEDIUM)
- [ ] Integrate with StealthEngine's Bezier movement
- [ ] Human-like typing implementation
- [ ] Scroll patterns matching human behavior
- [ ] Error recovery (click miss → retry with offset)

### Phase 4: Agentic Loop (Priority: MEDIUM)
- [ ] Task decomposition via CoT prompting
- [ ] Multi-step execution loop
- [ ] History tracking (screenshots + actions)
- [ ] Milestone recognition and progress tracking

### Phase 5: Advanced Features (Priority: LOW)
- [ ] World model integration (gWorld) for action verification
- [ ] Long-term memory (M3-Agent patterns)
- [ ] Cross-platform support (Desktop/Mobile)

---

## 🔗 Model Artifacts (Your Local Storage)

Based on user input, these models are available locally:
- `ByteDance-Seed/M3-Agent-Control`
- `browser-use/bu-30b-a3b-preview`
- `microsoft/Fara-7B`
- `ByteDance-Seed/UI-TARS-1.5-7B`
- `trillionlabs/gWorld-32B`
- `Hcompany/Holo2-30B-A3B`

---

## 📖 Key References

1. **UI-TARS Paper:** https://arxiv.org/abs/2501.12326
2. **Browser-Use Docs:** https://docs.browser-use.com
3. **Set-of-Mark Prompting:** Visual grounding via segmentation + marking
4. **R-VLM:** Region-based precise GUI grounding
5. **Fara GitHub:** https://github.com/microsoft/fara
6. **UI-TARS GitHub:** https://github.com/bytedance/UI-TARS

---

## 🚀 Next Steps

1. **Complete this research document** with additional implementation details
2. **Design the API contract** for VisualNavigator
3. **Create the file structure** for the new component
4. **Implement Phase 1** (Core Perception)
5. **Validate with a simple end-to-end test**

---

*Document Version: 1.0 | Last Updated: 2026-02-06*
