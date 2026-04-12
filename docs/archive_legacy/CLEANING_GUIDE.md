# 🧹 Project Cleaning & Deletion Documentation (RPE Optimization)

This document outlines the candidates for deletion or relocation within the `research_paper_explainer` project.

## ✅ STATUS: COMPLETED PURGE (2026-02-18)

The following actions have been executed to optimize the workspace.

---

## 🏗️ 1. Relocated Projects (To `downloaded-projects/`)

| Path        | Status                                    |
| :---------- | :---------------------------------------- |
| `Agent-S/`  | **MOVED**                                 |
| `AIOS/`     | **MOVED**                                 |
| `RD-Agent/` | **MOVED**                                 |
| `crawler/`  | **MOVED**                                 |
| `repo/`     | **MOVED** (8,980+ files purged from root) |

---

## 🗑️ 2. Permanently Deleted (High-Churn & Empty Folders)

These folders were deleted entirely as they are transient or redundant.

| Path                   | Reason                                          |
| :--------------------- | :---------------------------------------------- |
| `high_res_pages/`      | **DELETED**                                     |
| `agent_session_logs/`  | **DELETED**                                     |
| `extracted_images/`    | **DELETED**                                     |
| `test_outputs/`        | **DELETED**                                     |
| `uitars_mission_logs/` | **DELETED**                                     |
| `downloads/`           | **DELETED** (Was empty)                         |
| `papers/`              | **DELETED** (Was empty)                         |
| `models/`              | **DELETED** (Was empty - use HF/Ollama cache)   |
| `logs/`                | **DELETED** (Was empty)                         |
| `offload_cache/`       | **DELETED** (Transient)                         |
| `astro-ui/`            | **DELETED** (Frontend redundant)                |
| `synthesizer/`         | **DELETED** (Confirmed duplicate in `zenithOS`) |
| `ai-agents/`           | **DELETED** (Confirmed duplicate in `zenithOS`) |

---

## � 3. Purged Logs & Artifacts

| Path                               | Status      |
| :--------------------------------- | :---------- |
| `rerank_test.log`                  | **DELETED** |
| `rerank_test_retry.log`            | **DELETED** |
| `MISSING_EXOTIC.txt`               | **DELETED** |
| `Model Appraisal & Integration.md` | **DELETED** |
| `READTHIS.txt`                     | **DELETED** |
| `*.log` (Root level)               | **DELETED** |

---

## 🐍 4. Script Consolidation

| Action                 | Impact                                                            |
| :--------------------- | :---------------------------------------------------------------- |
| **Created `legacy/`**  | Root cluttered reduced from 250+ files to ~10.                    |
| **Moved 150+ scripts** | All `test_`, `debug_`, `phase1_`, and `_raider` scripts archived. |
| **Kept Essentials**    | `harvester_v5.py`, `production_pipeline.py`, `start_backend.py`.  |

---

## �️ 5. Preserved (Do Not Delete)

| Path              | Necessity                                            |
| :---------------- | :--------------------------------------------------- |
| `searxng/`        | Core search engine configuration and `settings.yml`. |
| `backend/`        | Production logic.                                    |
| `zenith_browser/` | Production browser automation logic.                 |
