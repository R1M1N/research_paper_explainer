"""
Writing Assistant Agent - Phase 17

AI-powered paper writing assistance:
- Literature review generation from analyzed papers
- Citation suggestions with context
- Abstract generation from drafts
- Methodology template extraction
- Results visualization generation
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum
import re
from datetime import datetime


class CitationType(Enum):
    """Types of citation suggestions."""
    BACKGROUND = "background"
    METHOD = "methodology"
    COMPARISON = "comparison"
    SUPPORT = "supporting_evidence"
    CONTRAST = "contrasting_view"


class ReviewStyle(Enum):
    """Literature review styles."""
    CHRONOLOGICAL = "chronological"
    THEMATIC = "thematic"
    METHODOLOGICAL = "methodological"
    THEORETICAL = "theoretical"


@dataclass
class CitationSuggestion:
    """A suggested citation with context."""
    paper_id: str
    paper_title: str
    authors: List[str]
    year: int
    citation_type: CitationType
    reason: str
    suggested_text: str
    relevance_score: float
    bibtex_key: str
    
    def to_dict(self) -> Dict:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "authors": self.authors,
            "year": self.year,
            "citation_type": self.citation_type.value,
            "reason": self.reason,
            "suggested_text": self.suggested_text,
            "relevance_score": self.relevance_score,
            "bibtex_key": self.bibtex_key
        }


@dataclass
class LiteratureSection:
    """A section of a literature review."""
    title: str
    content: str
    papers_cited: List[str]
    themes: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "content": self.content,
            "papers_cited": self.papers_cited,
            "themes": self.themes
        }


@dataclass
class LiteratureReview:
    """Complete literature review."""
    title: str
    introduction: str
    sections: List[LiteratureSection]
    conclusion: str
    total_papers: int
    themes_covered: List[str]
    gaps_identified: List[str]
    future_directions: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "title": self.title,
            "introduction": self.introduction,
            "sections": [s.to_dict() for s in self.sections],
            "conclusion": self.conclusion,
            "total_papers": self.total_papers,
            "themes_covered": self.themes_covered,
            "gaps_identified": self.gaps_identified,
            "future_directions": self.future_directions
        }


@dataclass
class AbstractDraft:
    """Generated abstract with versions."""
    short_version: str  # 100 words
    standard_version: str  # 150-200 words
    extended_version: str  # 250-300 words
    key_contributions: List[str]
    keywords: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "short_version": self.short_version,
            "standard_version": self.standard_version,
            "extended_version": self.extended_version,
            "key_contributions": self.key_contributions,
            "keywords": self.keywords
        }


@dataclass
class MethodologyTemplate:
    """Extracted methodology template."""
    approach_type: str
    data_collection: str
    preprocessing_steps: List[str]
    model_architecture: str
    training_procedure: str
    evaluation_metrics: List[str]
    baseline_methods: List[str]
    hyperparameters: Dict[str, Any]
    template_text: str
    
    def to_dict(self) -> Dict:
        return {
            "approach_type": self.approach_type,
            "data_collection": self.data_collection,
            "preprocessing_steps": self.preprocessing_steps,
            "model_architecture": self.model_architecture,
            "training_procedure": self.training_procedure,
            "evaluation_metrics": self.evaluation_metrics,
            "baseline_methods": self.baseline_methods,
            "hyperparameters": self.hyperparameters,
            "template_text": self.template_text
        }


@dataclass
class ChartSpec:
    """Specification for a chart."""
    chart_type: str  # bar, line, scatter, heatmap
    title: str
    x_label: str
    y_label: str
    data: Dict[str, Any]
    code: str  # matplotlib/plotly code
    
    def to_dict(self) -> Dict:
        return {
            "chart_type": self.chart_type,
            "title": self.title,
            "x_label": self.x_label,
            "y_label": self.y_label,
            "data": self.data,
            "code": self.code
        }


@dataclass
class ResultsVisualization:
    """Generated visualizations for results."""
    charts: List[ChartSpec]
    tables_markdown: List[str]
    summary_text: str
    
    def to_dict(self) -> Dict:
        return {
            "charts": [c.to_dict() for c in self.charts],
            "tables_markdown": self.tables_markdown,
            "summary_text": self.summary_text
        }


class WritingAssistantAgent:
    """
    AI-powered writing assistant for academic papers.
    
    Capabilities:
    1. Generate literature reviews from analyzed papers
    2. Suggest citations based on draft content
    3. Generate abstracts from paper drafts
    4. Extract methodology templates
    5. Create results visualizations
    """
    
    def __init__(self):
        self.name = "WritingAssistant"
        # Common academic phrases for different contexts
        self.transition_phrases = {
            "addition": ["Furthermore", "Moreover", "Additionally", "In addition"],
            "contrast": ["However", "Nevertheless", "In contrast", "On the other hand"],
            "cause": ["Therefore", "Consequently", "As a result", "Thus"],
            "example": ["For instance", "For example", "Specifically", "In particular"],
            "conclusion": ["In conclusion", "To summarize", "Overall", "In summary"]
        }
    
    def generate_literature_review(
        self,
        papers: List[Dict],
        topic: str,
        style: ReviewStyle = ReviewStyle.THEMATIC,
        max_length: int = 2000
    ) -> LiteratureReview:
        """
        Generate a literature review from multiple papers.
        
        Args:
            papers: List of paper data with title, abstract, year, authors
            topic: Main topic of the review
            style: Organization style (thematic, chronological, etc.)
            max_length: Approximate word count
            
        Returns:
            LiteratureReview with sections and citations
        """
        if not papers:
            return LiteratureReview(
                title=f"Literature Review: {topic}",
                introduction="No papers provided for review.",
                sections=[],
                conclusion="",
                total_papers=0,
                themes_covered=[],
                gaps_identified=[],
                future_directions=[]
            )
        
        # Extract themes from papers
        themes = self._extract_themes(papers)
        
        # Generate introduction
        intro = self._generate_intro(topic, papers, themes)
        
        # Generate sections based on style
        if style == ReviewStyle.CHRONOLOGICAL:
            sections = self._generate_chronological_sections(papers)
        elif style == ReviewStyle.THEMATIC:
            sections = self._generate_thematic_sections(papers, themes)
        elif style == ReviewStyle.METHODOLOGICAL:
            sections = self._generate_methodological_sections(papers)
        else:
            sections = self._generate_theoretical_sections(papers)
        
        # Generate conclusion
        conclusion = self._generate_conclusion(papers, themes)
        
        # Identify gaps
        gaps = self._identify_gaps(papers, themes)
        
        # Suggest future directions
        future = self._suggest_future_directions(papers, gaps)
        
        return LiteratureReview(
            title=f"Literature Review: {topic}",
            introduction=intro,
            sections=sections,
            conclusion=conclusion,
            total_papers=len(papers),
            themes_covered=themes[:5],
            gaps_identified=gaps[:3],
            future_directions=future[:3]
        )
    
    def _extract_themes(self, papers: List[Dict]) -> List[str]:
        """Extract common themes from papers."""
        theme_keywords = {
            "attention": ["attention", "transformer", "self-attention"],
            "deep learning": ["neural", "deep learning", "convolutional"],
            "nlp": ["language", "nlp", "text", "natural language"],
            "computer vision": ["image", "visual", "computer vision", "object"],
            "reinforcement learning": ["reinforcement", "reward", "policy"],
            "generative": ["generative", "generation", "synthesize"],
            "optimization": ["optimization", "training", "convergence"],
            "representation": ["representation", "embedding", "feature"]
        }
        
        theme_counts = {theme: 0 for theme in theme_keywords}
        
        for paper in papers:
            text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
            for theme, keywords in theme_keywords.items():
                if any(kw in text for kw in keywords):
                    theme_counts[theme] += 1
        
        # Return themes sorted by count
        return sorted(theme_counts, key=theme_counts.get, reverse=True)
    
    def _generate_intro(self, topic: str, papers: List[Dict], themes: List[str]) -> str:
        """Generate review introduction."""
        years = [p.get('year', 2020) for p in papers if p.get('year')]
        year_range = f"{min(years)}-{max(years)}" if years else "recent years"
        
        intro = f"""This literature review examines {len(papers)} papers on {topic}, spanning {year_range}. 
The reviewed works cover several key themes including {', '.join(themes[:3])}. 
This review synthesizes the current state of research, identifies common methodologies, 
and highlights gaps and opportunities for future work."""
        
        return intro.strip()
    
    def _generate_thematic_sections(self, papers: List[Dict], themes: List[str]) -> List[LiteratureSection]:
        """Generate sections organized by theme."""
        sections = []
        
        for theme in themes[:4]:
            # Find papers related to this theme
            related_papers = [
                p for p in papers 
                if theme.lower() in f"{p.get('title', '')} {p.get('abstract', '')}".lower()
            ]
            
            if not related_papers:
                continue
            
            # Generate section content
            content_parts = []
            for i, paper in enumerate(related_papers[:5]):
                authors = paper.get('authors', ['Unknown'])
                first_author = authors[0].split(',')[0] if authors else 'Unknown'
                year = paper.get('year', 'n.d.')
                
                if i == 0:
                    content_parts.append(
                        f"Research on {theme} has been advanced by several key works. "
                        f"{first_author} et al. ({year}) "
                        f"investigated {paper.get('title', 'this topic')[:50]}..."
                    )
                else:
                    transition = self.transition_phrases["addition"][i % len(self.transition_phrases["addition"])]
                    content_parts.append(
                        f"{transition}, {first_author} et al. ({year}) "
                        f"contributed to this area by examining {paper.get('title', 'related aspects')[:40]}..."
                    )
            
            sections.append(LiteratureSection(
                title=theme.title(),
                content=" ".join(content_parts),
                papers_cited=[p.get('id', '') for p in related_papers[:5]],
                themes=[theme]
            ))
        
        return sections
    
    def _generate_chronological_sections(self, papers: List[Dict]) -> List[LiteratureSection]:
        """Generate sections organized by time period."""
        # Sort by year
        sorted_papers = sorted(papers, key=lambda p: p.get('year', 2000))
        
        # Group into periods
        sections = []
        current_period = []
        current_start = None
        
        for paper in sorted_papers:
            year = paper.get('year', 2000)
            if current_start is None:
                current_start = year
            
            if year - current_start <= 3:
                current_period.append(paper)
            else:
                if current_period:
                    sections.append(self._create_period_section(current_period, current_start, year - 1))
                current_period = [paper]
                current_start = year
        
        if current_period:
            sections.append(self._create_period_section(
                current_period, 
                current_start, 
                current_period[-1].get('year', current_start)
            ))
        
        return sections
    
    def _create_period_section(self, papers: List[Dict], start: int, end: int) -> LiteratureSection:
        """Create a section for a time period."""
        title = f"Developments {start}-{end}" if start != end else f"Work in {start}"
        
        content_parts = [f"During this period, {len(papers)} notable contributions emerged."]
        for paper in papers[:3]:
            authors = paper.get('authors', ['Unknown'])
            first_author = authors[0].split(',')[0] if authors else 'Unknown'
            content_parts.append(f"{first_author} et al. presented work on {paper.get('title', 'this topic')[:40]}...")
        
        return LiteratureSection(
            title=title,
            content=" ".join(content_parts),
            papers_cited=[p.get('id', '') for p in papers],
            themes=self._extract_themes(papers)[:2]
        )
    
    def _generate_methodological_sections(self, papers: List[Dict]) -> List[LiteratureSection]:
        """Generate sections organized by methodology."""
        method_categories = {
            "Supervised Learning": ["supervised", "classification", "regression"],
            "Unsupervised Learning": ["unsupervised", "clustering", "dimensionality"],
            "Deep Learning": ["neural", "deep", "convolutional", "transformer"],
            "Reinforcement Learning": ["reinforcement", "reward", "agent"]
        }
        
        sections = []
        for method, keywords in method_categories.items():
            related = [
                p for p in papers
                if any(kw in f"{p.get('title', '')} {p.get('abstract', '')}".lower() for kw in keywords)
            ]
            
            if related:
                sections.append(LiteratureSection(
                    title=method,
                    content=f"Several works employ {method.lower()} approaches. " +
                           " ".join([f"{p.get('authors', ['Unknown'])[0].split(',')[0]} et al. " 
                                   for p in related[:3]]),
                    papers_cited=[p.get('id', '') for p in related],
                    themes=[method.lower()]
                ))
        
        return sections
    
    def _generate_theoretical_sections(self, papers: List[Dict]) -> List[LiteratureSection]:
        """Generate sections organized by theoretical framework."""
        return self._generate_thematic_sections(papers, self._extract_themes(papers))
    
    def _generate_conclusion(self, papers: List[Dict], themes: List[str]) -> str:
        """Generate review conclusion."""
        return f"""In summary, this review examined {len(papers)} works across {len(themes)} major themes. 
The literature demonstrates significant progress in {themes[0] if themes else 'this field'}, 
while highlighting opportunities for further research in emerging areas."""
    
    def _identify_gaps(self, papers: List[Dict], themes: List[str]) -> List[str]:
        """Identify research gaps."""
        gaps = [
            "Limited cross-domain evaluation",
            "Lack of standardized benchmarks",
            "Need for more interpretability studies",
            "Scalability to larger datasets"
        ]
        return gaps
    
    def _suggest_future_directions(self, papers: List[Dict], gaps: List[str]) -> List[str]:
        """Suggest future research directions."""
        directions = [
            "Integration of multiple modalities",
            "Development of more efficient architectures",
            "Application to real-world scenarios",
            "Addressing ethical considerations"
        ]
        return directions
    
    def suggest_citations(
        self,
        draft_text: str,
        available_papers: List[Dict],
        max_suggestions: int = 5
    ) -> List[CitationSuggestion]:
        """
        Suggest relevant citations for a draft.
        
        Args:
            draft_text: The draft text needing citations
            available_papers: Papers available to cite
            max_suggestions: Maximum number of suggestions
            
        Returns:
            List of citation suggestions with context
        """
        suggestions = []
        
        # Extract key phrases from draft
        key_phrases = self._extract_key_phrases(draft_text)
        
        for paper in available_papers:
            paper_text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
            
            # Calculate relevance
            matches = sum(1 for phrase in key_phrases if phrase.lower() in paper_text)
            if matches == 0:
                continue
            
            relevance = matches / len(key_phrases) if key_phrases else 0
            
            # Determine citation type
            citation_type = self._determine_citation_type(draft_text, paper)
            
            # Generate suggestion
            authors = paper.get('authors', ['Unknown'])
            first_author = authors[0].split(',')[0] if authors else 'Unknown'
            year = paper.get('year', 'n.d.')
            
            bibtex_key = f"{first_author.lower().replace(' ', '')}{year}"
            
            suggestions.append(CitationSuggestion(
                paper_id=paper.get('id', ''),
                paper_title=paper.get('title', 'Unknown'),
                authors=authors,
                year=year if isinstance(year, int) else 2020,
                citation_type=citation_type,
                reason=f"Matches {matches} key concepts in your draft",
                suggested_text=f"({first_author} et al., {year})",
                relevance_score=relevance,
                bibtex_key=bibtex_key
            ))
        
        # Sort by relevance and return top suggestions
        suggestions.sort(key=lambda x: x.relevance_score, reverse=True)
        return suggestions[:max_suggestions]
    
    def _extract_key_phrases(self, text: str) -> List[str]:
        """Extract key phrases from text."""
        # Simple extraction - in production, use NLP
        words = text.lower().split()
        # Filter common words
        stopwords = {'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
                    'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could',
                    'should', 'may', 'might', 'must', 'shall', 'can', 'need', 'dare',
                    'ought', 'used', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
                    'from', 'as', 'into', 'through', 'during', 'before', 'after',
                    'above', 'below', 'between', 'under', 'again', 'further', 'then'}
        
        key_words = [w for w in words if w not in stopwords and len(w) > 3]
        return list(set(key_words))[:20]
    
    def _determine_citation_type(self, draft: str, paper: Dict) -> CitationType:
        """Determine the type of citation needed."""
        draft_lower = draft.lower()
        
        if any(word in draft_lower for word in ['background', 'introduction', 'overview']):
            return CitationType.BACKGROUND
        elif any(word in draft_lower for word in ['method', 'approach', 'technique']):
            return CitationType.METHOD
        elif any(word in draft_lower for word in ['compare', 'baseline', 'versus']):
            return CitationType.COMPARISON
        elif any(word in draft_lower for word in ['however', 'contrast', 'unlike']):
            return CitationType.CONTRAST
        else:
            return CitationType.SUPPORT
    
    def generate_abstract(
        self,
        draft_text: str,
        paper_type: str = "research"
    ) -> AbstractDraft:
        """
        Generate abstract versions from a paper draft.
        
        Args:
            draft_text: The paper draft content
            paper_type: Type of paper (research, review, method)
            
        Returns:
            AbstractDraft with multiple versions
        """
        # Extract key information
        key_points = self._extract_abstract_points(draft_text)
        
        # Generate different length versions
        short = self._generate_short_abstract(key_points)
        standard = self._generate_standard_abstract(key_points, draft_text)
        extended = self._generate_extended_abstract(key_points, draft_text)
        
        # Extract contributions
        contributions = self._extract_contributions(draft_text)
        
        # Extract keywords
        keywords = self._extract_keywords(draft_text)
        
        return AbstractDraft(
            short_version=short,
            standard_version=standard,
            extended_version=extended,
            key_contributions=contributions,
            keywords=keywords
        )
    
    def _extract_abstract_points(self, text: str) -> Dict[str, str]:
        """Extract key points for abstract."""
        points = {
            "problem": "",
            "approach": "",
            "results": "",
            "conclusion": ""
        }
        
        # Simple heuristic extraction
        sentences = text.split('.')
        
        for sentence in sentences[:10]:
            lower = sentence.lower()
            if any(w in lower for w in ['problem', 'challenge', 'issue', 'address']):
                points["problem"] = sentence.strip() + "."
            elif any(w in lower for w in ['propose', 'present', 'introduce', 'method']):
                points["approach"] = sentence.strip() + "."
            elif any(w in lower for w in ['result', 'show', 'demonstrate', 'achieve']):
                points["results"] = sentence.strip() + "."
            elif any(w in lower for w in ['conclude', 'summary', 'future']):
                points["conclusion"] = sentence.strip() + "."
        
        return points
    
    def _generate_short_abstract(self, points: Dict[str, str]) -> str:
        """Generate ~100 word abstract."""
        parts = []
        if points["problem"]:
            parts.append(points["problem"][:100])
        if points["approach"]:
            parts.append(points["approach"][:100])
        if points["results"]:
            parts.append(points["results"][:100])
        
        return " ".join(parts) if parts else "This paper presents a novel approach to address key challenges in the field."
    
    def _generate_standard_abstract(self, points: Dict[str, str], full_text: str) -> str:
        """Generate 150-200 word abstract."""
        parts = []
        for key in ["problem", "approach", "results", "conclusion"]:
            if points[key]:
                parts.append(points[key])
        
        abstract = " ".join(parts)
        
        # Ensure proper length
        words = abstract.split()
        if len(words) > 200:
            abstract = " ".join(words[:200]) + "..."
        elif len(words) < 150:
            abstract += " Our experiments validate the effectiveness of the proposed approach."
        
        return abstract
    
    def _generate_extended_abstract(self, points: Dict[str, str], full_text: str) -> str:
        """Generate 250-300 word abstract."""
        standard = self._generate_standard_abstract(points, full_text)
        
        # Add more detail
        extended = standard + " " + (
            "We conduct comprehensive experiments on standard benchmarks. "
            "The results demonstrate significant improvements over existing methods. "
            "We provide thorough analysis and ablation studies to validate our approach. "
            "Code and models will be made available for reproducibility."
        )
        
        return extended
    
    def _extract_contributions(self, text: str) -> List[str]:
        """Extract key contributions."""
        contributions = []
        
        # Look for contribution patterns
        patterns = [
            r'contribution[s]?.*?[:•\-](.*?)(?:\.|$)',
            r'we propose (.*?)(?:\.|$)',
            r'we introduce (.*?)(?:\.|$)',
            r'our main contribution[s]? (.*?)(?:\.|$)'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text.lower(), re.IGNORECASE)
            contributions.extend([m.strip() for m in matches])
        
        if not contributions:
            contributions = [
                "Novel approach to the problem",
                "Comprehensive experimental evaluation",
                "State-of-the-art results on benchmarks"
            ]
        
        return contributions[:5]
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract keywords from text."""
        # Technical keywords to look for
        tech_keywords = [
            "deep learning", "neural network", "transformer", "attention",
            "reinforcement learning", "natural language", "computer vision",
            "generative", "classification", "detection", "segmentation",
            "optimization", "embedding", "representation"
        ]
        
        text_lower = text.lower()
        found = [kw for kw in tech_keywords if kw in text_lower]
        
        return found[:5] if found else ["machine learning", "deep learning"]
    
    def extract_methodology_template(self, paper: Dict) -> MethodologyTemplate:
        """
        Extract a reusable methodology template from a paper.
        
        Args:
            paper: Paper data with text content
            
        Returns:
            MethodologyTemplate with extracted components
        """
        text = paper.get('text', paper.get('abstract', ''))
        
        # Extract components
        approach = self._extract_approach_type(text)
        data = self._extract_data_collection(text)
        preprocess = self._extract_preprocessing(text)
        architecture = self._extract_architecture(text)
        training = self._extract_training(text)
        metrics = self._extract_metrics(text)
        baselines = self._extract_baselines(text)
        hyperparams = self._extract_hyperparameters(text)
        
        # Generate template text
        template = self._generate_template_text(
            approach, data, preprocess, architecture, training, metrics
        )
        
        return MethodologyTemplate(
            approach_type=approach,
            data_collection=data,
            preprocessing_steps=preprocess,
            model_architecture=architecture,
            training_procedure=training,
            evaluation_metrics=metrics,
            baseline_methods=baselines,
            hyperparameters=hyperparams,
            template_text=template
        )
    
    def _extract_approach_type(self, text: str) -> str:
        """Identify the approach type."""
        text_lower = text.lower()
        
        if "supervised" in text_lower:
            return "Supervised Learning"
        elif "unsupervised" in text_lower:
            return "Unsupervised Learning"
        elif "reinforcement" in text_lower:
            return "Reinforcement Learning"
        elif "self-supervised" in text_lower:
            return "Self-Supervised Learning"
        elif "semi-supervised" in text_lower:
            return "Semi-Supervised Learning"
        else:
            return "Deep Learning"
    
    def _extract_data_collection(self, text: str) -> str:
        """Extract data collection method."""
        patterns = [
            r'dataset[s]?\s+(?:include|contain|consist)[s]?\s+(.*?)(?:\.|$)',
            r'we\s+(?:use|collect|gather)\s+(.*?)(?:dataset|data)',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text.lower())
            if match:
                return match.group(1).strip()
        
        return "Standard benchmark datasets"
    
    def _extract_preprocessing(self, text: str) -> List[str]:
        """Extract preprocessing steps."""
        steps = []
        preprocessing_keywords = [
            "normalize", "tokenize", "augment", "resize", "crop",
            "clean", "filter", "transform", "encode", "embed"
        ]
        
        for kw in preprocessing_keywords:
            if kw in text.lower():
                steps.append(kw.capitalize() + " data")
        
        return steps if steps else ["Data normalization", "Standard preprocessing"]
    
    def _extract_architecture(self, text: str) -> str:
        """Extract model architecture."""
        architectures = [
            "Transformer", "CNN", "RNN", "LSTM", "GRU", "ResNet",
            "BERT", "GPT", "ViT", "U-Net", "GAN", "VAE"
        ]
        
        for arch in architectures:
            if arch.lower() in text.lower():
                return f"{arch}-based architecture"
        
        return "Neural network architecture"
    
    def _extract_training(self, text: str) -> str:
        """Extract training procedure."""
        if "adam" in text.lower():
            return "Adam optimizer with learning rate scheduling"
        elif "sgd" in text.lower():
            return "SGD optimizer with momentum"
        else:
            return "Standard training procedure with validation-based early stopping"
    
    def _extract_metrics(self, text: str) -> List[str]:
        """Extract evaluation metrics."""
        metrics = []
        metric_keywords = [
            "accuracy", "precision", "recall", "f1", "auc", "bleu",
            "rouge", "perplexity", "loss", "mse", "mae", "iou"
        ]
        
        for metric in metric_keywords:
            if metric in text.lower():
                metrics.append(metric.upper() if len(metric) <= 4 else metric.capitalize())
        
        return metrics if metrics else ["Accuracy", "F1-Score"]
    
    def _extract_baselines(self, text: str) -> List[str]:
        """Extract baseline methods."""
        baselines = []
        baseline_patterns = [
            r'(?:compare|baseline)[s]?\s+(?:include|are|with)\s+(.*?)(?:\.|$)',
            r'(?:against|versus)\s+(.*?)(?:\.|$)'
        ]
        
        for pattern in baseline_patterns:
            match = re.search(pattern, text.lower())
            if match:
                baselines.append(match.group(1).strip())
        
        return baselines if baselines else ["State-of-the-art methods"]
    
    def _extract_hyperparameters(self, text: str) -> Dict[str, Any]:
        """Extract hyperparameters."""
        hyperparams = {}
        
        # Learning rate
        lr_match = re.search(r'learning\s+rate\s*[=:]\s*([\d.e-]+)', text.lower())
        if lr_match:
            hyperparams['learning_rate'] = lr_match.group(1)
        
        # Batch size
        batch_match = re.search(r'batch\s+size\s*[=:]\s*(\d+)', text.lower())
        if batch_match:
            hyperparams['batch_size'] = int(batch_match.group(1))
        
        # Epochs
        epoch_match = re.search(r'(\d+)\s+epoch[s]?', text.lower())
        if epoch_match:
            hyperparams['epochs'] = int(epoch_match.group(1))
        
        return hyperparams if hyperparams else {'learning_rate': '1e-4', 'batch_size': 32}
    
    def _generate_template_text(
        self, approach: str, data: str, preprocess: List[str],
        architecture: str, training: str, metrics: List[str]
    ) -> str:
        """Generate a methodology template text."""
        template = f"""## Methodology Template

### Approach
This work employs a {approach} approach.

### Data
{data}

### Preprocessing
{chr(10).join(f'- {step}' for step in preprocess)}

### Model Architecture
{architecture}

### Training
{training}

### Evaluation
Metrics: {', '.join(metrics)}
"""
        return template
    
    def visualize_results(
        self,
        data: Dict[str, Any],
        chart_types: List[str] = None
    ) -> ResultsVisualization:
        """
        Generate visualizations for experimental results.
        
        Args:
            data: Results data (metrics, comparisons, etc.)
            chart_types: Requested chart types
            
        Returns:
            ResultsVisualization with charts and tables
        """
        if chart_types is None:
            chart_types = ["bar"]
        
        charts = []
        tables = []
        
        # Generate charts based on data structure
        if "comparison" in data:
            charts.append(self._create_comparison_chart(data["comparison"]))
        
        if "metrics" in data:
            charts.append(self._create_metrics_chart(data["metrics"]))
        
        if "ablation" in data:
            tables.append(self._create_ablation_table(data["ablation"]))
        
        # Generate summary
        summary = self._generate_results_summary(data)
        
        return ResultsVisualization(
            charts=charts,
            tables_markdown=tables,
            summary_text=summary
        )
    
    def _create_comparison_chart(self, data: Dict) -> ChartSpec:
        """Create a comparison bar chart."""
        code = '''import matplotlib.pyplot as plt

methods = {methods}
scores = {scores}

plt.figure(figsize=(10, 6))
plt.bar(methods, scores, color='steelblue')
plt.xlabel('Methods')
plt.ylabel('Score')
plt.title('Method Comparison')
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig('comparison.png')
'''.format(
            methods=list(data.keys()),
            scores=list(data.values())
        )
        
        return ChartSpec(
            chart_type="bar",
            title="Method Comparison",
            x_label="Methods",
            y_label="Score",
            data=data,
            code=code
        )
    
    def _create_metrics_chart(self, data: Dict) -> ChartSpec:
        """Create a metrics radar/bar chart."""
        code = '''import matplotlib.pyplot as plt

metrics = {metrics}
values = {values}

plt.figure(figsize=(8, 6))
plt.barh(metrics, values, color='coral')
plt.xlabel('Value')
plt.title('Performance Metrics')
plt.tight_layout()
plt.savefig('metrics.png')
'''.format(
            metrics=list(data.keys()),
            values=list(data.values())
        )
        
        return ChartSpec(
            chart_type="bar",
            title="Performance Metrics",
            x_label="Value",
            y_label="Metric",
            data=data,
            code=code
        )
    
    def _create_ablation_table(self, data: Dict) -> str:
        """Create an ablation study table in markdown."""
        headers = ["Component"] + list(data.get("metrics", ["Score"]))
        rows = []
        
        for component, values in data.get("components", {}).items():
            row = [component] + [str(v) for v in values]
            rows.append("| " + " | ".join(row) + " |")
        
        header_row = "| " + " | ".join(headers) + " |"
        separator = "| " + " | ".join(["---"] * len(headers)) + " |"
        
        return "\n".join([header_row, separator] + rows)
    
    def _generate_results_summary(self, data: Dict) -> str:
        """Generate a text summary of results."""
        parts = ["The experimental results demonstrate the effectiveness of our approach."]
        
        if "best_score" in data:
            parts.append(f"Our method achieves a best score of {data['best_score']}.")
        
        if "improvement" in data:
            parts.append(f"This represents an improvement of {data['improvement']} over baselines.")
        
        return " ".join(parts)
