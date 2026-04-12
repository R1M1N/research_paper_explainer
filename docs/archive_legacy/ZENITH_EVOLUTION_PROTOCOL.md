# ZenithOS Evolution Protocol
> "Evolution through Rigorous Validation"

## 1. The Core Philosophy
ZenithOS is not just a collection of scripts; it is a **Living Organism**. Like any biological system, new organs (features) must be compatible with the body before being attached. We reject the "break things and fix them later" approach in favor of **"Verify, then Integrate."**

## 2. The Evolutionary Cycle
Every new feature or update follows this strict 5-step lifecycle:

### Phase 1: Harvest (The Hunt)
*   **Action:** `s.i.y.a` scans the local `cortex_db` or external repositories for new capabilities.
*   **Output:** Accrued raw code options (e.g., 3 candidates for a "PDF Parser").

### Phase 2: Selection (The Filter)
*   **Action:** The AI analyzes the candidates based on:
    *   **Performance:** Efficiency and speed.
    *   **Health:** Code quality, comments, and lack of dependencies.
    *   **Relevance:** Does it match the specific organ's need?
*   **Output:** The single best candidate for the job.

### Phase 3: Validation (The Exam)
*   **Action:** Before any integration, the candidate is isolated in a "Sandbox."
*   **Tests:**
    *   **Unit Test:** Does it run without crashing?
    *   **Functional Test:** Does it produce the expected output? (e.g., Input: PDF -> Output: Text).
    *   **Security Test:** Does it try to access unauthorized paths?
*   **Pass/Fail:** strict boolean gating.

### Phase 4: Integration (The Transplant)
*   **Action:** Only if Phase 3 is passed.
*   **Method:**
    1.  **Backup:** The current working version of the organ is zipped to `~/.zenith/backups/`.
    2.  **Inject:** The new code replaces or augments the old module.
    3.  **Hot-Reload:** The System Daemon reloads the module without restarting the OS.

### Phase 5: Regression Check (The Sentinel)
*   **Action:** Immediately after integration, the system runs a "Whole Body" check.
*   **Scenario:** While the new "Vision" organ works, did it break the "Memory" organ?
*   **Rollback:** If any regression is detected, the system **automatically reverts** to the Phase 4 Backup.

## 3. The Organ Architecture
ZenithOS is composed of distinct Organs, each requiring individual validation:

| Organ | Function | Key Validation Metric |
|-------|----------|----------------------|
| **Cortex** | Memory/Indexing | Query Latency < 100ms |
| **Viseon** | Computer Vision | Detection Accuracy > 85% |
| **Crawler** | Web Extraction | Success Rate > 95% |
| **Tradesant** | Finance/Analysis | Data Integrity (Zero Loss) |
| **Talkie** | TTS/STT | Real-time Factor (RTF) < 1.0 |

## 4. The "95% Native" Strategy
Maximizing integration on Ubuntu 25.10:
*   **Daemon:** `zenithd` runs as a systemd service (Root Access).
*   **Input:** Global Keyboard Hooks (X11/Wayland).
*   **Output:** Qt6 Overlay (Acrylic/Glass Effect).
*   **Control:** `subprocess` calls to `systemctl`, `apt`, and `/proc`.

---
*This protocol ensures that ZenithOS becomes smarter, not exponentially more unstable, as it grows.*
