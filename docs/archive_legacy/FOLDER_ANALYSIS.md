# 🗂️ Folder Analysis — What's Useful for Our Browser Agent

**Date:** Feb 13, 2026

---

## 🏆 TIER 1: STEAL FROM THESE (Directly Useful)

---

### 1. 🥇 `browser-use/` — **THE GOLD MINE**

**What it is:** The most mature open-source browser agent framework. 50K+ stars, full Playwright integration, DOM extraction, action handling, LLM routing.

**What we can steal:**
| Component | File/Module | What it solves for us |
|-----------|------------|----------------------|
| **DOM Parser** | `browser_use/dom/` (13 files) | Extracts clickable elements as indexed items — no more guessing coordinates! Models can say "click element #5" instead of `click(342, 198)` |
| **Action Controller** | `browser_use/controller/` | Standardized action execution — click, type, scroll, navigate, wait, extract_text. Already handles retries and error states |
| **Agent Loop** | `browser_use/agent/` (19 files) | Full agent loop with history, screenshot management, action parsing, and **loop detection** (exactly what our models failed at!) |
| **Screenshot Management** | `browser_use/screenshots/` | Smart screenshot handling — resizing, diff detection, annotation |
| **LLM Integration** | `browser_use/llm/` (51 files!) | Supports Ollama, HuggingFace, OpenAI, Anthropic — we can plug our local models directly |
| **CLI** | `browser_use/skill_cli/` | Persistent browser sessions from command line — `browser-use open`, `browser-use click 5`, `browser-use state` |
| **Custom Tools** | `browser_use/tools/` | Extensible tool system via `@tools.action()` decorator |

**Key insight:** browser-use uses **DOM element indexing** (not raw coordinates) as the primary action interface. This eliminates the coordinate hallucination problem we saw with GELab and POINTS. Instead of "click at (342, 198)", the model says "click element index 5". This is **much more reliable** for small models.

**Verdict:** ✅ **KEEP. This is our foundation framework.** Adapt our VLM models as LLM backends within browser-use's agent loop.

---

### 2. 🥈 `nanobrowser/` — **THE MULTI-AGENT ARCHITECTURE**

**What it is:** Chrome extension-based browser agent with a **Planner + Navigator** multi-agent architecture. Supports Ollama local models.

**What we can steal:**
| Component | What it solves |
|-----------|---------------|
| **Planner → Navigator split** | Planner reasons about WHAT to do, Navigator handles HOW. This is the exact "Router" architecture we discussed! |
| **Self-correction** | The Planner detects when Navigator gets stuck and re-instructs. This solves our MAI-UI back-button loop! |
| **LLM routing** | Different models for different agents — e.g., strong model for Planner, cheap model for Navigator |
| **Conversation History** | Tracks past interactions for context |

**Key insight:** Their recommended setup is **Claude Sonnet (Planner) + Claude Haiku (Navigator)** — we can replicate with **Qwen3-VL (Planner/Thinker) + MAI-UI (Navigator/Doer)**. This perfectly matches our benchmark findings where Qwen3 thinks well but can't act, and MAI-UI acts well but can't think.

**Verdict:** ✅ **KEEP. Steal the Planner/Navigator architecture pattern.**

---

### 3. 🥉 `magentic-ui/` — **THE HUMAN-IN-THE-LOOP FRAMEWORK**

**What it is:** Microsoft's research prototype. Built on AutoGen. Most mature HITL (human-in-the-loop) browser agent.

**What we can steal:**
| Component | What it solves |
|-----------|---------------|
| **Co-Planning** | Agent proposes plan, human approves/modifies before execution |
| **Action Guards** | Sensitive actions (login, purchase) require explicit approval |
| **Plan Gallery** | Saves successful plans and retrieves them for similar future tasks |
| **Fara-7B integration** | Already has a working Fara-7B setup with vLLM — we can use their config directly |
| **Parallel task execution** | Run multiple research tasks simultaneously |
| **MCP Agent integration** | Each specialized agent gets MCP server tools (e.g., AirBnB MCP for booking) |

**Key insight:** Magentic-UI's **Plan Learning** (saving/retrieving past successful plans) is exactly what we need. If the agent successfully finds models on HuggingFace once, it saves that plan and reuses it next time. This eliminates the wandering behavior we saw in Fara.

**Verdict:** ✅ **KEEP. Steal Plan Learning and Action Guards.**

---

### 4. `surfer-h-cli/` — **THE HOLO MODELS + VALIDATOR**

**What it is:** H Company's CLI for running their Holo VLM models as browser agents. Has Policy + Localizer + Validator architecture.

**What we can steal:**
| Component | What it solves |
|-----------|---------------|
| **Policy → Localizer → Validator** 3-stage pipeline | Policy decides action, Localizer finds the element, Validator checks if it worked. This prevents our models from clicking wrong elements! |
| **Separate models per stage** | Different model for navigation vs. localization vs. validation |
| **vLLM serving** | Shows how to serve Holo models via vLLM locally |
| **Temperature tuning** | Navigation uses temp=0.7, localization uses temp=0.0 — smart! |

**Key insight:** The **Validator** concept is crucial. After every action, a separate model checks "did the action succeed?" If our MAI-UI clicks something and nothing changes (back-button loop), the Validator catches that immediately and triggers a different strategy.

**Verdict:** ✅ **KEEP. Steal the Validator concept and temperature-per-stage pattern.**

---

### 5. `deep-research/` — **THE ITERATIVE RESEARCH LOOP**

**What it is:** <500 LoC implementation of iterative deep research. Uses breadth+depth parameters to recursively explore topics.

**What we can steal:**
| Component | What it solves |
|-----------|---------------|
| **Breadth × Depth search** | Generates N search queries (breadth), then for each result generates follow-up queries (depth) |
| **Learnings accumulation** | Each iteration produces "learnings" that feed into the next iteration's context |
| **Report generation** | Compiles all findings into structured markdown |
| **Concurrent processing** | Parallel search execution |

**Key insight:** This is the perfect backend for AgentCPM-Explore! The deep-research loop handles the WHAT (generate queries → process results → go deeper), and AgentCPM-Explore handles the HOW (tool calling, web scraping, API access). Together they form the BACKEND brain while our VLM models handle the VISUAL browser tasks.

**Verdict:** ✅ **KEEP. Use as the backbone for our text-based research agent.**

---

## 🏅 TIER 2: USEFUL PATTERNS (Study & Borrow Ideas)

---

### 6. `Agent-S/` — **SOTA Computer-Use Benchmarks**

**What it is:** Simular AI's agent framework. **First to surpass human performance on OSWorld (72.6%)**. ICLR 2025 Best Paper Award.

**What we can learn:**

- Their S3 paper describes how they beat humans at computer use tasks
- Behavior Best-of-N: Running multiple rollouts and picking the best outcome — if we have compute budget, run MAI-UI 3 times and pick the best result
- Zero-shot generalization across platforms (Windows, Android, Web)

**Verdict:** ✅ **KEEP for reference. Read their paper for techniques but don't need the code directly.**

---

### 7. `AIOS/` — **Agent Operating System**

**What it is:** AI Agent OS that manages LLM scheduling, context switching, memory, storage, and tool management for multiple agents.

**What we can learn:**

- **LiteCUA**: "Computer as MCP Server" — turns computer interaction into an MCP tool. This means our browser could be an MCP server that any text-based agent (including AgentCPM-Explore) can call!
- **A-MEM**: Agentic memory system for LLM agents — better than simple context windows
- Multi-agent scheduling and resource allocation

**Verdict:** ⚠️ **KEEP for A-MEM and LiteCUA concepts. Heavy framework though — borrow patterns, don't adopt wholesale.**

---

### 8. `gpt-researcher/` — **Multi-Agent Research System**

**What it is:** Comprehensive research assistant with multi-agent architecture, web scraping, and report generation. 110+ files in core logic.

**What we can learn:**

- **Multi-agent research pipeline** with specialized agents
- **MCP server integration** — can be called by other agents
- **Evaluation framework** (16 eval files)
- Frontend + Backend split

**Verdict:** ⚠️ **KEEP for reference patterns. Too heavy/opinionated to use directly.**

---

### 9. `RD-Agent/` — **R&D Automation Framework by Microsoft**

**What it is:** Automated R&D for data science. #1 on MLE-bench. NeurIPS 2025 accepted.

**What we can learn:**

- **Research → Development loop**: Propose hypothesis → Implement → Test → Learn → Iterate
- R(o3) + D(GPT-4.1) split — different models for research vs. development (mirrors our Planner/Navigator split)
- Self-improving agent capabilities

**Verdict:** ⚠️ **KEEP for the R→D methodology. Not directly applicable to browser agents but the loop pattern is gold.**

---

### 10. `khoj/` — **Personal AI with Deep Research Mode**

**What it is:** Self-hostable AI second brain. Chat with LLMs, search docs, `/research` mode.

**What we can learn:**

- `/research` command pattern for triggering deep research
- Agent creation with custom knowledge bases, persona, tools
- Semantic search over personal documents
- Smart notifications and newsletters

**Verdict:** ⚠️ **Nice to have for the RPE project specifically but not for browser agent core.**

---

## 🗑️ TIER 3: NOT USEFUL FOR BROWSER AGENT (Can Delete)

| Folder                               | What it is                                               | Why not useful                                                                   |
| ------------------------------------ | -------------------------------------------------------- | -------------------------------------------------------------------------------- |
| `AIPex/`                             | Chrome extension for tab management + browser automation | TypeScript-only, no Python, uses Accessibility Tree not vision, closed-ecosystem |
| `bytebot/`                           | Desktop agent in Docker VM (Ubuntu + XFCE)               | Desktop agent, not browser agent. NestJS/TypeScript. Requires cloud API keys     |
| `browserable/`                       | Docker-heavy browser automation (MongoDB, Redis, MinIO)  | Way too heavy. Requires remote browser provider subscriptions. JS-based          |
| `midscene/`                          | UI testing framework (Puppeteer/Playwright + VL models)  | Testing tool, not agent. TypeScript/JS. More for QA automation than research     |
| `continuous-thought-machines/`       | Research paper implementation (PyTorch)                  | Academic research on continuous thought — interesting but not applicable         |
| `DroPE/`                             | Training position embeddings for long-context            | Model training research — not applicable to agent building                       |
| `ShinkaEvolve/`                      | Evolutionary algorithm framework                         | Meta-optimization framework — too abstract for our needs                         |
| `AI-Scientist/` & `AI-Scientist-v2/` | Automated scientific paper writing                       | Paper writing, not browser navigation                                            |
| `Step3-VL-10B/`                      | VL model checkpoint                                      | Just model weights, no agent framework                                           |
| `hichunk_repo/`                      | Document chunking library                                | Text processing utility, not related                                             |

---

## 🧠 HOW AGENTCPM-EXPLORE HELPS (The Non-Vision Question)

Great question — AgentCPM-Explore is **NOT** a vision model, so how does it help? Here's the architecture:

### The Problem with Vision-Only Agents

Our VLM models (MAI-UI, Fara, GELab) navigate **visually** — they look at screenshots and click. This is:

- **Slow**: Screenshot → process → generate → execute per step (3-5 seconds each)
- **Error-prone**: Coordinate guessing, scroll loops, can't read small text
- **Blind to APIs**: Can't call HuggingFace API, ArXiv API, etc. directly

### What AgentCPM-Explore Does Instead

AgentCPM-Explore (4B, Qwen3-based) is a **text-based tool-calling agent**. It doesn't look at screens — it calls APIs:

```
USER: "Find new image-to-3D models on HuggingFace by Facebook this month"

[AgentCPM-Explore thinks]:
1. Call HuggingFace API: GET /api/models?search=image-to-3d&author=facebook&sort=lastModified
2. Parse JSON response → extract model names, dates, descriptions
3. Filter by date → February 2026
4. Call each model's API endpoint for metadata
5. Compile results: ["facebook/ShapeR-v2", "facebook/InstantMesh-2.0"]

RESULT: Structured list with names, dates, links, descriptions
```

**Time: 2-5 seconds total.** No screenshots, no coordinates, no scrolling.

### The Combined Architecture

```
USER QUERY: "Find Facebook image-to-3D models from this month"
    │
    ├─→ [AgentCPM-Explore] TEXT SCOUT (fast, precise)
    │     Tool 1: HuggingFace API → GET /api/models?author=facebook&...
    │     Tool 2: ArXiv API → search for related papers
    │     Tool 3: GitHub API → check associated repos
    │     ➜ Returns: Structured JSON of models found
    │     ⏱️ ~5 seconds
    │
    ├─→ [MAI-UI / Fara] VISUAL VERIFIER (if needed)
    │     • Opens each model page found by Explore
    │     • Takes screenshots as visual proof
    │     • Verifies the model exists and date is correct
    │     • Checks for things APIs can't see (demo images, model cards)
    │     ⏱️ ~30 seconds per model
    │
    └─→ [MERGER / Reporter]
          • Cross-validates API data vs visual findings
          • Generates final report with screenshots
          • Confidence scoring (API found it + Visual confirmed it = HIGH confidence)
```

### When to Use Each

| Scenario                         | Use AgentCPM-Explore       | Use VLM Browser Agent       |
| -------------------------------- | -------------------------- | --------------------------- |
| Search for models on HuggingFace | ✅ API call, instant       | ❌ Slow, error-prone        |
| Read a HuggingFace model card    | ❌ No visual understanding | ✅ Can see images, diagrams |
| Search ArXiv papers              | ✅ ArXiv API, structured   | ❌ Slow scrolling           |
| Fill out a form or login         | ❌ Can't see UI elements   | ✅ Visual interaction       |
| Compare 20 models at once        | ✅ Parallel API calls      | ❌ Would take 30 minutes    |
| Navigate a non-API website       | ❌ No vision capability    | ✅ Visual navigation        |
| Price comparison across sites    | ❌ Needs visual scraping   | ✅ Can read any website     |

### The Key Advantage of This Split

- **95% of our research tasks** (finding models, papers, repos) can be done via APIs in seconds
- **5% of tasks** (verifying, visualizing, interacting with login-gated sites) need visual agents
- AgentCPM-Explore handles the 95% and hands off the 5% to the browser agent
- This means the browser agent only activates when actually necessary — saving time and VRAM

---

## 🎯 FINAL RECOMMENDATION: What to Keep

### Must Keep (Active Development):

1. **`browser-use/`** — Foundation framework. Use its DOM parser, agent loop, and action controller
2. **`deep-research/`** — Backend research loop for AgentCPM-Explore
3. **`nanobrowser/`** — Study the Planner/Navigator multi-agent pattern
4. **`magentic-ui/`** — Steal Plan Learning, Action Guards, Fara-7B config
5. **`surfer-h-cli/`** — Study the Policy/Localizer/Validator 3-stage pipeline

### Keep for Reference:

6. **`Agent-S/`** — Read their ICLR paper for techniques
7. **`AIOS/`** — A-MEM and LiteCUA concepts
8. **`gpt-researcher/`** — Multi-agent research patterns
9. **`RD-Agent/`** — R→D loop methodology
10. **`khoj/`** — Personal AI patterns for RPE project

### Can Delete (Not Useful for Browser Agent):

- `AIPex/`, `bytebot/`, `browserable/`, `midscene/`
- `continuous-thought-machines/`, `DroPE/`, `ShinkaEvolve/`
- `AI-Scientist/`, `AI-Scientist-v2/`, `Step3-VL-10B/`
- `hichunk_repo/`

### Model Folders (Already cleared by user):

- `gelab-zero/`, `gelab-zero-4b-preview/`
- `fara/`, `UI-TARS/`, `UI-TARS-desktop/`
- `MAI-UI/`, `WePOINTS/`

---

_This analysis covers all 30+ folders in the research_paper_explainer directory and their relevance to building the browser agent._
