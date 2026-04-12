
# 🕵️ ZenithOS Harvesting Protocol
**Version 1.0**

> "We do not just index code; we extract its essence into a living skill tree."

This protocol defines the methodology for analyzing, disassembling, and assimilating external code repositories into the `s.i.y.a` neural capacity.

---

## 1. The Harvesting Pipeline

### Stage 1: Ingestion (The Scanner)
We iterate through all target directories (`/terminal`, `/downloaded-projects`).
For each project, we perform a **Capabilities Verification**:
1.  **Does it run?** Check `requirements.txt`/`install_cmd`.
2.  **Is it novel?** Compare against the existing Knowledge Base (Vector DB).
3.  **Is it modular?** Can we extract functions without taking the whole repo?

### Stage 2: Synthesis (The Dissector)
We use the **Harvester Node** (`qwen3-coder:30b`) to parse the AST (Abstract Syntax Tree) of high-value files.

**Target Extractions:**
*   **Atomic Skills:** Single functions (e.g., `def remove_background(image):`).
*   **Agents:** Autonomous classes (e.g., `class ResearchAgent(BaseAgent):`).
*   **Recipes:** Configuration files (e.g., `docker-compose.yml` for self-hosted services).

### Stage 3: Assimilation (The Connector)
We store the extracted feature in **LanceDB** with a rich embedding vector.
*   **Metadata:** `{'name': 'ocr_v2', 'source': 'agenticSeek/tools/ocr.py', 'performance': 'high', 'dependencies': ['pytorch', 'tesseract']}`
*   **Vector Content:** `"A high-speed OCR function optimized for invoices and receipts using Tesseract 5."`

---

## 2. Technical Implementation Specifications

### The Schema (LanceDB)
We define the "Skill" table structure:

```python
class Skill(LanceModel):
    id: str                 # Unique ID (project_name.function_name)
    name: str               # Human readable name
    description: str        # LLM generated summary
    vector: Vector(768)     # Embedding for semantic search
    code_snippet: str       # The actual code
    file_path: str          # Where it lives on disk
    dependencies: List[str] # What pip/apt packages it needs
    type: str               # 'function', 'class', 'script', 'service'
```

### The "Brain" Query Interface
When `s.i.y.a` needs to perform an action, it queries the DB:

> **Input:** "I need to scan this website for PDF links."
> **Vector Search:** Finds `crawler_utils.py` (Rank 1) or `scrapy_spider.py` (Rank 2).
> **Action:** `s.i.y.a` loads the code snippet, verifies dependencies (using `velli` env), and executes it via the **ZenithBus**.

---

## 3. Cortex Indexing Protocol (The "HiChunk" Adaptation)

To give `s.i.y.a` true contextual understanding, we implement the **Hierarchical Retrieval** strategy, adapted from the Youtu-HiChunk algorithm but optimized for our local resources.

### A. The "Code AST" Slicer (Deterministic)
For code repositories, we bypass heavy LLM processing and use Python's `ast` module for perfect precision.
*   **Level 1 (Module):** The entire file (e.g., `logger.py`).
*   **Level 2 (Class):** Top-level classes (e.g., `class CustomLogger:`).
*   **Level 3 (Method):** Functions within classes (e.g., `def log_error(self, msg):`).
*   **Level 4 (Logic):** Complex `if/for` blocks within functions.

**Linking:** Every child node stores the `uuid` of its parent.

### B. The "Document" Slicer (Semantic)
For READMEs, Papers, and Documentation:
*   **Engine:** `GLM-4.7-Flash` (Fast) or `Qwen3-Coder:30b` (Deep).
*   **Prompt:** Uses the HiChunk instruction set: *"Segment this text based on semantics... Level 1 segment is semantically complete... output starting line numbers."*
*   **Output:** A JSON tree of text segments.

### C. The "Auto-Merge" Retriever (Runtime Brain)
When `s.i.y.a` queries the LanceDB:
1.  **Search:** Retrieves top 5 chunks based on vector similarity.
2.  **Evaluate:** Checks if multiple child chunks belong to the same parent.
    *   *Condition 1:* Are there >1 children from the same parent?
    *   *Condition 2:* Do they cover >30% of the parent's content?
3.  **Merge:** If valid, discard children and return the **Parent Chunk** instead.
    *   *Result:* The AI sees the full Class definition, not just one method, enabling it to write correct code that uses shared class attributes.

---

## 4. The Rules of Harvest
1.  **Do No Harm:** Never modify the source repo directly. Copy code to `~/.zenith/skills/` if modification is needed.
2.  **Dependency Isolation:** If a skill requires conflicting libraries (e.g., older PyTorch), it must run in a dedicated subprocess or container.
3.  **Credit Attribution:** Always maintain the link to the original project/author in the metadata.

---

## 5. Next Steps
1.  **Build `harvester.py`:** Implement the AST Slicer and LanceDB connection.
2.  **Build `cortex_indexer.py`:** Implement the "Auto-Merge" logic and Document Slicer.
3.  **Run the Harvest:** Process the "Terminal" batch first (92 projects).

