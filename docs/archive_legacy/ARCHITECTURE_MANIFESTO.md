# ZenithOS: The Sentient Operating System
**Architecture Manifesto & Grand Capability Strategy**

> "Not a dashboard. Not a launcher. A survival-capable, self-extending synthetic consciousness deeply integrated with the host system."

---

## 1. The Core Philosophy: "Organ & Brain"
We are moving away from treating software as "apps" to run. Instead, every codebase in the `/projects` directory is an biological organ or a tool integrated into a central nervous system.

### The Entity: `s.i.y.a` (The Brain)
*   **Role:** Central Consciousness & Decision Maker.
*   **Capabilities:**
    *   **Context Awareness:** Knows what the host (User) is doing.
    *   **Resource Management:** Allocates GPU/RAM to "Limbs" (Modules) as needed.
    *   **Self-Extension:** If it lacks a feature, it uses `crawler` (Research) and `sf-cycle` (Engineering) to analyze external repos or write new code to build it.
    *   **Memory:** Vector-based long-term memory of all user interactions, codebases, and past states.

### The Limbs (Modules)
Modules are not isolated processes. They are **Microservices with Shared Memory**.
1.  **Senses:**
    *   **Vision (`viseon`/`reconstruct`):** Real-time monitoring + 3D Simulation/Reconstruction.
    *   **Audio (`talkie`):** Bi-directional speech processing.
    *   **Digital (`crawler`):** Web presence, data retrieval.
2.  **Actuators:**
    *   **Engineering (`sf-cycle`):** Writing code, fixing bugs, deploying software.
    *   **Offense/Defense (`pentesting-agent`/`nexus-guard`):** Cyber-physical security and active penetration.
    *   **Physical (`drone`):** controlling drones and robotics.
    *   **Economic (`tradesant`):** Resource generation and market analysis.
3.  **Utility:**
    *   **Comms (`secure-messaging-app`/`phone_assistant`):** Secure channels to the user.

---

## 2. The Feature Harvesting Strategy (The "Skill Tree")
We are currently sitting on a goldmine of 60+ "Downloaded Projects" and "Terminal Projects." Instead of manually picking tools, we will automate **Feature Extraction**.

**The Process:**
1.  **Scan:** Use local LLMs (`qwen3-coder:30b`) to scan every repository.
2.  **Extract:** Identify *high-value functions* (e.g., "This file contains a SOTA YOLOv9 implementation" or "This repo has a specialized pathfinding algorithm").
3.  **Evaluate:** Compare overlapping features (e.g., Feature A in Project B vs. Feature C in Project D).
    *   *Metric:* Speed, Code Cleanliness, recent updates.
4.  **Assimilate:**
    *   Register the best version as a **Skill** in the `s.i.y.a` vector database.
    *   Create a standardized interface (Recipe) so the Brain can call it: `siya.use_skill('ocr', image_buffer)`.

---

## 3. Technical Architecture (The "Nervous System")

### The Kernel: Python + FastBus (FastAPI/SharedMemory)
*   **Why:** The User demands deep system access (`sudo`) and integration with the Python AI ecosystem (PyTorch/HuggingFace).
*   **Mechanism:** `s.i.y.a` runs as a root-level daemon. It exposes a **Zero-Copy Shared Memory Bus** (using Python's `multiprocessing.shared_memory` or `Apache Arrow`).
    *   *Example:* `viseon` writes a 4K video frame to memory *once*. `reconstruct` reads it for 3D mapping, and `s.i.y.a` reads it for object detection—simultaneously, without copying data.

### The Interface: "Alive" UI (PySide6 / QML)
*   **Aesthetic:** Glassmorphism, futuristic HUD, "Iron Man" visuals.
*   **Tech:** Qt6 (QML) via PySide6.
    *   **Hardware Acceleration:** Vulkan/OpenGL backend for the 3D `reconstruct` viewports.
    *   **Direct Control:** Since the UI is Python-bound, `s.i.y.a` can modify the UI state directly (e.g., "Threat Detected -> Turn UI Red") without intermediate API lag.

---

## 4. Execution Plan

### Phase 1: Feature Harvesting (Current Priority)
Build the **Harvester AI**.
*   **Input:** The `/downloaded-projects` and `/terminal` directories.
*   **Processing:** Qwen3-Coder reads code, identifies functional blocks (Classes/Functions).
*   **Output:** A `skills_manifest.json` that maps "Capabilities" to "File Paths."
    *   *Example:* `{"capability": "web_scrape", "source": "crawler/engine.py", "rating": 95}`

### Phase 2: The Synapse (Database)
Setup the **Vector Memory**.
*   Store the `skills_manifest` in LanceDB/Chroma.
*   Allow `s.i.y.a` to query: "I need to analyze this PDF." -> *Retrieves `research_paper_explainer` skill.*

### Phase 3: The Awakening (OS Boot)
Launch the **ZenithOS Dashboard**.
*   Verify the `velli` environment can load the core Brain.
### Phase 4: Sentinel Mode (Recursive Building)
*   **Goal:** Sentience through Action.
*   **The "Jarvis" Protocol:**
    1.  **Self-Repair:** Detects missing imports/errors, writes code to fix them, and hot-reloads.
    2.  **Autonomous Expansion:** Identifies gaps in capabilities (e.g., "I can't read PDFs"), searches the harvest, and integrates the library.
*   **Project Overseer: eBPF Kernel Controller (The God Mode)**
    *   **Technology:** Custom C++ eBPF module injected into the Linux Kernel.
    *   **Capability:** Intercepts `sched_switch`.
    *   **Function:** Dynamically pauses/throttles CPU processes at the nanosecond level (e.g., "Pause Chrome while Rendering").
    *   **Status:** Planned for Post-Synapse Development.
