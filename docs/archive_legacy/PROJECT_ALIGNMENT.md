# ZenithOS Project Alignment & Truth Table

> "Mapping the User's Vision to Reality"

Based on the detailed download provided in Step 1248, this document establishes the "Base Truth" for every component in the ZenithOS ecosystem.

## 1. The Core System (The Self)

| Project | User's Description | Status | Zenith Role | Action Plan |
| :--- | :--- | :--- | :--- | :--- |
| **`zenithOS`** | The container for everything. A custom AI-OS, potential Android version later. "Tony Stark's glasses." | **Architecture** | **The Shell.** The master process that launches and orchestrates all other daemons. | Build `zenith_kernel.py` here. |
| **`s.i.y.a`** | The Brain. Should actively learn, manage resources, and be "human-like" in reasoning. | **Concept / Beta** | **The Intelligence.** The LLM/Agentic Core that makes decisions. | Connect to `cortex_db` (Memory) and `crawler` (Learning). |
| **`terminal`** | Integration where Siya runs in the terminal. | **Prototype** | **CLI Interface.** A mode for `s.i.y.a` to interact via command line. | Refine into a `zenith-cli` tool. |
| **`phone_assistant`** | "Personaplex." Answers calls. | **Future** | **Voice Agent.** | Low priority until basic OS is stable. |

## 2. The Senses (Inputs)

| Project | User's Description | Status | Zenith Role | Action Plan |
| :--- | :--- | :--- | :--- | :--- |
| **`viseon`** | The Vision. Detect, segment, caption, keypoint. "Human Eye." | **Partial** | **Visual Cortex.** Service that consumes camera/screen feeds and outputs semantic data. | **PRIORITY.** Enhance with `glsl`/`cu` skills harvested. |
| **`talkie`** | ASR to LLM to TTS. "Jarvis" voice link. | **Functional** | **Audio Cortex.** Bidirectional voice stream. | Optimize latency. Keep as-is for now. |
| **`crawler`** | Web crawler/search. Fetches real-time info. | **Untested** | **Digital Sense.** The "Eyes on the Web." | Integrate with `s.i.y.a` for "Active Learning." |
| **`reconstruct`** | 3D Hologram Engine. Point clouds work, meshes need work. | **Partial** | **Spatial Cortex.** 3D understanding of the world. | Utilize the gathered `cuda` skills to fix mesh generation. |

## 3. The Actuators (Outputs/Action)

| Project | User's Description | Status | Zenith Role | Action Plan |
| :--- | :--- | :--- | :--- | :--- |
| **`tradesant`** | Trading Agent (Crypto/Stocks). Needs replacement with better Time-Series models. | **Reworking** | **Resource Generator.** Autonomous finance. | **PRIORITY.** Connect to new OS-level data feeds. |
| **`sf-cycle`** | Software Cycle (Plan, Design, Code, Test, Deploy). "LLM as Judge." | **Untested** | **Engineering Arm.** The self-coding capability. | This becomes the "Sentinel Mode" logic. |
| **`pentesting-agent`** | Offensive Security. "Attack anything." | **Concept** | **Immune System (Active).** | Low priority. |
| **`nexus-guard`** | Defensive Security. Federated learning, blockchain. | **Concept** | **Immune System (Passive).** | Low priority. |
| **`drone`** | Control drones. "Edith." | **Future** | **Physical Actuator.** | Future hardware link. |

## 4. The Knowledge Base (Memory)

| Project | User's Description | Status | Zenith Role | Action Plan |
| :--- | :--- | :--- | :--- | :--- |
| **`downloaded-projects`** | "We want to check what folders have features." | **Harvested** | **Raw Skill Data.** The primary source of the Vector DB. | **DONE.** Indexed 600k+ files. |
| **`hf-paper-download`** | Downloads papers. "Waste of time" training Qwen. | **Deprecated** | **Legacy Data.** | **DELETE.** Replace with RAG over live web search. |
| **`research_paper_explainer`** | Explains papers to a 6-year-old. | **Untested** | **Teacher Module.** | Integrate into `s.i.y.a`'s learning loop. |

## 5. Deprecated / Cleanup Projects
*   `conversational-sam3` -> **DELETE** (Feature belongs in `viseon`).
*   `sam3` -> **DELETE** (Useless).
*   `sam23d` -> **DELETE** (Empty).
*   `website` -> **ARCHIVE** (Not needed).
*   `uncensor-qwen3vl` -> **DELETE** (Handle via prompt engineering later).
*   `secure-messaging-app` -> **ARCHIVE** (Rust blockchain chat. Keep code in DB, archive folder).

---

## Strategic Synthesis
*   **The "Gap":** Most modules (`crawler`, `sf-cycle`, `viseon`) are "Untested" or "Partial."
*   **The Solution:** The **Zenith Evolution Protocol**. We do not blindly assume they work. We write a **Validator** for each one.
    *   *Example:* We don't just "run" `crawler`. The Validator sends it a URL and asserts that it returns valid HTML.
*   **Immediate Focus:** `zenithOS` Kernel + `viseon` (Vision) + `tradesant` (Finance). Everything else waits.
