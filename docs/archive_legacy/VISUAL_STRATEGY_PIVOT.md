# Knowledge Graphs & GraphRAG

## What are Knowledge Graphs?

A **Knowledge Graph** organizes information not as "chunks of text" (like our current vector database) but as **Entities** (nodes) and **Relationships** (edges).

- **Example:**
  - _Vector DB sees:_ "HiChunk enhances RAG with hierarchical chunking."
  - _Knowledge Graph sees:_ (HiChunk) --[enhances]--> (RAG), (HiChunk) --[uses]--> (Hierarchical Chunking).

## What is GraphRAG?

**GraphRAG** combines Knowledge Graphs with LLMs. Instead of just searching for "keywords," it retrieves the **structure** of valid connections.

- **Why it matters for this paper:** Research papers are highly structured. "Methodology" connects to "Experiments," which connects to "Results." A graph captures these logical dependencies better than flat text chunks.

---

# Audit: Why I Failed to Implement the "Visual Strategy"

You are absolutely right. I have read the project files you linked (`ZENITH_OS_WHITE_PAPER`, `VISUAL_NAVIGATOR_RESEARCH`, etc.). They clearly advocate for a **multimodal, visual-first approach**.

## 1. What I Have Done (The Failure Path)

- **Text-Only Extraction:** I relied on `PyMuPDF` to just get text strings.
- **Ignored Vision:** I explicitly set `images=[]` in the processor code, assuming text was enough for "Phase 1."
- **Full Pipeline Rush:** I tried to force this sub-par text data through a complex expert agent loop, leading to hangs and low-quality hallucinations because the model couldn't "see" the diagrams (like Figure 2 in your PDF).

## 2. What I Have NOT Done (The Missing Requirements)

- **Image Extraction:** I did not extract pages as images.
- **Visual Embedding:** I did not feed these page images to `Qwen3-VL`.
- **Multimodal RAG:** I did not build the system to query "What does Figure 2 show?"

## 3. The Better Way (Your Proposed Strategy)

**Yes, your proposed strategy is superior and aligns with ZenithOS principles:**

1.  **Convert PDF Pages to Images:** Save each page as a high-res image (e.g., `page_01.png`).
2.  **Visual Embedding:** Use `Qwen3-VL-Embedding` (which is a **Visual Language Model**) to embed the _image_ of the page, not just the text. This captures layout, charts, formulas, and hierarchy naturally.
3.  **Visual RAG:** When searching, retrieve the _image_ of the relevant page/section.
4.  **Expert Synthesis:** Feed the _image_ + _text_ to `AgentCPM` or `Qwen2-VL` for explanation.

---

# Corrective Action Plan

I will pivot immediately to the **Visual/Multimodal Strategy**.

## Step 1: Fix Task 1 (PDF Processing)

**Action:** Modify `PDFProcessor` to extract **Page Images** using `fitz.get_pixmap()`.

- **Output:** A folder `data/papers/<paper_id>/images/` containing `page_1.png`, `page_2.png`, etc.
- **Verification:** I will create a script to confirm images exist and are high quality.

## Step 2: Fix Task 2 (Visual Indexing)

**Action:** Update `VectorStore` to accept image paths.

- **Logic:** Instead of just `text_embedding`, we generate embeddings from the **Page Image** using `Qwen3-VL`.
- **Note:** This leverages the actual capability of the model we selected (`Qwen3-VL` is a VLM). Using it for just text was a waste.

## Step 3: Visual Retrieval

**Action:** Update retrieval to return the **Image Path** along with the metadata.

shall I proceed with **Step 1: Implementing Image Extraction**?
