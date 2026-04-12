"""
Interactive Paper Agent - Enhanced Paper Reading Experience

Features for interactive paper exploration:
- Equation explainer: Plain-English explanations on hover
- Term glossary: Auto-extract and define technical terms
- Section navigation: Extract and navigate paper sections
- Annotation system: Highlight and save notes
"""

import logging
import re
import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pathlib import Path

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import ModelManager, TaskType

logger = logging.getLogger(__name__)


@dataclass
class EquationExplanation:
    """Plain-English explanation for an equation"""
    equation_id: str
    latex: str
    plain_english: str
    variables: Dict[str, str]  # Variable -> meaning
    context: str  # What this equation represents
    intuition: str  # Intuitive understanding
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "equation_id": self.equation_id,
            "latex": self.latex,
            "plain_english": self.plain_english,
            "variables": self.variables,
            "context": self.context,
            "intuition": self.intuition
        }


@dataclass
class GlossaryTerm:
    """A technical term with definition"""
    term: str
    definition: str
    category: str  # "concept", "method", "metric", "acronym"
    first_occurrence: int  # Page or paragraph number
    related_terms: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "term": self.term,
            "definition": self.definition,
            "category": self.category,
            "first_occurrence": self.first_occurrence,
            "related_terms": self.related_terms
        }


@dataclass
class PaperSection:
    """A section of the paper"""
    section_id: str
    title: str
    level: int  # 1 = main section, 2 = subsection, etc.
    start_position: int  # Character position
    end_position: int
    content_preview: str
    subsections: List['PaperSection']
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "section_id": self.section_id,
            "title": self.title,
            "level": self.level,
            "start_position": self.start_position,
            "end_position": self.end_position,
            "content_preview": self.content_preview[:200] if self.content_preview else "",
            "subsections": [s.to_dict() for s in self.subsections]
        }


@dataclass
class Annotation:
    """A user annotation/highlight"""
    annotation_id: str
    paper_id: str
    user_id: str
    text_selection: str
    start_offset: int
    end_offset: int
    note: str
    color: str  # Highlight color
    created_at: datetime
    tags: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "annotation_id": self.annotation_id,
            "paper_id": self.paper_id,
            "user_id": self.user_id,
            "text_selection": self.text_selection,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "note": self.note,
            "color": self.color,
            "created_at": self.created_at.isoformat(),
            "tags": self.tags
        }


@dataclass 
class Glossary:
    """Complete glossary for a paper"""
    paper_id: str
    terms: List[GlossaryTerm]
    acronyms: Dict[str, str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "terms": [t.to_dict() for t in self.terms],
            "acronyms": self.acronyms,
            "term_count": len(self.terms)
        }


class InteractivePaperAgent(BaseAgent):
    """
    Agent for interactive paper exploration features.
    
    Features:
    - Equation explanations for hover tooltips
    - Technical term extraction and glossary
    - Paper section navigation
    - Annotation management
    """
    
    # Common technical terms and acronyms in ML/AI papers
    KNOWN_TERMS = {
        "attention": "A mechanism that allows models to focus on relevant parts of the input",
        "transformer": "Neural network architecture using self-attention mechanisms",
        "embedding": "Dense vector representation of discrete tokens or concepts",
        "gradient": "Direction and rate of steepest change in a loss function",
        "backpropagation": "Algorithm for computing gradients through a neural network",
        "epoch": "One complete pass through the training dataset",
        "batch": "Subset of training data processed together",
        "learning rate": "Step size for gradient descent optimization",
        "regularization": "Technique to prevent overfitting by adding constraints",
        "dropout": "Regularization technique that randomly drops neurons during training",
        "softmax": "Function that converts logits to probability distribution",
        "cross-entropy": "Loss function measuring difference between probability distributions",
        "BERT": "Bidirectional Encoder Representations from Transformers",
        "GPT": "Generative Pre-trained Transformer",
        "MLP": "Multi-Layer Perceptron",
        "CNN": "Convolutional Neural Network",
        "RNN": "Recurrent Neural Network",
        "LSTM": "Long Short-Term Memory network",
        "GAN": "Generative Adversarial Network",
        "VAE": "Variational Autoencoder",
        "RLHF": "Reinforcement Learning from Human Feedback",
        "fine-tuning": "Adapting a pre-trained model to a specific task",
        "pre-training": "Initial training on large unlabeled data",
        "inference": "Using a trained model to make predictions",
        "latent space": "Hidden representation space learned by a model",
    }
    
    def __init__(self, annotations_dir: str = "data/annotations"):
        super().__init__(name="InteractivePaperAgent")
        self.annotations_dir = Path(annotations_dir)
        self.annotations_dir.mkdir(parents=True, exist_ok=True)
        self.model_manager = ModelManager()
        
    def explain_equation(
        self,
        equation_latex: str,
        paper_context: str = "",
        equation_id: str = ""
    ) -> EquationExplanation:
        """
        Generate plain-English explanation for an equation.
        
        Args:
            equation_latex: LaTeX representation of the equation
            paper_context: Surrounding text for context
            equation_id: Unique ID for the equation
            
        Returns:
            EquationExplanation with plain English and variable meanings
        """
        # Build prompt for LLM
        prompt = f"""Explain this mathematical equation in plain English.

Equation (LaTeX): {equation_latex}

Context from paper: {paper_context[:500] if paper_context else 'Not provided'}

Provide:
1. PLAIN_ENGLISH: A simple one-sentence explanation
2. VARIABLES: List each variable and its meaning (format: variable = meaning)
3. CONTEXT: What this equation represents or computes
4. INTUITION: An intuitive way to understand this

Format your response as:
PLAIN_ENGLISH: [explanation]
VARIABLES:
- [var1] = [meaning1]
- [var2] = [meaning2]
CONTEXT: [context]
INTUITION: [intuition]"""

        try:
            model = self.model_manager.get_model(TaskType.EXPLANATION)
            response = model.generate(prompt, max_tokens=512)
            
            # Parse response
            plain_english = ""
            variables = {}
            context = ""
            intuition = ""
            
            lines = response.strip().split('\n')
            current_section = None
            
            for line in lines:
                line = line.strip()
                if line.startswith("PLAIN_ENGLISH:"):
                    plain_english = line.replace("PLAIN_ENGLISH:", "").strip()
                    current_section = "plain"
                elif line.startswith("VARIABLES:"):
                    current_section = "variables"
                elif line.startswith("CONTEXT:"):
                    context = line.replace("CONTEXT:", "").strip()
                    current_section = "context"
                elif line.startswith("INTUITION:"):
                    intuition = line.replace("INTUITION:", "").strip()
                    current_section = "intuition"
                elif current_section == "variables" and line.startswith("-"):
                    parts = line[1:].split("=", 1)
                    if len(parts) == 2:
                        variables[parts[0].strip()] = parts[1].strip()
            
            return EquationExplanation(
                equation_id=equation_id or f"eq_{hash(equation_latex) % 10000}",
                latex=equation_latex,
                plain_english=plain_english or "Mathematical expression",
                variables=variables,
                context=context or "Part of the model formulation",
                intuition=intuition or "See the paper for details"
            )
            
        except Exception as e:
            logger.error(f"Equation explanation failed: {e}")
            return EquationExplanation(
                equation_id=equation_id or "unknown",
                latex=equation_latex,
                plain_english="Unable to explain equation",
                variables={},
                context="",
                intuition=""
            )
    
    def extract_glossary(self, paper: Paper) -> Glossary:
        """
        Extract technical terms and build a glossary.
        
        Args:
            paper: Paper object with text
            
        Returns:
            Glossary with terms and definitions
        """
        text = paper.text if hasattr(paper, 'text') and paper.text else ""
        if not text:
            text = paper.abstract or ""
        
        terms = []
        acronyms = {}
        
        # Find acronyms (pattern: full name (ACRONYM))
        acronym_pattern = r'([A-Z][a-z]+(?:\s+[A-Z]?[a-z]+)*)\s*\(([A-Z]{2,})\)'
        for match in re.finditer(acronym_pattern, text):
            full_name = match.group(1)
            acronym = match.group(2)
            acronyms[acronym] = full_name
            
            terms.append(GlossaryTerm(
                term=acronym,
                definition=f"{full_name}",
                category="acronym",
                first_occurrence=match.start(),
                related_terms=[]
            ))
        
        # Find known technical terms
        text_lower = text.lower()
        for term, definition in self.KNOWN_TERMS.items():
            if term.lower() in text_lower:
                # Find first occurrence
                pos = text_lower.find(term.lower())
                
                # Check if already added as acronym
                if term.upper() not in acronyms:
                    terms.append(GlossaryTerm(
                        term=term,
                        definition=definition,
                        category="concept" if len(term) > 4 else "acronym",
                        first_occurrence=pos,
                        related_terms=self._find_related_terms(term)
                    ))
        
        # Extract additional terms using patterns
        self._extract_defined_terms(text, terms)
        
        # Remove duplicates and sort
        seen = set()
        unique_terms = []
        for t in terms:
            if t.term.lower() not in seen:
                seen.add(t.term.lower())
                unique_terms.append(t)
        
        unique_terms.sort(key=lambda x: x.term.lower())
        
        return Glossary(
            paper_id=paper.id,
            terms=unique_terms,
            acronyms=acronyms
        )
    
    def _extract_defined_terms(self, text: str, terms: List[GlossaryTerm]):
        """Extract terms that are explicitly defined in the text"""
        # Pattern: "X is defined as" or "we define X as"
        patterns = [
            r'([A-Za-z\s]+)\s+is\s+defined\s+as\s+([^.]+)',
            r'[Ww]e\s+define\s+([A-Za-z\s]+)\s+as\s+([^.]+)',
            r'([A-Za-z\s]+)\s+refers\s+to\s+([^.]+)',
        ]
        
        for pattern in patterns:
            for match in re.finditer(pattern, text):
                term = match.group(1).strip()
                definition = match.group(2).strip()
                
                if 3 < len(term) < 50 and len(definition) > 10:
                    terms.append(GlossaryTerm(
                        term=term,
                        definition=definition[:200],
                        category="concept",
                        first_occurrence=match.start(),
                        related_terms=[]
                    ))
    
    def _find_related_terms(self, term: str) -> List[str]:
        """Find terms related to the given term"""
        term_lower = term.lower()
        related = []
        
        relations = {
            "attention": ["transformer", "query", "key", "value"],
            "transformer": ["attention", "encoder", "decoder"],
            "embedding": ["vector", "representation"],
            "gradient": ["backpropagation", "learning rate", "optimization"],
            "cnn": ["convolution", "pooling", "feature map"],
            "rnn": ["lstm", "gru", "sequence"],
        }
        
        if term_lower in relations:
            related = relations[term_lower]
        
        return related
    
    def extract_sections(self, paper: Paper) -> List[PaperSection]:
        """
        Extract paper sections for navigation.
        
        Args:
            paper: Paper object
            
        Returns:
            List of PaperSection with hierarchy
        """
        text = paper.text if hasattr(paper, 'text') and paper.text else ""
        if not text:
            return []
        
        sections = []
        
        # Patterns for section headers
        patterns = [
            # Numbered sections: "1. Introduction" or "1 Introduction"
            (r'^(\d+\.?\s*)([A-Z][A-Za-z\s]+)$', 1),
            # Subsections: "1.1 Background"
            (r'^(\d+\.\d+\.?\s*)([A-Z][A-Za-z\s]+)$', 2),
            # Named sections: "Abstract", "Introduction", etc.
            (r'^((?:Abstract|Introduction|Related Work|Methodology|Methods|Experiments|Results|Discussion|Conclusion|References|Appendix)[s]?)$', 1),
        ]
        
        lines = text.split('\n')
        current_pos = 0
        section_counter = 0
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            for pattern, level in patterns:
                match = re.match(pattern, line, re.IGNORECASE)
                if match:
                    section_counter += 1
                    
                    # Get title
                    if len(match.groups()) >= 2:
                        title = match.group(2).strip()
                    else:
                        title = match.group(1).strip()
                    
                    # Get content preview (next few lines)
                    preview_lines = lines[i+1:i+5]
                    preview = " ".join(l.strip() for l in preview_lines if l.strip())
                    
                    # Find end position (next section or end)
                    end_pos = len(text)
                    
                    sections.append(PaperSection(
                        section_id=f"sec_{section_counter}",
                        title=title,
                        level=level,
                        start_position=current_pos,
                        end_position=end_pos,
                        content_preview=preview,
                        subsections=[]
                    ))
                    break
            
            current_pos += len(line) + 1
        
        # Build hierarchy
        return self._build_section_hierarchy(sections)
    
    def _build_section_hierarchy(self, sections: List[PaperSection]) -> List[PaperSection]:
        """Build section hierarchy from flat list"""
        if not sections:
            return []
        
        result = []
        stack = []
        
        for section in sections:
            # Pop sections from stack that are at same or lower level
            while stack and stack[-1].level >= section.level:
                stack.pop()
            
            if stack:
                # Add as subsection of last item on stack
                stack[-1].subsections.append(section)
            else:
                # Top-level section
                result.append(section)
            
            stack.append(section)
        
        return result
    
    # ===== Annotation Management =====
    
    def create_annotation(
        self,
        paper_id: str,
        user_id: str,
        text_selection: str,
        start_offset: int,
        end_offset: int,
        note: str = "",
        color: str = "yellow",
        tags: List[str] = None
    ) -> Annotation:
        """
        Create a new annotation/highlight.
        
        Args:
            paper_id: ID of the paper
            user_id: User creating the annotation
            text_selection: Selected text
            start_offset: Start character position
            end_offset: End character position
            note: User's note
            color: Highlight color
            tags: Optional tags
            
        Returns:
            Created Annotation
        """
        annotation = Annotation(
            annotation_id=f"ann_{datetime.now().strftime('%Y%m%d%H%M%S')}_{hash(text_selection) % 10000}",
            paper_id=paper_id,
            user_id=user_id,
            text_selection=text_selection,
            start_offset=start_offset,
            end_offset=end_offset,
            note=note,
            color=color,
            created_at=datetime.now(),
            tags=tags or []
        )
        
        # Save annotation
        self._save_annotation(annotation)
        
        return annotation
    
    def get_annotations(
        self,
        paper_id: str,
        user_id: Optional[str] = None
    ) -> List[Annotation]:
        """Get all annotations for a paper"""
        annotations_file = self.annotations_dir / f"{paper_id}.json"
        
        if not annotations_file.exists():
            return []
        
        try:
            with open(annotations_file, 'r') as f:
                data = json.load(f)
            
            annotations = []
            for ann_data in data:
                ann = Annotation(
                    annotation_id=ann_data["annotation_id"],
                    paper_id=ann_data["paper_id"],
                    user_id=ann_data["user_id"],
                    text_selection=ann_data["text_selection"],
                    start_offset=ann_data["start_offset"],
                    end_offset=ann_data["end_offset"],
                    note=ann_data["note"],
                    color=ann_data["color"],
                    created_at=datetime.fromisoformat(ann_data["created_at"]),
                    tags=ann_data.get("tags", [])
                )
                
                if user_id is None or ann.user_id == user_id:
                    annotations.append(ann)
            
            return annotations
            
        except Exception as e:
            logger.error(f"Failed to load annotations: {e}")
            return []
    
    def update_annotation(
        self,
        annotation_id: str,
        paper_id: str,
        note: Optional[str] = None,
        color: Optional[str] = None,
        tags: Optional[List[str]] = None
    ) -> Optional[Annotation]:
        """Update an existing annotation"""
        annotations = self.get_annotations(paper_id)
        
        for ann in annotations:
            if ann.annotation_id == annotation_id:
                if note is not None:
                    ann.note = note
                if color is not None:
                    ann.color = color
                if tags is not None:
                    ann.tags = tags
                
                # Save all annotations
                self._save_all_annotations(paper_id, annotations)
                return ann
        
        return None
    
    def delete_annotation(self, annotation_id: str, paper_id: str) -> bool:
        """Delete an annotation"""
        annotations = self.get_annotations(paper_id)
        
        original_count = len(annotations)
        annotations = [a for a in annotations if a.annotation_id != annotation_id]
        
        if len(annotations) < original_count:
            self._save_all_annotations(paper_id, annotations)
            return True
        
        return False
    
    def _save_annotation(self, annotation: Annotation):
        """Save a single annotation"""
        annotations = self.get_annotations(annotation.paper_id)
        annotations.append(annotation)
        self._save_all_annotations(annotation.paper_id, annotations)
    
    def _save_all_annotations(self, paper_id: str, annotations: List[Annotation]):
        """Save all annotations for a paper"""
        annotations_file = self.annotations_dir / f"{paper_id}.json"
        
        data = [ann.to_dict() for ann in annotations]
        
        with open(annotations_file, 'w') as f:
            json.dump(data, f, indent=2)
    
    def process(self, paper: Paper, feature: str = "glossary") -> AgentResponse:
        """
        Process interactive paper feature request.
        
        Args:
            paper: Paper object
            feature: "glossary", "sections", "annotations"
            
        Returns:
            AgentResponse with requested data
        """
        logger.info(f"Interactive paper feature: {feature} for {paper.title}")
        
        try:
            if feature == "glossary":
                glossary = self.extract_glossary(paper)
                return AgentResponse(
                    content=f"Extracted {len(glossary.terms)} terms",
                    metadata=glossary.to_dict(),
                    sources=["Paper text analysis"],
                    confidence=0.8
                )
            
            elif feature == "sections":
                sections = self.extract_sections(paper)
                return AgentResponse(
                    content=f"Found {len(sections)} sections",
                    metadata={
                        "sections": [s.to_dict() for s in sections],
                        "section_count": len(sections)
                    },
                    sources=["Paper structure analysis"],
                    confidence=0.85
                )
            
            elif feature == "annotations":
                annotations = self.get_annotations(paper.id)
                return AgentResponse(
                    content=f"Retrieved {len(annotations)} annotations",
                    metadata={
                        "annotations": [a.to_dict() for a in annotations]
                    },
                    sources=["Annotation storage"],
                    confidence=1.0
                )
            
            else:
                return AgentResponse(
                    content=f"Unknown feature: {feature}",
                    metadata={},
                    sources=[],
                    confidence=0.0
                )
                
        except Exception as e:
            logger.error(f"Interactive paper feature failed: {e}")
            return AgentResponse(
                content=f"Feature failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
