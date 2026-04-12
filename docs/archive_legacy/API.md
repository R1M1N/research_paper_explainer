# API Documentation

## Base URL
```
http://localhost:8000
```

## Authentication
Currently, no authentication required. For production, add API keys or OAuth.

---

## Endpoints Overview

### Core Endpoints (11)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Health check |
| POST | `/upload` | Upload PDF |
| POST | `/fetch` | Fetch from URL/arXiv |
| GET | `/papers` | List all papers |
| GET | `/papers/{id}` | Get paper details |
| DELETE | `/papers/{id}` | Delete paper |
| GET | `/explain/{id}` | Get explanation |
| POST | `/qa/{id}` | Ask question |
| GET | `/figures/{id}` | Get figures |
| POST | `/compare` | Compare papers |
| POST | `/report/{id}` | Generate report |

### Search & Discovery (8)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/research/search` | Multi-source search |
| GET | `/discover/{id}/similar` | Similar papers |
| GET | `/discover/{id}/authors` | Same author papers |
| GET | `/discover/{id}/methodology` | Similar methods |
| GET | `/discover/trends/{topic}` | Research trends |

### Knowledge Graph (6)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/graph/{id}` | Citation graph |
| GET | `/graph/{id}/lineage` | Research lineage |
| GET | `/graph/{id}/extending` | Papers extending |
| GET | `/graph/{id}/challenges` | Challenging papers |
| GET | `/graph/{id}/full-lineage` | Complete lineage |
| GET | `/graph/{id}/mermaid` | Mermaid visualization |

### Diagrams (5)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/diagram/{id}/architecture` | Architecture diagram |
| POST | `/diagram/{id}/pipeline` | Pipeline diagram |
| POST | `/diagram/{id}/concepts` | Concept map |
| POST | `/diagram/{id}/simplified` | ELI5 diagram |
| POST | `/diagram/redraw` | Redraw figure |

### Equations (2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/equations/{id}` | List equations |
| POST | `/equations/explain` | Explain equation |

### Interactive Paper (7)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/interactive/{id}/glossary` | Term glossary |
| GET | `/interactive/{id}/sections` | Paper sections |
| POST | `/interactive/{id}/annotate` | Add annotation |
| GET | `/interactive/{id}/annotations` | Get annotations |
| DELETE | `/interactive/{id}/annotations/{aid}` | Delete annotation |

### Teaching (9)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/teach/{id}/scaffold` | Progressive scaffold |
| POST | `/teach/{id}/analogy` | Generate analogies |
| GET | `/teach/{id}/chunks` | Concept chunks |
| POST | `/teach/{id}/explain` | Multi-modal explain |
| GET | `/teach/{id}/eli5` | True ELI5 |
| GET | `/teach/{id}/questions` | Comprehension Q's |
| GET | `/teach/{id}/path` | Learning path |
| GET | `/teach/{id}/prereqs` | Prerequisites |
| POST | `/teach/{id}/feynman` | Feynman validation |

### Collaboration (10)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/clubs` | Create club |
| GET | `/clubs` | List clubs |
| GET | `/clubs/{id}` | Get club |
| POST | `/clubs/{id}/papers` | Add paper |
| POST | `/clubs/{id}/join` | Join club |
| POST | `/discuss/{id}` | Create thread |
| GET | `/discuss/{id}` | Get threads |
| POST | `/discuss/reply/{tid}` | Add reply |
| POST | `/expert/{id}/annotate` | Expert annotation |
| GET | `/expert/{id}/annotations` | Get expert notes |

### Export (5)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/export/{id}/bibtex` | BibTeX citation |
| GET | `/export/{id}/ris` | RIS (Zotero) |
| GET | `/export/{id}/slides` | Slide deck |
| GET | `/export/{id}/audio` | Audio script |

### Prioritization (5)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/priority/{id}/should-read` | Should read? |
| GET | `/priority/{id}/estimate` | Time/difficulty |
| POST | `/priority/order` | Reading order |
| GET | `/priority/{id}/sections` | Section importance |
| GET | `/priority/{id}/guide` | Reading guide |

### Reproduction (5)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/reproduce/{id}` | Full guide |
| GET | `/reproduce/{id}/code` | Code snippets |
| GET | `/reproduce/{id}/datasets` | Datasets |
| GET | `/reproduce/{id}/hyperparams` | Hyperparameters |
| GET | `/reproduce/{id}/checklist` | Checklist |

---

## Request/Response Examples

### Upload Paper
```bash
curl -X POST http://localhost:8000/upload \
  -F "file=@paper.pdf"
```

Response:
```json
{
  "paper_id": "abc123",
  "title": "Paper Title",
  "status": "processed"
}
```

### Get ELI5 Explanation
```bash
curl http://localhost:8000/teach/abc123/eli5
```

Response:
```json
{
  "summary": "This paper is about...",
  "key_concepts": [...],
  "analogies": [...]
}
```

### Generate Scaffold
```bash
curl -X POST http://localhost:8000/teach/abc123/scaffold \
  -H "Content-Type: application/json" \
  -d '{"level": 2}'
```

---

## Error Responses

| Status | Meaning |
|--------|---------|
| 400 | Bad request |
| 404 | Paper not found |
| 422 | Validation error |
| 500 | Internal error |

```json
{
  "detail": "Paper not found"
}
```

---

## WebSocket

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/abc123')
ws.onmessage = (event) => {
  const data = JSON.parse(event.data)
  console.log(data.stage, data.progress)
}
```
