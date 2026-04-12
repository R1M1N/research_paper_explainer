# 🔬 Research Paper Explainer

> **AI-powered research paper analysis with 70+ endpoints across 16 feature phases**

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-green.svg)](https://fastapi.tiangolo.com/)
[![React 18](https://img.shields.io/badge/React-18-61dafb.svg)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## ⚡ Quick Start

```bash
# 1. Clone and setup
git clone https://github.com/yourusername/research_paper_explainer.git
cd research_paper_explainer

# 2. Backend (use conda with vlm environment)
conda activate vlm
pip install -r requirements.txt
python backend/main_v2.py

# 3. Frontend (new terminal)
cd frontend && npm install && npm run dev

# 4. Open http://localhost:3000
```

---

## 🎯 Features at a Glance

| Phase | Feature | Endpoints |
|-------|---------|-----------|
| 📚 **Search** | Multi-source (arXiv, Scholar, CORE, PubMed) | 3 |
| 📊 **Diagrams** | Mermaid visualizations, simplified redrawing | 5 |
| 🧮 **Equations** | KaTeX rendering, step-by-step breakdown | 2 |
| 🖼️ **Figures** | VLM analysis, interactive Q&A | 3 |
| 🔗 **Knowledge Graph** | Citation networks, challenge detection | 6 |
| 🔍 **Discovery** | Similar papers, trends, author profiles | 5 |
| 📖 **Interactive** | Glossary, annotations, sections | 7 |
| 📑 **Multi-Paper** | Compare 3+, consensus, contradictions | 4 |
| 🔧 **Reproduction** | Code snippets, datasets, checklists | 5 |
| 📋 **Prioritization** | Should-read scoring, time estimates | 5 |
| 📤 **Export** | BibTeX, slides, podcasts | 5 |
| 👥 **Collaboration** | Clubs, discussions, expert annotations | 10 |
| 🎓 **Teaching** | Scaffolding, ELI5, learning paths | 9 |

**Total: 70+ API Endpoints**

---

## 🏗️ Architecture

```mermaid
graph TD
    subgraph Frontend
        UI[React + TypeScript]
        Components[15+ Components]
    end
    
    subgraph Backend
        API[FastAPI Server]
        Agents[12 AI Agents]
        Tools[External APIs]
    end
    
    subgraph AI
        LLM[Local LLMs]
        VLM[Vision Models]
        Embeddings[Sentence Transformers]
    end
    
    UI --> API
    API --> Agents
    Agents --> LLM
    Agents --> VLM
    Agents --> Embeddings
    Agents --> Tools
```

### 12 Specialized Agents

| Agent | Purpose |
|-------|---------|
| `ExplainerAgent` | ELI5, Student, Expert explanations |
| `DiagramGeneratorAgent` | Mermaid architecture diagrams |
| `EquationExplainerAgent` | LaTeX → plain English |
| `KnowledgeGraphAgent` | Citation networks |
| `SemanticDiscoveryAgent` | Similar paper finding |
| `InteractivePaperAgent` | Glossary, annotations |
| `MultiPaperAnalyzerAgent` | Paper comparison |
| `ReproductionAssistantAgent` | Code/dataset extraction |
| `ReadingPrioritizationAgent` | Should-read scoring |
| `ExportIntegrationAgent` | BibTeX, slides, TTS |
| `CollaborationAgent` | Clubs, discussions |
| `TeachingAgent` | 9 pedagogical methods |

---

## 📡 API Reference

### Core Endpoints

```bash
# Upload paper
POST /upload

# Get explanations
GET /explain/{paper_id}?level=eli5|student|expert

# Generate diagrams
POST /diagram/{paper_id}/architecture
POST /diagram/{paper_id}/simplified

# Knowledge graph
GET /graph/{paper_id}
GET /graph/{paper_id}/challenges
GET /graph/{paper_id}/full-lineage

# Teaching
POST /teach/{paper_id}/scaffold
GET /teach/{paper_id}/eli5
GET /teach/{paper_id}/path

# Collaboration
POST /clubs
POST /discuss/{paper_id}
POST /expert/{paper_id}/annotate
```

### Full API Docs
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

---

## 🧩 Frontend Components

| Component | Features |
|-----------|----------|
| `SearchPapers.tsx` | Multi-source search with filters |
| `EquationExplorer.tsx` | KaTeX + step breakdown |
| `VisualExplainer.tsx` | Mermaid + export PNG/SVG |
| `CitationGraph.tsx` | Interactive network graph |
| `PaperComparison.tsx` | Side-by-side analysis |
| `DiagramAnalysis.tsx` | VLM figure analysis |

---

## 🛠️ Development

### Project Structure

```
research_paper_explainer/
├── backend/
│   ├── agents/          # 12 AI agents
│   │   ├── teaching_agent.py
│   │   ├── knowledge_graph.py
│   │   └── ...
│   ├── tools/           # External API integrations
│   ├── main_v2.py       # FastAPI server (70+ endpoints)
│   └── models.py        # Data models
├── frontend/
│   ├── src/
│   │   ├── components/  # 15+ React components
│   │   └── services/    # API client
│   └── index.html       # KaTeX + Mermaid CDN
└── data/
    ├── uploads/
    ├── processed/
    └── vector_store/
```

### Adding New Agents

```python
# backend/agents/my_agent.py
from .base import BaseAgent, AgentResponse

class MyAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="MyAgent")
    
    def process(self, paper: Paper) -> AgentResponse:
        # Your logic here
        return AgentResponse(
            content="Result",
            metadata={},
            sources=[],
            confidence=0.9
        )
```

---

## 📦 Dependencies

### Backend
- FastAPI, Uvicorn
- PyTorch, Transformers
- sentence-transformers
- PyMuPDF, pdfplumber
- httpx, aiofiles

### Frontend
- React 18, TypeScript
- Vite, Tailwind CSS
- Lucide Icons
- Axios

### External Services
- Semantic Scholar API
- arXiv API
- CORE API (optional)

---

## 🚀 Production Deployment

### Docker

```bash
docker build -t paper-explainer .
docker run -p 8000:8000 -e OPENAI_API_KEY=xxx paper-explainer
```

### Docker Compose

```yaml
version: '3.8'
services:
  backend:
    build: .
    ports: ["8000:8000"]
    volumes: ["./data:/app/data"]
  frontend:
    build: ./frontend
    ports: ["3000:3000"]
```

---

## 📄 License

MIT License - see [LICENSE](LICENSE)

---

## 🙏 Acknowledgments

- Hugging Face for models
- Semantic Scholar for citation data
- React and FastAPI communities