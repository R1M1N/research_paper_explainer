# 🧠 Intel

ligent Research Paper Explainer

An AI-powered system that intelligently analyzes research papers using vision-language models, RAG-based Q&A, and automatic model selection based on your hardware.

## 🎯 Key Features

### 1. **Intelligent Model Selection**
- Automatically detects GPU VRAM and system RAM
- Selects optimal models from a curated list based on available resources
- Uses 4-bit quantization for memory efficiency
- Automatically unloads models after use to prevent OOM errors

### 2. **Multi-Modal Analysis**
- **Vision Understanding**: OCR and diagram analysis using Qwen2.5-VL or Moondream
- **Text Generation**: Comprehensive explanations using Qwen3-4B or Gemma-3-4B
- **Embeddings**: High-quality semantic search with Nomic-Embed-Text

### 3. **RAG-Based Q&A System**
- **Retrieval-Augmented Generation** for accurate question answering
- Chunks papers into digestible pieces with overlap
- Retrieves relevant context using semantic similarity
- Maintains conversation history for follow-up questions
- Provides source attribution (page numbers, sections)

### 4. **Smart PDF Processing**
- Extracts text, images, tables, and equations
- Identifies paper sections (abstract, methodology, etc.)
- Extracts metadata (title, authors, keywords, DOI)

### 5. **Vector Database**
- FAISS for fast similarity search
- Enables paper comparison and related paper discovery

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   Astro Frontend                        │
│              (Beautiful Dark UI)                        │
└─────────────────┬───────────────────────────────────────┘
                  │ HTTP + WebSocket
┌─────────────────┴───────────────────────────────────────┐
│                  FastAPI Backend                        │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │         Intelligent Model Manager                │  │
│  │  - Detects: RTX 4080 (12GB VRAM, 31GB RAM)      │  │
│  │  - Selects: Qwen2.5-VL-3B (quantized 4-bit)     │  │
│  │            Qwen3-4B-Instruct (quantized)         │  │
│  │            Nomic-Embed-Text                       │  │
│  │  - Auto cleanup after each model use             │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │            RAG Q&A System                        │  │
│  │  - Chunks paper into 500-char pieces             │  │
│  │  - Vector retrieval (top-k relevant chunks)      │  │
│  │  - LLM generation with context                   │  │
│  │  - Conversation history (last 5 exchanges)       │  │
│  │  - Source attribution                            │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │         Document Processing Pipeline             │  │
│  │  - PDF text extraction (PyMuPDF + pdfplumber)    │  │
│  │  - Image extraction and analysis                 │  │
│  │  - Metadata extraction                           │  │
│  │  - Section identification                        │  │
│  └──────────────────────────────────────────────────┘  │
│                                                         │
│  ┌──────────────────────────────────────────────────┐  │
│  │         Vector Database (FAISS)                  │  │
│  │  - Paper embeddings                              │  │
│  │  - Semantic search                               │  │
│  │  - Paper similarity                              │  │
│  └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

---

## 🚀 Getting Started

### Prerequisites
- Python 3.10+
- CUDA-capable GPU (recommended: 8GB+ VRAM)
- Node.js 18+ (for frontend)

### Installation

1. **Clone and setup backend:**
```bash
cd backend
conda activate vlm  # Or your preferred environment
pip install -r requirements.txt
```

2. **Setup frontend:**
```bash
cd astro-ui
npm install
```

### Running

**Terminal 1 - Backend:**
```bash
conda activate vlm
python start_backend.py
```

**Terminal 2 - Frontend:**
```bash
cd astro-ui
npm run dev
```

**Access:**
- Frontend: http://localhost:3000
- API: http://localhost:8000
- API Docs: http://localhost:8000/docs

---

## 📊System Resource Detection

On startup, the system automatically detects:
```
GPU: NVIDIA GeForce RTX 4080 Laptop
VRAM: 11.8GB available / 12GB total
RAM: 15GB available / 31GB total
```

Based on this, it selects:
- **Vision Model**: Qwen2.5-VL-3B-Instruct (4-bit quantized, ~3GB VRAM)
- **LLM**: Qwen3-4B-Instruct (4-bit quantized, ~2.5GB VRAM)
- **Embeddings**: Nomic-Embed-Text (~500MB VRAM)

---

## 🔧 API Endpoints

### Upload Paper
```http
POST /upload
Content-Type: multipart/form-data

file: <PDF file>
```

### Ask Question (RAG-based Q&A)
```http
POST /qa/{paper_id}
Content-Type: application/json

{
  "question": "What is the main contribution?",
  "use_history": true
}
```

### Analyze Paper
```http
POST /analyze/{paper_id}
```

### Compare Papers
```http
POST /compare/{paper_id_1}/{paper_id_2}
```

### List Papers
```http
GET /papers
```

---

## 💬 Q&A System Example

```python
# User uploads paper
POST /upload → paper_id: "paper_001"

# System automatically indexes for Q&A
# - Creates 250 chunks (500 chars each, 50 char overlap)
# - Generates embeddings for each chunk

# User asks question
POST /qa/paper_001
{
  "question": "What datasets were used?"
}

# System:
# 1. Embeds question
# 2. Retrieves top-5 similar chunks
# 3. Builds context with retrieved chunks
# 4. Generates answer using LLM
# 5. Returns answer with sources

Response:
{
  "answer": "The paper used ImageNet and COCO datasets...",
  "sources": ["Page 4", "Page 5"],
  "confidence": 0.87
}
```

---

## 🧩 Model Selection Logic

```python
# For each task (Vision, LLM, Embeddings):
# 1. Get available models sorted by priority
# 2. Check if model fits in VRAM + RAM
# 3. Select first model that fits
# 4. Load with 4-bit quantization if supported
# 5. Auto-unload after use to free memory
```

**Selected Models (for RTX 4080 12GB):**
| Task | Model | VRAM | Quantization |
|------|-------|------|--------------|
| Vision | Qwen2.5-VL-3B | ~3GB | 4-bit |
| LLM | Qwen3-4B-Instruct | ~2.5GB | 4-bit |
| Embeddings | Nomic-Embed | ~500MB | FP16 |
| **Total** | - | **~6GB** | - |

**Remaining VRAM:** ~6GB for simultaneous operations

---

## 📝 How Data is Saved

### Papers
```
data/
├── uploads/           # Original PDF files
├── processed/         # Extracted text and metadata
├── images/            # Extracted diagrams and figures
└── vector_store/      # FAISS index + embeddings
    ├── faiss.index    # Vector index
    ├── papers.pkl     # Paper metadata
    └── embeddings.npy # Paper embeddings
```

### Analyses
```
In-memory during session:
- Simple explanations
- Technical explanations
- Q&A conversation history
- RAG chunks and embeddings

Persisted:
- Vector embeddings (for retrieval)
- Paper metadata
```

---

## 🎨 Frontend (Astro)

Beautiful dark-themed UI with:
- **Glassmorphic design** with backdrop blur
- **Gradient accents** (blue to purple)
- **Real-time stats** (papers count, API status)
- **Drag & drop upload**
- **Paper cards** with analyze CTA
- **Responsive** and performant

---

## 🔍 RAG Q&A Workflow

1. **Indexing** (when paper uploaded):
   - Chunk paper into 500-char pieces
   - Generate embeddings for all chunks
   - Store chunks with metadata (page, section)

2. **Retrieval** (when question asked):
   - Embed question
   - Calculate cosine similarity with all chunks
   - Retrieve top-k most similar chunks

3. **Generation**:
   - Build prompt with retrieved context
   - Add conversation history (last 3 exchanges)
   - Generate answer using LLM
   - Extract source attribution

4. **Memory:**
   - Keep only last 5 Q&A exchanges per paper
   - Auto-cleanup after model use

---

## ⚡ Memory Management

```python
# After each model use:
1. model = model_manager.load_model_for_task(TaskType.VISION)
2. # Use model for analysis
3. model_manager.unload_model(TaskType.VISION)
4. # Triggers:
   - del model
   - gc.collect()
   - torch.cuda.empty_cache()
   - torch.cuda.synchronize()
```

This prevents OOM errors when using multiple models sequentially.

---

## 🛠️ Advanced Features

### Custom Model Selection
Edit `backend/model_manager.py` to add new models:
```python
ModelConfig(
    name="YourModel",
    hf_model_id="organization/model-name",
    task_type=TaskType.TEXT_GENERATION,
    min_vram_gb=6.0,
    min_ram_gb=8.0,
    supports_quantization=True,
    priority=1  # Lower = higher priority
)
```

### Conversation Reset
```http
DELETE /qa/{paper_id}/history
```

### Get Suggested Questions
```http
GET /qa/{paper_id}/suggestions
```

---

## 📚 Technologies

- **Backend**: FastAPI, Python 3.10+
- **Frontend**: Astro, TypeScript, Tailwind CSS
- **AI Models**: Qwen, Gemma, Moondream, Nomic
- **Vector DB**: FAISS
- **PDF Processing**: PyMuPDF, pdfplumber  
- **Quantization**: bitsandbytes (4-bit)

---

## 🎯 Next Steps

- [ ] Add support for URLs (auto-download papers)
- [ ] Multi-paper comparison with RAG
- [ ] Export Q&A conversations
- [ ] Diagram-specific Q&A using VLM
- [ ] Paper summarization with key insights
- [ ] Citation analysis and references extraction

---

## 📄 License

MIT License - See LICENSE file

---

## 🙏 Acknowledgments

Built with amazing open-source models:
- Qwen (Alibaba Cloud)
- Gemma (Google)
- Nomic AI
- Moondream
