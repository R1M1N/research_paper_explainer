"""
Report Generator Agent - Paper Analysis Reports

Generates comprehensive reports from paper analysis:
- Summary reports combining all analysis
- Markdown export
- PDF export (optional)
- Slide deck outlines
"""

import logging
import os
from pathlib import Path
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime
import markdown
import json

from .base import BaseAgent, AgentResponse
from ..models import Paper

logger = logging.getLogger(__name__)


@dataclass
class ReportSection:
    """A section in the generated report"""
    title: str
    content: str
    level: int = 2  # Header level (## = 2)
    subsections: List['ReportSection'] = field(default_factory=list)


@dataclass
class PaperReport:
    """Complete generated report"""
    paper_id: str
    paper_title: str
    generated_at: datetime
    sections: List[ReportSection]
    markdown_content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "generated_at": self.generated_at.isoformat(),
            "sections": [self._section_to_dict(s) for s in self.sections],
            "markdown": self.markdown_content,
            "metadata": self.metadata
        }
    
    def _section_to_dict(self, section: ReportSection) -> Dict[str, Any]:
        return {
            "title": section.title,
            "content": section.content[:500] + "..." if len(section.content) > 500 else section.content,
            "level": section.level
        }


# Report templates
REPORT_TEMPLATE = '''# Paper Analysis Report: {title}

**Generated:** {date}
**Paper ID:** {paper_id}

---

## Executive Summary

{executive_summary}

---

## Paper Overview

**Title:** {title}

**Authors:** {authors}

**Abstract:**
> {abstract}

---

{main_content}

---

## Appendix

### Reference Statistics
{reference_stats}

### Generation Details
- **Analysis Date:** {date}
- **Model Used:** Research Paper Explainer v2.0
- **Paper ID:** {paper_id}
'''

SLIDE_TEMPLATE = '''# {title}
## Paper Summary Slides

---

### Slide 1: Title
# {title}
**{authors}**

---

### Slide 2: The Problem
{problem}

---

### Slide 3: Key Contributions
{contributions}

---

### Slide 4: Methodology
{methodology}

---

### Slide 5: Results
{results}

---

### Slide 6: Conclusion
{conclusion}

---

### Slide 7: Questions?
Thank you for your attention!
**Paper:** {title}
'''


class ReportGeneratorAgent(BaseAgent):
    """
    Agent for generating comprehensive paper analysis reports.
    
    Features:
    - Combine analysis from multiple agents
    - Generate formatted markdown reports
    - Export to PDF (if weasyprint available)
    - Create slide deck outlines
    """
    
    def __init__(self, output_dir: str = "data/reports"):
        super().__init__(name="ReportGeneratorAgent")
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def process(
        self,
        paper: Paper,
        explanation: Optional[str] = None,
        visual_summary: Optional[Dict] = None,
        citation_summary: Optional[Dict] = None,
        qa_insights: Optional[List[Dict]] = None
    ) -> AgentResponse:
        """
        Generate a comprehensive report for a paper.
        
        Args:
            paper: Paper to generate report for
            explanation: Generated explanation (from ExplainerAgent)
            visual_summary: Visual analysis results
            citation_summary: Citation analysis results
            qa_insights: Q&A history with common questions
            
        Returns:
            AgentResponse with generated report
        """
        logger.info(f"Generating report for: {paper.title}")
        
        try:
            # Build report sections
            sections = self._build_sections(
                paper, explanation, visual_summary, 
                citation_summary, qa_insights
            )
            
            # Generate executive summary
            executive_summary = self._generate_executive_summary(
                paper, explanation, sections
            )
            
            # Compose full markdown
            markdown_content = self._compose_markdown(
                paper, sections, executive_summary, citation_summary
            )
            
            # Create report object
            report = PaperReport(
                paper_id=paper.id,
                paper_title=paper.title,
                generated_at=datetime.now(),
                sections=sections,
                markdown_content=markdown_content,
                metadata={
                    "has_visuals": visual_summary is not None,
                    "has_citations": citation_summary is not None,
                    "section_count": len(sections)
                }
            )
            
            # Save report
            filepath = self._save_report(report)
            
            return AgentResponse(
                content=markdown_content,
                metadata={
                    **report.to_dict(),
                    "filepath": str(filepath)
                },
                sources=[f"Paper: {paper.title}"],
                confidence=0.9
            )
            
        except Exception as e:
            logger.error(f"Report generation failed: {e}")
            return AgentResponse(
                content=f"Failed to generate report: {str(e)}",
                metadata={"paper_id": paper.id, "error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    def _build_sections(
        self,
        paper: Paper,
        explanation: Optional[str],
        visual_summary: Optional[Dict],
        citation_summary: Optional[Dict],
        qa_insights: Optional[List[Dict]]
    ) -> List[ReportSection]:
        """Build report sections from analysis data"""
        sections = []
        
        # Main Explanation Section
        if explanation:
            sections.append(ReportSection(
                title="Analysis & Explanation",
                content=explanation,
                level=2
            ))
        
        # Visual Analysis Section
        if visual_summary:
            visual_content = self._format_visual_summary(visual_summary)
            sections.append(ReportSection(
                title="Visual Analysis",
                content=visual_content,
                level=2
            ))
        
        # Citation Analysis Section
        if citation_summary:
            citation_content = self._format_citation_summary(citation_summary)
            sections.append(ReportSection(
                title="Citation Landscape",
                content=citation_content,
                level=2
            ))
        
        # Q&A Insights Section
        if qa_insights:
            qa_content = self._format_qa_insights(qa_insights)
            sections.append(ReportSection(
                title="Key Questions & Answers",
                content=qa_content,
                level=2
            ))
        
        return sections
    
    def _generate_executive_summary(
        self,
        paper: Paper,
        explanation: Optional[str],
        sections: List[ReportSection]
    ) -> str:
        """Generate executive summary from paper and analysis"""
        # If we have an explanation, use its first paragraph
        if explanation:
            # Get first ~300 words
            words = explanation.split()
            if len(words) > 300:
                summary = ' '.join(words[:300]) + "..."
            else:
                summary = explanation
            return summary
        
        # Fallback to abstract
        if paper.abstract:
            return paper.abstract
        
        return "This report provides a comprehensive analysis of the research paper."
    
    def _compose_markdown(
        self,
        paper: Paper,
        sections: List[ReportSection],
        executive_summary: str,
        citation_summary: Optional[Dict]
    ) -> str:
        """Compose full markdown report from template"""
        # Format authors
        authors = ", ".join(paper.authors[:5]) if paper.authors else "Unknown"
        if paper.authors and len(paper.authors) > 5:
            authors += f" et al. ({len(paper.authors)} total)"
        
        # Format main content
        main_content_parts = []
        for section in sections:
            main_content_parts.append(f"## {section.title}\n\n{section.content}")
        main_content = "\n\n---\n\n".join(main_content_parts)
        
        # Format reference stats
        ref_stats = "No citation analysis available."
        if citation_summary:
            total_refs = citation_summary.get("total_references", 0)
            year_dist = citation_summary.get("year_distribution", {})
            ref_stats = f"- **Total References:** {total_refs}\n"
            if year_dist:
                years = list(year_dist.keys())
                if years:
                    ref_stats += f"- **Year Range:** {min(years)} - {max(years)}\n"
                    recent = sum(v for k, v in year_dist.items() if int(k) >= 2020)
                    ref_stats += f"- **Recent (2020+):** {recent}\n"
        
        # Fill template
        return REPORT_TEMPLATE.format(
            title=paper.title,
            paper_id=paper.id,
            date=datetime.now().strftime("%Y-%m-%d %H:%M"),
            authors=authors,
            abstract=paper.abstract or "No abstract available.",
            executive_summary=executive_summary,
            main_content=main_content or "No analysis content available.",
            reference_stats=ref_stats
        )
    
    def _format_visual_summary(self, visual_summary: Dict) -> str:
        """Format visual analysis for report"""
        content = []
        
        total = visual_summary.get("total_figures", 0)
        content.append(f"This paper contains **{total}** visual elements.\n")
        
        # Type distribution
        type_counts = visual_summary.get("figure_type_counts", {})
        if type_counts:
            content.append("### Figure Types")
            for fig_type, count in type_counts.items():
                content.append(f"- **{fig_type.title()}:** {count}")
            content.append("")
        
        # Overview
        overview = visual_summary.get("visual_overview", "")
        if overview:
            content.append("### Visual Highlights")
            content.append(overview)
        
        return "\n".join(content)
    
    def _format_citation_summary(self, citation_summary: Dict) -> str:
        """Format citation analysis for report"""
        content = []
        
        total = citation_summary.get("total_references", 0)
        content.append(f"This paper cites **{total}** references.\n")
        
        # Most cited
        most_cited = citation_summary.get("most_cited", [])
        if most_cited:
            content.append("### Most Frequently Cited")
            refs = citation_summary.get("references", [])
            for idx in most_cited[:3]:
                ref = next((r for r in refs if r.get("index") == idx), None)
                if ref:
                    title = ref.get("title", ref.get("raw_text", "Unknown")[:60])
                    content.append(f"- [{idx}] {title}")
            content.append("")
        
        # Key foundational
        key_citations = citation_summary.get("key_citations", [])
        if key_citations:
            content.append("### Key Foundational Works")
            refs = citation_summary.get("references", [])
            for idx in key_citations[:3]:
                ref = next((r for r in refs if r.get("index") == idx), None)
                if ref:
                    title = ref.get("title", ref.get("raw_text", "Unknown")[:60])
                    year = f" ({ref.get('year')})" if ref.get("year") else ""
                    content.append(f"- [{idx}] {title}{year}")
        
        return "\n".join(content)
    
    def _format_qa_insights(self, qa_insights: List[Dict]) -> str:
        """Format Q&A history for report"""
        content = []
        
        for i, qa in enumerate(qa_insights[:5], 1):
            question = qa.get("question", "Unknown question")
            answer = qa.get("answer", "")
            # Truncate long answers
            if len(answer) > 500:
                answer = answer[:500] + "..."
            
            content.append(f"### Q{i}: {question}")
            content.append(f"\n{answer}\n")
        
        return "\n".join(content)
    
    def _save_report(self, report: PaperReport) -> Path:
        """Save report to file"""
        filename = f"report_{report.paper_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        filepath = self.output_dir / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(report.markdown_content)
        
        logger.info(f"Report saved to: {filepath}")
        return filepath
    
    def generate_slides(self, paper: Paper, explanation: Optional[str] = None) -> str:
        """
        Generate a slide deck outline for the paper.
        
        Args:
            paper: Paper to create slides for
            explanation: Paper explanation for content
            
        Returns:
            Markdown formatted slide deck
        """
        # Extract key points from explanation or abstract
        problem = "This paper addresses..."
        contributions = "- Key contribution 1\n- Key contribution 2\n- Key contribution 3"
        methodology = "The proposed approach..."
        results = "Key findings include..."
        conclusion = "In conclusion..."
        
        if explanation:
            # Try to extract sections from explanation
            lines = explanation.split('\n')
            for i, line in enumerate(lines):
                line_lower = line.lower()
                if 'problem' in line_lower or 'address' in line_lower:
                    problem = lines[i+1] if i+1 < len(lines) else problem
                elif 'contribut' in line_lower:
                    contributions = '\n'.join(lines[i:i+4])
                elif 'method' in line_lower or 'approach' in line_lower:
                    methodology = lines[i+1] if i+1 < len(lines) else methodology
                elif 'result' in line_lower or 'find' in line_lower:
                    results = '\n'.join(lines[i:i+3])
                elif 'conclusion' in line_lower:
                    conclusion = lines[i+1] if i+1 < len(lines) else conclusion
        
        # Format authors
        authors = ", ".join(paper.authors[:3]) if paper.authors else "Authors"
        
        return SLIDE_TEMPLATE.format(
            title=paper.title,
            authors=authors,
            problem=problem,
            contributions=contributions,
            methodology=methodology,
            results=results,
            conclusion=conclusion
        )
    
    def export_html(self, report: PaperReport) -> str:
        """Convert markdown report to HTML"""
        try:
            html = markdown.markdown(
                report.markdown_content,
                extensions=['tables', 'fenced_code', 'toc']
            )
            
            # Wrap in basic HTML template
            return f'''<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{report.paper_title} - Analysis Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            color: #333;
        }}
        h1, h2, h3 {{ color: #1a1a2e; }}
        blockquote {{
            border-left: 4px solid #4a90d9;
            padding-left: 16px;
            margin-left: 0;
            color: #555;
        }}
        hr {{ border: none; border-top: 1px solid #ddd; margin: 30px 0; }}
        pre {{ background: #f5f5f5; padding: 15px; border-radius: 5px; }}
    </style>
</head>
<body>
{html}
</body>
</html>'''
        except Exception as e:
            logger.error(f"HTML export failed: {e}")
            return f"<html><body><pre>{report.markdown_content}</pre></body></html>"
