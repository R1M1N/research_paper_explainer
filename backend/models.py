"""
Data models for the Research Paper Explainer system
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from datetime import datetime
import json

@dataclass
class PaperMetadata:
    """Metadata for a research paper"""
    authors: List[str] = field(default_factory=list)
    abstract: str = ""
    keywords: List[str] = field(default_factory=list)
    publication_year: Optional[int] = None
    journal: str = ""
    doi: str = ""
    page_count: int = 0
    figure_count: int = 0
    table_count: int = 0
    equation_count: int = 0

@dataclass
class PageData:
    """Data for a single page of a paper"""
    page_number: int
    text: str
    images: List[str] = field(default_factory=list)  # Image file paths
    tables: List[Dict] = field(default_factory=list)
    equations: List[str] = field(default_factory=list)
    structured_data: Optional[Dict[str, Any]] = None  # Schematron output
    markdown: Optional[str] = None  # ReaderLM output

@dataclass
class Paper:
    """Complete paper data structure"""
    paper_id: str
    title: str
    authors: List[str]
    abstract: str
    text: str
    pages: List[PageData]
    images: List[str] = field(default_factory=list)  # Extracted image file paths
    metadata: PaperMetadata = field(default_factory=PaperMetadata)
    upload_time: datetime = field(default_factory=datetime.now)
    keywords: List[str] = field(default_factory=list)
    sections: List[Dict] = field(default_factory=list)
    structured_data: Optional[Dict[str, Any]] = None  # Full paper ingredients (Schematron)
    markdown_content: Optional[str] = None  # High-fidelity markdown (ReaderLM)
    
    @property
    def id(self) -> str:
        """Alias for paper_id for compatibility"""
        return self.paper_id
    
    @classmethod
    def create(cls, id: str, **kwargs):
        """Create Paper with id instead of paper_id"""
        return cls(paper_id=id, **kwargs)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors,
            "abstract": self.abstract,
            "text": self.text[:1000] + "..." if len(self.text) > 1000 else self.text,  # Truncate for API
            "pages": [
                {
                    "page_number": page.page_number,
                    "text": page.text[:500] + "..." if len(page.text) > 500 else page.text,
                    "image_count": len(page.images),
                    "table_count": len(page.tables),
                    "equation_count": len(page.equations)
                }
                for page in self.pages
            ],
            "images": self.images,
            "metadata": {
                "keywords": self.metadata.keywords,
                "publication_year": self.metadata.publication_year,
                "journal": self.metadata.journal,
                "doi": self.metadata.doi,
                "page_count": self.metadata.page_count,
                "figure_count": self.metadata.figure_count,
                "table_count": self.metadata.table_count,
                "equation_count": self.metadata.equation_count
            },
            "upload_time": self.upload_time.isoformat()
        }

@dataclass
class ExplanationResult:
    """Result from explanation generation"""
    summary: str
    key_findings: List[str]
    methodology: str
    implications: str
    limitations: List[str] = field(default_factory=list)
    citations: List[str] = field(default_factory=list)
    confidence_score: float = 0.0

@dataclass
class DiagramAnalysis:
    """Analysis result for diagrams and figures"""
    image_path: str
    diagram_type: str
    description: str
    key_points: List[str] = field(default_factory=list)
    relationships: List[str] = field(default_factory=list)
    technical_details: str = ""
    confidence_score: float = 0.0

@dataclass
class AnalysisResult:
    """Comprehensive analysis result for a paper"""
    paper_id: str
    simple_explanation: ExplanationResult
    technical_explanation: ExplanationResult
    diagram_analysis: List[DiagramAnalysis] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "paper_id": self.paper_id,
            "simple_explanation": {
                "summary": self.simple_explanation.summary,
                "key_findings": self.simple_explanation.key_findings,
                "methodology": self.simple_explanation.methodology,
                "implications": self.simple_explanation.implications,
                "limitations": self.simple_explanation.limitations,
                "confidence_score": self.simple_explanation.confidence_score
            },
            "technical_explanation": {
                "summary": self.technical_explanation.summary,
                "key_findings": self.technical_explanation.key_findings,
                "methodology": self.technical_explanation.methodology,
                "implications": self.technical_explanation.implications,
                "limitations": self.technical_explanation.limitations,
                "citations": self.technical_explanation.citations,
                "confidence_score": self.technical_explanation.confidence_score
            },
            "diagram_analysis": [
                {
                    "image_path": analysis.image_path,
                    "diagram_type": analysis.diagram_type,
                    "description": analysis.description,
                    "key_points": analysis.key_points,
                    "relationships": analysis.relationships,
                    "technical_details": analysis.technical_details,
                    "confidence_score": analysis.confidence_score
                }
                for analysis in self.diagram_analysis
            ],
            "metadata": self.metadata
        }

@dataclass
class ComparisonDifference:
    """A specific difference between two papers"""
    category: str  # "title", "methodology", "results", "conclusions", etc.
    paper1_content: str
    paper2_content: str
    significance: str
    explanation: str

@dataclass
class ComparisonResult:
    """Result from comparing two papers"""
    paper1_id: str
    paper2_id: str
    similarities: List[str] = field(default_factory=list)
    differences: List[ComparisonDifference] = field(default_factory=list)
    complementary_aspects: List[str] = field(default_factory=list)
    conflict_points: List[str] = field(default_factory=list)
    overall_assessment: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "paper1_id": self.paper1_id,
            "paper2_id": self.paper2_id,
            "similarities": self.similarities,
            "differences": [
                {
                    "category": diff.category,
                    "paper1_content": diff.paper1_content,
                    "paper2_content": diff.paper2_content,
                    "significance": diff.significance,
                    "explanation": diff.explanation
                }
                for diff in self.differences
            ],
            "complementary_aspects": self.complementary_aspects,
            "conflict_points": self.conflict_points,
            "overall_assessment": self.overall_assessment
        }

@dataclass
class QuestionAnswer:
    """Question and answer about a paper"""
    question: str
    answer: str
    relevant_sections: List[str] = field(default_factory=list)
    confidence_score: float = 0.0
    follow_up_suggestions: List[str] = field(default_factory=list)

@dataclass
class ProcessingStatus:
    """Status information for processing pipeline"""
    paper_id: str
    stage: str  # "upload", "extraction", "analysis", "completed", "error"
    progress: float  # 0.0 to 1.0
    message: str
    timestamp: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "paper_id": self.paper_id,
            "stage": self.stage,
            "progress": self.progress,
            "message": self.message,
            "timestamp": self.timestamp.isoformat()
        }