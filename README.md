# Research Paper Explainer

A comprehensive AI-powered research paper analysis and comparison tool that provides both simple explanations and detailed technical analysis of academic papers using open-source models.

## Features

### 🔬 **Comprehensive Paper Analysis**
- **PDF Processing**: Advanced document parsing with structure extraction
- **Dual Explanation Levels**: Simple language for non-experts and detailed technical analysis
- **Diagram Analysis**: AI-powered interpretation of figures, charts, and visual elements
- **Citation Tracking**: Full source attribution and reference management

### 🧠 **Multi-Agent AI System**
- **Simple Explainer Agent**: Creates layperson-friendly explanations
- **Technical Explainer Agent**: Provides detailed research analysis
- **VLM Agent**: Analyzes diagrams and visual content
- **Comparison Agent**: Compares papers and identifies differences
- **Q&A Agent**: Answers specific questions about papers

### 📊 **Paper Comparison Engine**
- **Side-by-side Analysis**: Compare papers visually
- **Difference Detection**: Automatically identify key differences
- **Similarity Analysis**: Find commonalities between papers
- **Complementary Insights**: Highlight how papers build on each other

### 🎯 **Advanced Capabilities**
- **Semantic Search**: Vector-based similarity search across papers
- **Real-time Processing**: Live progress updates during analysis
- **Web Interface**: Clean, responsive React application
- **Export Options**: Multiple output formats (PDF, DOCX, Markdown)

## Technology Stack

### Backend
- **Framework**: FastAPI with async support
- **AI Models**: Open-source LLMs (Llama, Mistral, DialoGPT)
- **Document Processing**: PyMuPDF, pdfplumber
- **Vector Database**: FAISS and ChromaDB support
- **Embeddings**: sentence-transformers
- **Architecture**: Multi-agent system with LangGraph

### Frontend
- **Framework**: React 18 with TypeScript
- **Build Tool**: Vite
- **Styling**: Tailwind CSS with custom components
- **UI Libraries**: Framer Motion, Lucide Icons, React Hot Toast
- **State Management**: React hooks and context

### AI & ML
- **Language Models**: Multiple open-source models
- **Vision Models**: LLaVA for diagram analysis
- **Embeddings**: State-of-the-art sentence transformers
- **Vector Search**: High-performance similarity search

## Installation

### Prerequisites
- Python 3.11+
- Node.js 18+
- 8GB+ RAM (for AI models)
- GPU recommended for faster processing

### Backend Setup

1. **Clone and setup environment**:
   ```bash
   cd research_paper_explainer
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment**:
   ```bash
   cp .env.example .env
   # Edit .env with your preferences
   ```

4. **Create data directories**:
   ```bash
   mkdir -p data/{uploads,temp,processed,vector_store}
   ```

### Frontend Setup

1. **Navigate to frontend directory**:
   ```bash
   cd frontend
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Start development server**:
   ```bash
   npm run dev
   ```

### Running the Application

1. **Start backend**:
   ```bash
   python backend/main.py
   ```

2. **Start frontend** (in another terminal):
   ```bash
   cd frontend && npm run dev
   ```

3. **Access application**:
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

## Usage Guide

### Uploading Papers
1. **Drag & Drop**: Simply drag PDF files to the upload area
2. **File Validation**: Automatic validation for file type and size
3. **Progress Tracking**: Real-time processing updates via WebSockets

### Getting Explanations
1. **Simple Mode**: Click the "Simple" tab for easy-to-understand explanations
2. **Technical Mode**: Click "Technical" for detailed research analysis
3. **Context Switching**: Toggle between modes to get different perspectives

### Analyzing Diagrams
1. **Automatic Detection**: AI automatically identifies visual elements
2. **Detailed Analysis**: Click on diagrams for comprehensive interpretation
3. **Zoom Controls**: Interactive image viewer with zoom capabilities

### Comparing Papers
1. **Select Papers**: Choose papers from your library
2. **AI Comparison**: Get automated analysis of similarities and differences
3. **Visual Comparison**: Side-by-side comparison interface

### Asking Questions
1. **Natural Language**: Ask questions in plain English
2. **Follow-up Suggestions**: AI provides suggested follow-up questions
3. **Relevant Sections**: See which parts of the paper inform the answer

## Architecture

### Multi-Agent System
```
Paper Upload → Document Processing → Multi-Agent Analysis
                                        ↓
                                    Frontend Interface
                                        ↓
                                    User Interaction
```

### Agent Responsibilities
- **Simple Explainer**: Focuses on accessibility and clarity
- **Technical Explainer**: Emphasizes methodology and research details
- **VLM Agent**: Specializes in visual content interpretation
- **Comparison Agent**: Identifies relationships between papers
- **Q&A Agent**: Handles interactive questioning

### Data Flow
1. **PDF Processing**: Extract text, images, and metadata
2. **Vector Embeddings**: Create semantic representations
3. **Agent Analysis**: Parallel processing by specialized agents
4. **Result Aggregation**: Combine insights into comprehensive reports
5. **Real-time Updates**: WebSocket-based progress tracking

## API Reference

### Core Endpoints
- `POST /upload` - Upload and process PDF
- `POST /analyze/{paper_id}` - Generate explanations
- `POST /compare/{paper1_id}/{paper2_id}` - Compare papers
- `GET /papers` - List all papers
- `WebSocket /ws/{paper_id}` - Real-time updates

### WebSocket Messages
```typescript
interface ProcessingStatus {
  paper_id: string;
  stage: string;
  progress: number;
  message: string;
  timestamp: string;
}
```

## Customization

### Adding New AI Models
1. **Update Model Configuration**:
   ```python
   # In agents.py
   super().__init__("your-model-name")
   ```

2. **Modify Prompts**: Customize explanation templates for your use case

3. **Adjust Parameters**: Tune temperature, max_length, etc.

### Extending Paper Formats
1. **Document Processors**: Add new processors in `document_processors.py`
2. **Format Support**: Extend supported file types
3. **Metadata Extraction**: Customize metadata parsing

### Custom UI Components
1. **Component Library**: Build reusable components in `frontend/src/components/`
2. **Styling**: Extend Tailwind configuration in `tailwind.config.js`
3. **Animations**: Add new Framer Motion animations

## Deployment

### Production Setup
1. **Environment Configuration**:
   ```bash
   # Production .env
   DEBUG=False
   LOG_LEVEL=WARNING
   MAX_FILE_SIZE_MB=100
   API_WORKERS=4
   ```

2. **Docker Deployment**:
   ```bash
   docker build -t research-explainer .
   docker run -p 8000:8000 research-explainer
   ```

3. **Nginx Configuration**:
   ```nginx
   server {
       listen 80;
       server_name your-domain.com;
       
       location / {
           proxy_pass http://localhost:3000;
       }
       
       location /api {
           proxy_pass http://localhost:8000;
       }
   }
   ```

### Scaling Considerations
- **Horizontal Scaling**: Use load balancer for multiple instances
- **GPU Acceleration**: Configure GPU for faster model inference
- **Database Optimization**: Tune vector database for large datasets
- **Caching**: Implement Redis for frequent queries

## Contributing

### Development Workflow
1. **Fork Repository**: Create your own fork
2. **Create Feature Branch**: `git checkout -b feature/amazing-feature`
3. **Follow Code Style**: Use Black and Prettier for formatting
4. **Add Tests**: Include comprehensive test coverage
5. **Submit Pull Request**: Include detailed description

### Areas for Contribution
- **New AI Models**: Integration of latest open-source models
- **Document Format Support**: Additional file type processing
- **UI/UX Improvements**: Enhanced user interface design
- **Performance Optimization**: Faster processing and better scalability
- **Documentation**: Code comments and user guides

## Troubleshooting

### Common Issues

**Model Loading Errors**:
- Check GPU memory availability
- Verify model download completion
- Ensure proper dependencies installation

**File Processing Failures**:
- Verify PDF file integrity
- Check file size limits
- Ensure proper file permissions

**Performance Issues**:
- Monitor memory usage
- Optimize batch processing
- Consider GPU acceleration

### Debug Mode
```bash
DEBUG=True python backend/main.py
```

### Logging
```bash
tail -f logs/app.log
```

## Acknowledgments

- **Open Source Models**: Hugging Face, Meta AI, Microsoft
- **Document Processing**: PyMuPDF, pdfplumber teams
- **Frontend Framework**: React and Vite communities
- **Research Community**: Academic papers and datasets

---