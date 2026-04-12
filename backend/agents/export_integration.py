"""
Export & Integration Agent

Export papers and summaries to various formats:
- Zotero/Mendeley RIS format
- BibTeX citations
- Slide decks (HTML/Markdown)
- Podcast-style audio summaries (TTS ready)
"""

import logging
import re
import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from .base import BaseAgent, AgentResponse
from ..models import Paper

logger = logging.getLogger(__name__)


@dataclass
class BibTeXEntry:
    """BibTeX citation entry"""
    entry_type: str  # article, inproceedings, etc.
    cite_key: str
    fields: Dict[str, str]
    
    def to_bibtex(self) -> str:
        """Generate BibTeX string"""
        lines = [f"@{self.entry_type}{{{self.cite_key},"]
        for key, value in self.fields.items():
            if value:
                # Escape special characters
                escaped = value.replace("{", "\\{").replace("}", "\\}")
                lines.append(f"  {key} = {{{escaped}}},")
        lines.append("}")
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "entry_type": self.entry_type,
            "cite_key": self.cite_key,
            "fields": self.fields,
            "bibtex": self.to_bibtex()
        }


@dataclass
class RISEntry:
    """RIS format entry (Zotero/Mendeley compatible)"""
    ris_type: str  # JOUR, CONF, etc.
    fields: Dict[str, List[str]]  # RIS allows multiple values
    
    def to_ris(self) -> str:
        """Generate RIS string"""
        lines = [f"TY  - {self.ris_type}"]
        for tag, values in self.fields.items():
            for value in values:
                lines.append(f"{tag}  - {value}")
        lines.append("ER  - ")
        return "\n".join(lines)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "ris_type": self.ris_type,
            "fields": self.fields,
            "ris": self.to_ris()
        }


@dataclass
class Slide:
    """A single slide in a deck"""
    title: str
    content: List[str]  # Bullet points
    notes: str
    slide_type: str  # "title", "content", "image", "conclusion"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "content": self.content,
            "notes": self.notes,
            "slide_type": self.slide_type
        }
    
    def to_markdown(self) -> str:
        """Generate markdown slide"""
        lines = [f"## {self.title}", ""]
        for item in self.content:
            lines.append(f"- {item}")
        if self.notes:
            lines.append("")
            lines.append(f"<!-- Notes: {self.notes} -->")
        return "\n".join(lines)


@dataclass
class SlideDeck:
    """Complete slide deck"""
    title: str
    author: str
    slides: List[Slide]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "author": self.author,
            "slides": [s.to_dict() for s in self.slides],
            "slide_count": len(self.slides)
        }
    
    def to_markdown(self) -> str:
        """Generate markdown presentation (Marp compatible)"""
        lines = [
            "---",
            "marp: true",
            "theme: default",
            f"title: {self.title}",
            f"author: {self.author}",
            "---",
            "",
            f"# {self.title}",
            "",
            f"*{self.author}*",
            "",
            "---",
            ""
        ]
        
        for slide in self.slides:
            lines.append(slide.to_markdown())
            lines.append("")
            lines.append("---")
            lines.append("")
        
        return "\n".join(lines)
    
    def to_html(self) -> str:
        """Generate simple HTML presentation"""
        slides_html = []
        for i, slide in enumerate(self.slides):
            content_items = "".join(f"<li>{item}</li>" for item in slide.content)
            slides_html.append(f'''
            <section class="slide" id="slide-{i+1}">
                <h2>{slide.title}</h2>
                <ul>{content_items}</ul>
            </section>
            ''')
        
        return f'''<!DOCTYPE html>
<html>
<head>
    <title>{self.title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 0; padding: 20px; }}
        .slide {{ min-height: 400px; border: 1px solid #ccc; margin: 20px 0; padding: 40px; }}
        h2 {{ color: #333; }}
        ul {{ font-size: 1.2em; line-height: 1.8; }}
    </style>
</head>
<body>
    <h1>{self.title}</h1>
    <p><em>{self.author}</em></p>
    {"".join(slides_html)}
</body>
</html>'''


@dataclass
class AudioScript:
    """Script for TTS audio summary"""
    title: str
    duration_estimate: int  # seconds
    segments: List[Dict[str, str]]  # {"type": "intro|section|conclusion", "text": "..."}
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "duration_estimate": self.duration_estimate,
            "duration_formatted": self._format_duration(),
            "segments": self.segments,
            "full_script": self.get_full_script()
        }
    
    def _format_duration(self) -> str:
        mins = self.duration_estimate // 60
        secs = self.duration_estimate % 60
        return f"{mins}:{secs:02d}"
    
    def get_full_script(self) -> str:
        """Get complete script text"""
        return " ".join(seg["text"] for seg in self.segments)


class ExportIntegrationAgent(BaseAgent):
    """
    Agent for exporting papers to various formats.
    
    Features:
    - Zotero/Mendeley RIS export
    - BibTeX citation generation
    - Slide deck creation
    - Podcast-style audio scripts
    """
    
    # RIS type mappings
    RIS_TYPES = {
        "article": "JOUR",
        "inproceedings": "CONF",
        "book": "BOOK",
        "thesis": "THES",
        "preprint": "UNPB",
        "default": "GEN"
    }
    
    def __init__(self, output_dir: str = "data/exports"):
        super().__init__(name="ExportIntegrationAgent")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def generate_bibtex(self, paper: Paper) -> BibTeXEntry:
        """
        Generate BibTeX citation for a paper.
        
        Args:
            paper: Paper object
            
        Returns:
            BibTeXEntry with citation
        """
        # Determine entry type
        entry_type = self._determine_entry_type(paper)
        
        # Generate cite key
        cite_key = self._generate_cite_key(paper)
        
        # Build fields
        fields = {
            "title": paper.title,
            "author": self._format_authors_bibtex(paper),
            "year": str(paper.publication_date.year) if hasattr(paper, 'publication_date') and paper.publication_date else "",
            "abstract": paper.abstract[:500] if paper.abstract else "",
        }
        
        # Add optional fields
        if hasattr(paper, 'doi') and paper.doi:
            fields["doi"] = paper.doi
        if hasattr(paper, 'url') and paper.url:
            fields["url"] = paper.url
        if hasattr(paper, 'journal') and paper.journal:
            fields["journal"] = paper.journal
        if hasattr(paper, 'arxiv_id') and paper.arxiv_id:
            fields["eprint"] = paper.arxiv_id
            fields["archivePrefix"] = "arXiv"
        
        return BibTeXEntry(
            entry_type=entry_type,
            cite_key=cite_key,
            fields=fields
        )
    
    def generate_ris(self, paper: Paper) -> RISEntry:
        """
        Generate RIS format (Zotero/Mendeley compatible).
        
        Args:
            paper: Paper object
            
        Returns:
            RISEntry with citation
        """
        # Determine RIS type
        ris_type = self.RIS_TYPES.get(
            self._determine_entry_type(paper),
            self.RIS_TYPES["default"]
        )
        
        fields = {
            "TI": [paper.title],
            "AB": [paper.abstract] if paper.abstract else [],
        }
        
        # Authors
        if hasattr(paper, 'authors') and paper.authors:
            fields["AU"] = paper.authors
        
        # Year
        if hasattr(paper, 'publication_date') and paper.publication_date:
            fields["PY"] = [str(paper.publication_date.year)]
            fields["DA"] = [paper.publication_date.strftime("%Y/%m/%d")]
        
        # DOI
        if hasattr(paper, 'doi') and paper.doi:
            fields["DO"] = [paper.doi]
        
        # URL
        if hasattr(paper, 'url') and paper.url:
            fields["UR"] = [paper.url]
        
        # Keywords
        if hasattr(paper, 'keywords') and paper.keywords:
            fields["KW"] = paper.keywords
        
        return RISEntry(ris_type=ris_type, fields=fields)
    
    def create_slide_deck(
        self,
        paper: Paper,
        num_slides: int = 10
    ) -> SlideDeck:
        """
        Create a slide deck summarizing the paper.
        
        Args:
            paper: Paper to summarize
            num_slides: Target number of slides
            
        Returns:
            SlideDeck with slides
        """
        slides = []
        text = self._get_paper_text(paper)
        
        # Title slide is handled in SlideDeck.to_markdown()
        
        # Slide 1: Problem & Motivation
        slides.append(Slide(
            title="Problem & Motivation",
            content=self._extract_motivation(text),
            notes="Set the context for why this work matters",
            slide_type="content"
        ))
        
        # Slide 2: Key Contributions
        slides.append(Slide(
            title="Key Contributions",
            content=self._extract_contributions(text),
            notes="What this paper adds to the field",
            slide_type="content"
        ))
        
        # Slide 3: Approach/Method
        slides.append(Slide(
            title="Proposed Approach",
            content=self._extract_method(text),
            notes="High-level description of the method",
            slide_type="content"
        ))
        
        # Slide 4: Architecture (if applicable)
        arch_points = self._extract_architecture(text)
        if arch_points:
            slides.append(Slide(
                title="Model Architecture",
                content=arch_points,
                notes="Technical details of the model",
                slide_type="content"
            ))
        
        # Slide 5: Experiments
        slides.append(Slide(
            title="Experiments",
            content=self._extract_experiments(text),
            notes="How the method was evaluated",
            slide_type="content"
        ))
        
        # Slide 6: Results
        slides.append(Slide(
            title="Key Results",
            content=self._extract_results(text),
            notes="Main findings and numbers",
            slide_type="content"
        ))
        
        # Slide 7: Limitations
        slides.append(Slide(
            title="Limitations",
            content=self._extract_limitations(text),
            notes="Honest assessment of limitations",
            slide_type="content"
        ))
        
        # Slide 8: Conclusion
        slides.append(Slide(
            title="Conclusion",
            content=self._extract_conclusion(text),
            notes="Key takeaways",
            slide_type="conclusion"
        ))
        
        # Author info
        author = paper.authors[0] if hasattr(paper, 'authors') and paper.authors else "Unknown"
        
        return SlideDeck(
            title=paper.title,
            author=author,
            slides=slides
        )
    
    def generate_audio_script(
        self,
        paper: Paper,
        target_duration: int = 300  # 5 minutes
    ) -> AudioScript:
        """
        Generate podcast-style audio script.
        
        Args:
            paper: Paper to summarize
            target_duration: Target duration in seconds
            
        Returns:
            AudioScript ready for TTS
        """
        text = self._get_paper_text(paper)
        segments = []
        
        # Intro
        author_text = ""
        if hasattr(paper, 'authors') and paper.authors:
            if len(paper.authors) == 1:
                author_text = f"by {paper.authors[0]}"
            elif len(paper.authors) == 2:
                author_text = f"by {paper.authors[0]} and {paper.authors[1]}"
            else:
                author_text = f"by {paper.authors[0]} and colleagues"
        
        segments.append({
            "type": "intro",
            "text": f"Welcome to this research paper summary. Today we're looking at '{paper.title}' {author_text}. Let's dive in."
        })
        
        # Problem statement
        segments.append({
            "type": "section",
            "text": f"First, what problem does this paper address? {self._summarize_for_audio(self._extract_motivation(text))}"
        })
        
        # Contributions
        segments.append({
            "type": "section",
            "text": f"The main contributions of this work are: {self._summarize_for_audio(self._extract_contributions(text))}"
        })
        
        # Method
        segments.append({
            "type": "section",
            "text": f"The approach taken is: {self._summarize_for_audio(self._extract_method(text))}"
        })
        
        # Results
        segments.append({
            "type": "section",
            "text": f"The key results show that: {self._summarize_for_audio(self._extract_results(text))}"
        })
        
        # Conclusion
        segments.append({
            "type": "conclusion",
            "text": f"In summary, this paper presents important advances in: {self._summarize_for_audio(self._extract_conclusion(text))}. That's all for this paper summary. Thanks for listening!"
        })
        
        # Estimate duration (approx 150 words per minute)
        total_words = sum(len(seg["text"].split()) for seg in segments)
        duration = int(total_words / 150 * 60)
        
        return AudioScript(
            title=f"Summary: {paper.title}",
            duration_estimate=duration,
            segments=segments
        )
    
    def export_collection(
        self,
        papers: List[Paper],
        format_type: str = "bibtex"
    ) -> str:
        """
        Export multiple papers to a single file.
        
        Args:
            papers: List of papers
            format_type: "bibtex" or "ris"
            
        Returns:
            Combined export string
        """
        if format_type == "bibtex":
            entries = [self.generate_bibtex(p).to_bibtex() for p in papers]
            return "\n\n".join(entries)
        elif format_type == "ris":
            entries = [self.generate_ris(p).to_ris() for p in papers]
            return "\n\n".join(entries)
        else:
            raise ValueError(f"Unknown format: {format_type}")
    
    def process(self, paper: Paper, export_type: str = "bibtex") -> AgentResponse:
        """Process export request"""
        logger.info(f"Exporting {paper.title} as {export_type}")
        
        try:
            if export_type == "bibtex":
                result = self.generate_bibtex(paper)
                content = result.to_bibtex()
            elif export_type == "ris":
                result = self.generate_ris(paper)
                content = result.to_ris()
            elif export_type == "slides":
                result = self.create_slide_deck(paper)
                content = result.to_markdown()
            elif export_type == "audio":
                result = self.generate_audio_script(paper)
                content = result.get_full_script()
            else:
                raise ValueError(f"Unknown export type: {export_type}")
            
            return AgentResponse(
                content=content,
                metadata=result.to_dict() if hasattr(result, 'to_dict') else {},
                sources=[paper.title],
                confidence=0.9
            )
            
        except Exception as e:
            logger.error(f"Export failed: {e}")
            return AgentResponse(
                content=f"Export failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    # ===== Helper Methods =====
    
    def _get_paper_text(self, paper: Paper) -> str:
        if hasattr(paper, 'text') and paper.text:
            return paper.text
        return paper.abstract or paper.title
    
    def _determine_entry_type(self, paper: Paper) -> str:
        if hasattr(paper, 'arxiv_id') and paper.arxiv_id:
            return "article"
        if hasattr(paper, 'venue') and paper.venue:
            venue_lower = paper.venue.lower()
            if any(w in venue_lower for w in ["conference", "proceedings", "workshop"]):
                return "inproceedings"
        return "article"
    
    def _generate_cite_key(self, paper: Paper) -> str:
        # FirstAuthorYear format
        author = "Unknown"
        if hasattr(paper, 'authors') and paper.authors:
            first_author = paper.authors[0]
            # Get last name
            parts = first_author.split()
            author = parts[-1] if parts else "Unknown"
        
        year = ""
        if hasattr(paper, 'publication_date') and paper.publication_date:
            year = str(paper.publication_date.year)
        
        # Clean and combine
        author = re.sub(r'[^a-zA-Z]', '', author)
        return f"{author}{year}"
    
    def _format_authors_bibtex(self, paper: Paper) -> str:
        if not hasattr(paper, 'authors') or not paper.authors:
            return "Unknown"
        return " and ".join(paper.authors)
    
    def _extract_motivation(self, text: str) -> List[str]:
        patterns = ["problem", "challenge", "limitation", "gap", "need"]
        return self._extract_points(text, patterns, 3)
    
    def _extract_contributions(self, text: str) -> List[str]:
        patterns = ["propose", "introduce", "contribute", "present", "novel"]
        return self._extract_points(text, patterns, 4)
    
    def _extract_method(self, text: str) -> List[str]:
        patterns = ["approach", "method", "technique", "algorithm", "model"]
        return self._extract_points(text, patterns, 4)
    
    def _extract_architecture(self, text: str) -> List[str]:
        patterns = ["architecture", "layer", "encoder", "decoder", "attention"]
        points = self._extract_points(text, patterns, 3)
        return points if points[0] != "See paper for details" else []
    
    def _extract_experiments(self, text: str) -> List[str]:
        patterns = ["experiment", "dataset", "benchmark", "baseline", "evaluate"]
        return self._extract_points(text, patterns, 3)
    
    def _extract_results(self, text: str) -> List[str]:
        patterns = ["achieve", "outperform", "improvement", "accuracy", "score"]
        return self._extract_points(text, patterns, 4)
    
    def _extract_limitations(self, text: str) -> List[str]:
        patterns = ["limitation", "future work", "drawback", "constraint"]
        points = self._extract_points(text, patterns, 3)
        if points[0] == "See paper for details":
            return ["Further investigation needed", "See paper for limitations"]
        return points
    
    def _extract_conclusion(self, text: str) -> List[str]:
        patterns = ["conclude", "summary", "in this paper", "demonstrated"]
        return self._extract_points(text, patterns, 3)
    
    def _extract_points(self, text: str, keywords: List[str], max_points: int) -> List[str]:
        points = []
        sentences = text.split('.')
        
        for sent in sentences:
            sent_lower = sent.lower()
            for kw in keywords:
                if kw in sent_lower and 20 < len(sent) < 200:
                    clean = sent.strip()
                    if clean and clean not in points:
                        points.append(clean)
                        break
            if len(points) >= max_points:
                break
        
        return points if points else ["See paper for details"]
    
    def _summarize_for_audio(self, points: List[str]) -> str:
        """Convert bullet points to spoken text"""
        if not points or points[0] == "See paper for details":
            return "The paper provides detailed information on this aspect."
        
        # Take first 2-3 points and make them flow
        selected = points[:3]
        if len(selected) == 1:
            return selected[0]
        elif len(selected) == 2:
            return f"{selected[0]}. Additionally, {selected[1].lower()}"
        else:
            return f"{selected[0]}. {selected[1]}. And finally, {selected[2].lower()}"
