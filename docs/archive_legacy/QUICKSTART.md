# 🚀 Quick Start Guide

## ✅ System Ready!

Your intelligent research paper explainer is ready to use. Here's what's been set up:

### 🧠 What You Have

1. **Intelligent Model Manager** - Automatically selects models based on your RTX 4080 (12GB)
2. **RAG-Based Q&A System** - Chat with AI about papers with context retrieval
3. **Beautiful Astro Frontend** - Dark-themed UI with Q&A chat
4. **Memory Management** - Auto-cleanup to prevent OOM errors

---

## 🎯 Start Using It

### Option 1: Quick Test (Just Backend)

```bash
conda activate vlm
python start_intelligent.py
```

Then visit: http://localhost:8000/docs

### Option 2: Full Application (Backend + Frontend)

**Terminal 1 - Backend:**
```bash
conda activate vlm  
python start_intelligent.py
```

**Terminal 2 - Frontend:**
```bash
cd astro-ui
npm run dev
```

Then visit: **http://localhost:3000**

---

## 💬 How to Use

### 1. Upload a Paper
- Click "Upload Paper" or drag & drop PDF
- System automatically detects content
- Wait ~5-10 seconds for processing

### 2. Chat with Q&A (NEW!)
- Click "**Chat**" button on any paper
- Ask questions like:
  - "What is the main contribution?"
  - "What methodology was used?"
  - "Summarize the results"
- Get answers with **source citations** (page numbers)
- Conversation history maintained!

### 3. Analyze Paper
- Click "**Analyze**" for full AI analysis
- Get simple explanations
- Takes ~30-60 seconds (models loading)

---

## 🤖 Selected Models (For Your System)

Based on your RTX 4080 (12GB VRAM):

| Task | Model | Memory | Quantization |
|------|-------|--------|--------------|
| Vision | Qwen2.5-VL-3B | ~3GB | 4-bit ✓ |
| Text Gen | Qwen3-4B-Instruct | ~2.5GB | 4-bit ✓ |
| Embeddings | Nomic-Embed-Text | ~500MB | FP16 |

**Total VRAM Usage:** ~6GB (leaving ~6GB free)

---

## 🎨 New Features

### RAG Q&A System
- **Chunks papers** into 500-char pieces
- **Retrieves** top-5 relevant chunks for each question
- **Generates** contextual answers
- **Cites sources** (page numbers, sections)
- **Remembers** last 5 Q&A exchanges

### Beautiful Chat Interface
- Suggested questions on first open
- Typing indicators
- Source attribution
- Conversation UI with user/assistant messages
- Real-time responses

---

## 📝 Example Q&A Session

```
You: What datasets were used in this paper?
AI: Based on the paper, they used ImageNet and COCO 
    datasets for evaluation...
    
    📄 Sources: Page 4, Page 5
    
You: How did they achieve better accuracy?
AI: Building on the previous answer about datasets, 
    they improved accuracy by...
```

---

## 🔧 API Endpoints

### New Q&A Endpoints:

```http
# Ask a question
POST /qa/{paper_id}
{
  "question": "What is the main contribution?",
  "use_history": true
}

# Get suggested questions  
GET /qa/{paper_id}/suggestions

# Clear conversation
DELETE /qa/{paper_id}/history

# Get system info (see selected models)
GET /system/info
```

---

## 💾 How Data is Saved

```
data/
├── uploads/          # Original PDFs
├── processed/        # Extracted text
├── images/           # Diagrams
└── vector_store/     # FAISS embeddings
    ├── faiss.index
    └── papers.pkl

In-Memory (per session):
├── Q&A chunks (for retrieval)
├── Conversation history (last 5)
└── Model cache (auto-cleared)
```

---

## ⚡ Performance Tips

### If Running Slow:
- Models run on **CPU** by default (safe, no OOM)
- First question takes longer (model loading)  
- Subsequent questions are faster (model cached)
- Models auto-unload after use to free memory

### To Speed Up:
- Can enable GPU in `model_manager.py` (set `use_cpu=False`)
- But watch VRAM usage!

---

## 🐛 Troubleshooting

### Backend won't start:
```bash
# Make sure in correct env
conda activate vlm

# Reinstall deps if needed
pip install -r backend/requirements.txt
```

### Frontend won't start:
```bash
cd astro-ui  
rm -rf node_modules
npm install
npm run dev
```

### Q&A not working:
- Check backend logs for errors
- Try clearing browser cache
- Check if paper is fully processed

---

## 🎓 What Makes This Different

1. **Automatic Model Selection** - No manual config needed
2. **RAG System** - Not just summarization, actual context-aware Q&A
3. **Memory Management** - Handles multiple models without OOM
4. **Conversation History** - Follow-up questions work!
5. **Source Attribution** - Know where answers come from

---

## 🚀 Ready to Go!

Everything is set up and ready. Just run:

```bash
# Terminal 1
conda activate vlm
python start_intelligent.py

# Terminal 2  
cd astro-ui
npm run dev
```

Then open **http://localhost:3000** and start chatting with your papers! 💬

---

**Questions? Check `ARCHITECTURE.md` for detailed technical info.**
