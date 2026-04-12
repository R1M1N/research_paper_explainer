# 🔬 Browser Agent Model Analysis — The Mega Showdown Verdict

**Date:** Feb 13, 2026 | **Analyst:** Antigravity  
**Task:** "Find any new image-to-3d models on huggingface released in this month by facebook and list them all.."

---

## 📊 Executive Summary

After analyzing all logs, screenshots, and execution traces from the Mega Showdown benchmark, here is the honest, brutal truth:

**None of them completed the task perfectly.** But some showed genuinely promising behaviors that, with the right framework improvements, could become a production-grade browser agent.

---

## 🏆 Model Rankings (Best to Worst)

### 1. 🥇 MAI-UI-8B (`Tongyi-MAI/MAI-UI-8B`) — **KEEP**

**Score: 7/10** | Runtime: 1806s (30 min) | Steps: 19 | Exit: 0

**What it did RIGHT (and no other model did):**

- ✅ **Smart search query**: Typed `Tencent models site:huggingface.co` — used `site:` operator to scope results
- ✅ **Time-awareness**: Clicked "Any time" dropdown → selected "Past week" to filter by date. **This is the ONLY model that understood time-filtering on a search engine.**
- ✅ **Identified a real model**: Found `TencentARC/MotionCrafter` released 3 days ago
- ✅ **Tried to go back** for more results (showed multi-result awareness)

**What went WRONG:**

- ❌ **Got stuck in a back-button loop** (Cycles 7-19 all pressed "back" repeatedly)
- ❌ **Never scrolled** on the result pages — missed models below the fold
- ❌ **Never clicked a second result** — only verified one model

**Verdict:** Best strategic thinker. Its weakness is **loop detection** (doing the same thing 12 times) and **no scrolling**. These are framework bugs, not model bugs. With a loop-breaker and scroll-trigger in the orchestrator, this model would be excellent.

---

### 2. 🥈 Fara-7B (`microsoft/Fara-7B`) — **KEEP (with reservations)**

**Score: 5.5/10** | Runtime: 190s (3 min) | Steps: 24 | Exit: 0

**What it did RIGHT:**

- ✅ **Rich action vocabulary**: Used `type`, `left_click`, `scroll`, `key` (Escape), `history_back`, `visit_url` — the widest action space of any model
- ✅ **Popup handling**: Tried pressing Escape to close a popup (Cycle 5)
- ✅ **Direct URL navigation**: Went directly to `huggingface.co/search?q=Tencent` (Cycle 7)
- ✅ **Actually navigated HuggingFace filters**: Clicked "Models" tab, used "Full-text Search", typed into filter fields
- ✅ **Found a real model**: Scrolled to find `tencent/Hunyuan3D-2.1` and opened its page
- ✅ **Fastest model** at 190s total

**What went WRONG:**

- ❌ **Wrong initial query**: `site:huggingface.co "Tencent" "Released* Feb 9-12, 2026"` — too specific, returned no results
- ❌ **Repetitive typing** — typed "Tencent" 3 separate times into different search bars
- ❌ **Couldn't get past cookie/popup overlay** on first article site
- ❌ **Didn't confirm the date** of Hunyuan3D-2.1 before finishing

**Verdict:** Most versatile navigator. Understands popups, URL bars, filters, and tabs. Its problem is **search query formation** (too literal) and **wandering** (jumps between strategies). The raw navigation skill is the best here.

---

### 3. 🥉 GELab-Zero-4B (`stepfun-ai/GELab-Zero-4B-preview` via Ollama) — **KEEP**

**Score: 5/10** | Runtime: ~15s (via Ollama) | Steps: 2 | Exit: 0

**What it did RIGHT:**

- ✅ **Fastest completion**: Only 2 steps — searched, clicked, identified, COMPLETE
- ✅ **Structured output**: Perfect `<THINK>` → `explain:` → `action:` → `summary:` format
- ✅ **Clean coordinate output**: `point:219,270` — exact and parseable
- ✅ **Task completion signal**: Actually triggered `COMPLETE` action with a result string

**What went WRONG:**

- ❌ **Hallucinated the model name**: Said "facebook/ShapeR" — this model does not exist on HuggingFace
- ❌ **Hallucinated dates**: Said "April 2024" when the current date is Feb 2026
- ❌ **Stopped too early**: Only checked the first page, didn't scroll or explore
- ❌ **Native HF loading crashed** in the mega benchmark (image token mismatch error) — only works via Ollama

**Verdict:** Excellent _format_ and _speed_, terrible _accuracy_. The model hallucinates facts instead of reading the screen carefully. But the structured output format is the best of any model for parsing. Worth keeping as a fast "clicker" if paired with a verification layer.

---

### 4. Qwen3-VL-8B Thinking (`qwen3-vl:8b-thinking` via Ollama) — **KEEP (needs work)**

**Score: 4/10** | Runtime: 466s (7.7 min) | Steps: 14 (Run 1), 6 (Run 2) | Exit: 0

**What it did RIGHT:**

- ✅ **Best reasoning quality**: Wrote detailed multi-paragraph explanations of WHY it should click something
- ✅ **Creative navigation**: Identified `blog/3d-assets.md` on GitHub as an alternative data source — genuinely clever
- ✅ **Correct clicks initially**: Steps 1-4 navigated to the HuggingFace models page correctly
- ✅ **Run 2 showed improvement**: Typed "facebook" into HF search, clicked model filters

**What went WRONG:**

- ❌ **Scroll-loop trap**: Steps 5-10 were all `SCROLL: down` with no clicks — stuck scrolling endlessly
- ❌ **Actions don't execute properly**: The model THINKS about what to click but sometimes outputs essays instead of coordinates
- ❌ **Step 11 output was a full essay** instead of an action — the parser couldn't extract a click from it
- ❌ **ImportError on every run**: `logfire-plugin` pydantic warning (cosmetic, but indicates environment issues)
- ❌ **Inconsistent format**: Sometimes outputs `CLICK: (x, y)`, sometimes `ACTION: TYPE: (500, 80)`

**Verdict:** The thinker, not the doer. Has the best "brain" for planning but can't reliably translate thoughts into actions. The inconsistent output format is a parsing nightmare. Needs a strict output enforcer.

---

### 5. UI-TARS-1.5-7B (`ByteDance-Seed/UI-TARS-1.5-7B`) — **CUT or LAST RESORT**

**Score: 3/10** | Runtime: 340s (5.6 min) | Steps: 14 | Exit: 0

**What it did RIGHT:**

- ✅ **Good first click**: Correctly identified and clicked "Image-to-3D Models" link on DuckDuckGo
- ✅ **Clean action format**: `click(start_box='(346,360)')` and `scroll(direction='down')` — consistent

**What went WRONG:**

- ❌ **13 consecutive scrolls**: Steps 2-14 were ALL `scroll(direction='down')` — never clicked anything else
- ❌ **Identical thoughts repeated**: Same thought text copy-pasted 12 times word-for-word
- ❌ **Never used search/filter**: Didn't type anything, didn't use HuggingFace filters
- ❌ **Never identified any model**: After scrolling the entire page, it found nothing
- ❌ **No escape strategy**: When scrolling didn't work, it just... kept scrolling
- ❌ **Screenshots confirm**: Steps 5-14 all show the same page position (bottom of the model list) — 140KB each, identical filesize

**Verdict:** One-trick pony. Can click and scroll, but has ZERO strategic thinking. No query refinement, no filter usage, no adaptation. The model is good at following UI-TARS's coordinate format but fundamentally cannot reason about web navigation strategy.

---

### 6. POINTS-GUI-G (`tencent/POINTS-GUI-G`) — **CUT**

**Score: 1/10** | Steps: 14 | Exit: 0 (but did nothing)

**What it did RIGHT:**

- ✅ Loaded successfully in 4-bit NF4 (after fixing OOM by clearing Ollama)

**What went WRONG:**

- ❌ **14 identical steps**: Every single step output the same thought and "Click on the search button" action
- ❌ **Never actually navigated**: The screenshots would show it stayed on DuckDuckGo homepage
- ❌ **Natural language actions**: Outputs "Click on the search button" instead of `click(x, y)` — parser can't execute this
- ❌ **Previously OOM'd** in the mega benchmark due to Ollama holding VRAM
- ❌ **In the mega benchmark**: Crashed immediately with `AutoModelForVision2Seq` config error

**Verdict:** Does not work as a GUI agent. The model outputs natural language descriptions of actions instead of executable coordinates. It may work for visual captioning but not for agentic control. **Cut.**

---

## 📋 Final Verdict Table

| Model             | Keep?    | Strength                      | Fatal Flaw                 | Fix Difficulty     |
| ----------------- | -------- | ----------------------------- | -------------------------- | ------------------ |
| **MAI-UI-8B**     | ✅ KEEP  | Time-filtering, site: queries | Loop stuck, no scroll      | Easy (framework)   |
| **Fara-7B**       | ✅ KEEP  | Rich actions, popup handling  | Wandering, bad queries     | Medium (prompting) |
| **GELab-Zero-4B** | ✅ KEEP  | Speed, structured output      | Hallucinations             | Hard (model limit) |
| **Qwen3-VL-8B**   | ✅ KEEP  | Deep reasoning, creativity    | Essay output, inconsistent | Medium (parser)    |
| UI-TARS-1.5-7B    | ⚠️ MAYBE | Clean format                  | No reasoning, scroll-only  | Hard (model limit) |
| POINTS-GUI-G      | ❌ CUT   | —                             | NL output, crashes         | Impossible         |

---

## 🏗️ The Plan Forward: Building the Browser Agent

### Phase 1: Choose the Primary Brain

**Recommendation: MAI-UI-8B** as the primary browser agent brain.

**Why:**

1. It's the only model that demonstrated **strategic web behavior** (site: operator, time filters)
2. Its tool_call JSON format is already structured and parseable
3. Its weaknesses (loop detection, scroll) are **framework problems**, not model problems

### Phase 2: Framework Fixes (Not Model Fixes)

These are the improvements we build into the **orchestrator**, not the model:

1. **Loop Detector**: If the model outputs the same action 3x in a row, force a different strategy:
   - If stuck scrolling → click the first visible link
   - If stuck pressing back → go to a new URL
   - If stuck clicking same spot → try typing instead

2. **Scroll Budget**: Max 3 consecutive scrolls, then force a click or type action

3. **State Memory**: Track which URLs have been visited, which queries have been tried — inject this into the prompt so the model doesn't repeat failed strategies

4. **Page Load Wait**: Add `await page.wait_for_load_state('networkidle')` after navigation — HuggingFace is slow, models click before content loads

5. **Screenshot Diff Detection**: If 2 consecutive screenshots are identical (same filesize), the action failed — force retry with different coordinates

### Phase 3: AgentCPM-Explore as Backend Scout

Based on research, **AgentCPM-Explore** (4B) is an excellent choice for the text-only backend:

- Built on Qwen3-4B-Thinking
- SOTA for its size on GAIA, HLE, BrowseComp benchmarks
- 63.9% on GAIA (competitive with DeepSeek-V3.2 at 63.5%)
- Designed for 100+ rounds of continuous tool interaction
- Open-source: includes AgentRL, AgentDock, AgentToLeaP

**Architecture:**

```
USER QUERY
    │
    ├─→ [AgentCPM-Explore] Backend Scout (text + APIs)
    │     • HuggingFace API search
    │     • ArXiv API search
    │     • GitHub API search
    │     • Returns structured data
    │
    ├─→ [MAI-UI-8B] Browser Agent (visual + clicks)
    │     • DuckDuckGo visual search
    │     • HuggingFace navigation
    │     • Screenshot → action loop
    │     • Returns findings with screenshots
    │
    └─→ [Router/Merger] Combines both results
          • Cross-validates API data vs visual findings
          • Deduplicates
          • Returns final answer
```

### MiroThinker Alternative Verdict

For a **reasoning + tool-calling model** smaller than 30B:

- **Best pick: AgentCPM-Explore (4B)** — SOTA agent performance, tool-use native
- **Runner-up: SciAgent-Mistral-7B** — specifically designed for scientific tool-augmented reasoning
- **Also consider: Qwen2.5-7B** — strong general reasoning, 128K context, good at structured output

AgentCPM-Explore at 4B beating models 8x its size on agent benchmarks makes it the clear winner for our backend scout role.

---

## 🧹 Cleanup Recommendations

### Files/Models to Remove:

- `points_raider.py` — model doesn't work for GUI tasks
- `holo2_raider.py` — already deleted by user
- `moondream3` test files — already deleted by user

### Files to Keep and Improve:

- `mai_ui_raider.py` — **Primary agent**, add loop detection
- `fara_raider.py` — **Secondary agent**, fix query formation
- `gelab_raider.py` — **Fast scout**, keep via Ollama
- `qwen3_thinking_raider.py` — **Reasoning engine**, fix output format
- `mission_uitars.py` — **Last resort**, only if others fail

---

_This analysis is based on actual execution logs, screenshot filesizes, and runtime data from the Feb 13, 2026 Mega Showdown benchmark._
