"""
Synthesis Agent - Literature Review Generation

Combines findings from multiple papers into comprehensive literature reviews:
- Organizes papers by theme
- Identifies consensus and debates
- Traces evolution of ideas
- Generates structured reports
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime

from .base import BaseAgent, AgentResponse
from .research_planner import ResearchPlan
from ..model_manager import TaskType

logger = logging.getLogger(__name__)


@dataclass
class PaperAnalysis:
    """Analysis of a single paper for synthesis"""
    paper_id: str
    title: str
    year: Optional[int]
    key_findings: List[str]
    methodology: str
    contributions: List[str]
    limitations: List[str]
    themes: List[str]
    relevance_notes: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "year": self.year,
            "key_findings": self.key_findings,
            "methodology": self.methodology,
            "contributions": self.contributions,
            "limitations": self.limitations,
            "themes": self.themes,
            "relevance_notes": self.relevance_notes
        }


@dataclass
class LiteratureReview:
    """Complete literature review output"""
    topic: str
    generated_at: datetime
    total_papers: int
    executive_summary: str
    themes: Dict[str, List[str]]  # theme -> paper titles
    consensus_findings: List[str]
    debates: List[str]
    research_gaps: List[str]
    future_directions: List[str]
    timeline: List[Dict[str, Any]]  # Evolution over time
    markdown_content: str
    papers: List[PaperAnalysis]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "generated_at": self.generated_at.isoformat(),
            "total_papers": self.total_papers,
            "executive_summary": self.executive_summary,
            "themes": self.themes,
            "consensus_findings": self.consensus_findings,
            "debates": self.debates,
            "research_gaps": self.research_gaps,
            "future_directions": self.future_directions,
            "timeline": self.timeline,
            "markdown": self.markdown_content,
            "papers": [p.to_dict() for p in self.papers]
        }


# Prompts for synthesis
ANALYZE_PAPER_PROMPT = '''Analyze this research paper for a literature review on: "{topic}"

Paper Title: {title}
Abstract: {abstract}
Year: {year}

Extract the following:

## Key Findings
List 3-5 main findings or results

## Methodology
Briefly describe the approach/method used

## Contributions
What are the novel contributions?

## Limitations
What limitations or weaknesses are mentioned?

## Themes
What main themes/topics does this paper cover?

## Relevance
How does this relate to "{topic}"?'''


SYNTHESIZE_PROMPT = '''You are creating a comprehensive literature review on: "{topic}"

You have analyzed {paper_count} papers. Here are the summaries:

{paper_summaries}

Write a synthesized literature review that:

## Executive Summary
2-3 paragraph overview of the entire field

## Thematic Organization
Group the research into 3-5 major themes/approaches

## Consensus Findings
What do most researchers agree on?

## Ongoing Debates
Where is there disagreement or competing approaches?

## Research Gaps
What questions remain unanswered?

## Future Directions
What are promising areas for future research?

## Timeline of Evolution
How has the field evolved over time?

Make sure to:
- Cite papers by [Author, Year] format when referencing
- Highlight key contributions
- Identify trends and patterns
- Be objective and comprehensive'''


LITERATURE_REVIEW_TEMPLATE = '''# Literature Review: {topic}

**Generated:** {date}
**Papers Analyzed:** {paper_count}

---

## Executive Summary

{executive_summary}

---

{theme_sections}

---

## Consensus Findings

{consensus}

---

## Ongoing Debates & Different Approaches

{debates}

---

## Research Gaps & Open Questions

{gaps}

---

## Future Directions

{future}

---

## Evolution Over Time

{timeline}

---

## References

{references}
'''


class SynthesisAgent(BaseAgent):
    """
    Agent for synthesizing multiple paper analyses into literature reviews.
    
    Takes analyzed papers and creates:
    - Thematic organization
    - Consensus identification
    - Gap analysis
    - Comprehensive reports
    """
    
    SYSTEM_PROMPT = """You are an expert academic synthesizer creating literature reviews.
Your role is to:
1. Identify patterns and themes across multiple papers
2. Find areas of agreement and disagreement
3. Trace the evolution of ideas
4. Identify gaps in current research
5. Write clear, well-organized reviews

Be objective, thorough, and use proper academic citation style."""
    
    def __init__(self):
        super().__init__(name="SynthesisAgent")
    
    def process(
        self,
        topic: str,
        papers: List[Dict[str, Any]],
        plan: Optional[ResearchPlan] = None
    ) -> AgentResponse:
        """
        Synthesize papers into a literature review.
        
        Args:
            topic: Research topic
            papers: List of papers with title, abstract, year
            plan: Optional research plan for structure
            
        Returns:
            AgentResponse with LiteratureReview
        """
        logger.info(f"Synthesizing {len(papers)} papers on: {topic}")
        
        if not papers:
            return AgentResponse(
                content="No papers to synthesize",
                metadata={"error": "No papers provided"},
                sources=[],
                confidence=0.0
            )
        
        try:
            # Step 1: Analyze each paper
            analyses = []
            for paper in papers:
                analysis = self._analyze_paper(topic, paper)
                if analysis:
                    analyses.append(analysis)
            
            if not analyses:
                return AgentResponse(
                    content="Failed to analyze papers",
                    metadata={"error": "Paper analysis failed"},
                    sources=[],
                    confidence=0.0
                )
            
            # Step 2: Synthesize findings
            review = self._synthesize(topic, analyses, plan)
            
            return AgentResponse(
                content=review.markdown_content,
                metadata=review.to_dict(),
                sources=[a.title for a in analyses],
                confidence=0.85
            )
            
        except Exception as e:
            logger.error(f"Synthesis failed: {e}")
            return AgentResponse(
                content=f"Synthesis failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
        
        finally:
            self.cleanup()
    
    def _analyze_paper(
        self,
        topic: str,
        paper: Dict[str, Any]
    ) -> Optional[PaperAnalysis]:
        """Analyze a single paper for the review"""
        try:
            title = paper.get("title", "Unknown")
            abstract = paper.get("abstract", "")
            year = paper.get("year")
            
            if not abstract:
                # Create basic analysis without LLM
                return PaperAnalysis(
                    paper_id=paper.get("paper_id", ""),
                    title=title,
                    year=year,
                    key_findings=["See full paper for details"],
                    methodology="Not available from abstract",
                    contributions=[title],
                    limitations=[],
                    themes=self._extract_themes_simple(title),
                    relevance_notes="Related to research topic"
                )
            
            prompt = ANALYZE_PAPER_PROMPT.format(
                topic=topic,
                title=title,
                abstract=abstract,
                year=year or "Unknown"
            )
            
            response = self.generate_text(
                prompt=prompt,
                system_prompt="You are a research paper analyst. Extract key information concisely.",
                max_new_tokens=1024,
                temperature=0.3,
                task_type=TaskType.TEXT_GENERATION
            )
            
            # Parse response
            return self._parse_paper_analysis(paper, response)
            
        except Exception as e:
            logger.error(f"Paper analysis failed: {e}")
            return None
    
    def _parse_paper_analysis(
        self,
        paper: Dict[str, Any],
        response: str
    ) -> PaperAnalysis:
        """Parse LLM response into PaperAnalysis"""
        def extract_section(text: str, section: str) -> List[str]:
            import re
            pattern = rf'##\s*{section}\s*\n(.*?)(?=\n##|\Z)'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                items = []
                for line in match.group(1).strip().split('\n'):
                    line = line.strip()
                    if line.startswith(('-', '*', '•')) or (len(line) > 2 and line[0].isdigit()):
                        item = line.lstrip('-*•0123456789. ')
                        if item:
                            items.append(item)
                return items if items else [match.group(1).strip()[:200]]
            return []
        
        def extract_text(text: str, section: str) -> str:
            import re
            pattern = rf'##\s*{section}\s*\n(.*?)(?=\n##|\Z)'
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                return match.group(1).strip()[:500]
            return ""
        
        return PaperAnalysis(
            paper_id=paper.get("paper_id", ""),
            title=paper.get("title", "Unknown"),
            year=paper.get("year"),
            key_findings=extract_section(response, "Key Findings") or ["See paper"],
            methodology=extract_text(response, "Methodology") or "Not specified",
            contributions=extract_section(response, "Contributions") or [],
            limitations=extract_section(response, "Limitations") or [],
            themes=extract_section(response, "Themes") or self._extract_themes_simple(paper.get("title", "")),
            relevance_notes=extract_text(response, "Relevance") or "Relevant to topic"
        )
    
    def _extract_themes_simple(self, title: str) -> List[str]:
        """Extract simple themes from title"""
        keywords = []
        common_themes = [
            "transformer", "attention", "neural", "learning", "deep",
            "language", "model", "generation", "classification", "detection",
            "vision", "image", "text", "multimodal", "training"
        ]
        title_lower = title.lower()
        for theme in common_themes:
            if theme in title_lower:
                keywords.append(theme)
        return keywords[:5] if keywords else ["general"]
    
    def _synthesize(
        self,
        topic: str,
        analyses: List[PaperAnalysis],
        plan: Optional[ResearchPlan]
    ) -> LiteratureReview:
        """Synthesize all analyses into literature review"""
        
        # Create paper summaries for LLM
        summaries = []
        for a in analyses:
            summary = f"**{a.title}** ({a.year or 'N/A'})\n"
            summary += f"Findings: {'; '.join(a.key_findings[:3])}\n"
            summary += f"Method: {a.methodology[:100]}\n"
            summary += f"Themes: {', '.join(a.themes)}\n"
            summaries.append(summary)
        
        prompt = SYNTHESIZE_PROMPT.format(
            topic=topic,
            paper_count=len(analyses),
            paper_summaries="\n---\n".join(summaries)
        )
        
        try:
            response = self.generate_text(
                prompt=prompt,
                system_prompt=self.SYSTEM_PROMPT,
                max_new_tokens=3000,
                temperature=0.5,
                task_type=TaskType.TEXT_GENERATION
            )
            
            # Parse synthesis response
            return self._parse_synthesis(topic, analyses, response)
            
        except Exception as e:
            logger.error(f"LLM synthesis failed: {e}")
            # Fallback to structured synthesis
            return self._fallback_synthesis(topic, analyses)
    
    def _parse_synthesis(
        self,
        topic: str,
        analyses: List[PaperAnalysis],
        response: str
    ) -> LiteratureReview:
        """Parse synthesis response into LiteratureReview"""
        import re
        
        def extract_section(section: str) -> str:
            pattern = rf'##\s*{section}\s*\n(.*?)(?=\n##|\Z)'
            match = re.search(pattern, response, re.IGNORECASE | re.DOTALL)
            return match.group(1).strip() if match else ""
        
        def extract_list(section: str) -> List[str]:
            text = extract_section(section)
            items = []
            for line in text.split('\n'):
                line = line.strip()
                if line.startswith(('-', '*', '•', '1', '2', '3', '4', '5')):
                    items.append(line.lstrip('-*•0123456789. '))
            return items
        
        executive = extract_section("Executive Summary")
        themes = self._organize_by_theme(analyses)
        consensus = extract_list("Consensus Findings")
        debates = extract_list("Ongoing Debates")
        gaps = extract_list("Research Gaps")
        future = extract_list("Future Directions")
        
        # Build timeline
        timeline = self._build_timeline(analyses)
        
        # Generate markdown
        markdown = self._generate_markdown(
            topic, analyses, executive, themes,
            consensus, debates, gaps, future, timeline
        )
        
        return LiteratureReview(
            topic=topic,
            generated_at=datetime.now(),
            total_papers=len(analyses),
            executive_summary=executive or self._generate_executive(topic, analyses),
            themes=themes,
            consensus_findings=consensus or ["Multiple approaches exist"],
            debates=debates or ["Further research needed"],
            research_gaps=gaps or ["See future directions"],
            future_directions=future or ["Continue development"],
            timeline=timeline,
            markdown_content=markdown,
            papers=analyses
        )
    
    def _organize_by_theme(
        self,
        analyses: List[PaperAnalysis]
    ) -> Dict[str, List[str]]:
        """Organize papers by their themes"""
        themes = {}
        for a in analyses:
            for theme in a.themes:
                if theme not in themes:
                    themes[theme] = []
                themes[theme].append(a.title)
        return themes
    
    def _build_timeline(
        self,
        analyses: List[PaperAnalysis]
    ) -> List[Dict[str, Any]]:
        """Build evolution timeline from papers"""
        papers_by_year = {}
        for a in analyses:
            if a.year:
                if a.year not in papers_by_year:
                    papers_by_year[a.year] = []
                papers_by_year[a.year].append(a.title)
        
        timeline = []
        for year in sorted(papers_by_year.keys()):
            timeline.append({
                "year": year,
                "papers": papers_by_year[year],
                "count": len(papers_by_year[year])
            })
        return timeline
    
    def _generate_executive(
        self,
        topic: str,
        analyses: List[PaperAnalysis]
    ) -> str:
        """Generate simple executive summary"""
        return f"This literature review covers {len(analyses)} papers on {topic}, " \
               f"spanning years {min(a.year or 9999 for a in analyses)} to " \
               f"{max(a.year or 0 for a in analyses)}. " \
               f"Key themes include: {', '.join(set(t for a in analyses for t in a.themes[:2]))}."
    
    def _generate_markdown(
        self,
        topic: str,
        analyses: List[PaperAnalysis],
        executive: str,
        themes: Dict[str, List[str]],
        consensus: List[str],
        debates: List[str],
        gaps: List[str],
        future: List[str],
        timeline: List[Dict[str, Any]]
    ) -> str:
        """Generate final markdown report"""
        
        # Theme sections
        theme_sections = []
        for theme, papers in themes.items():
            section = f"## Theme: {theme.title()}\n\n"
            section += f"Papers: {', '.join(papers[:5])}"
            if len(papers) > 5:
                section += f" (+{len(papers)-5} more)"
            theme_sections.append(section)
        
        # Timeline
        timeline_text = ""
        for entry in timeline[-10:]:  # Last 10 years
            timeline_text += f"- **{entry['year']}**: {entry['count']} papers\n"
        
        # References
        references = ""
        for a in analyses:
            year_str = f" ({a.year})" if a.year else ""
            references += f"- {a.title}{year_str}\n"
        
        return LITERATURE_REVIEW_TEMPLATE.format(
            topic=topic,
            date=datetime.now().strftime("%Y-%m-%d"),
            paper_count=len(analyses),
            executive_summary=executive,
            theme_sections="\n\n".join(theme_sections) or "No themes identified",
            consensus="\n".join(f"- {c}" for c in consensus) or "- Further study needed",
            debates="\n".join(f"- {d}" for d in debates) or "- Various approaches exist",
            gaps="\n".join(f"- {g}" for g in gaps) or "- See conclusions",
            future="\n".join(f"- {f}" for f in future) or "- Continued research recommended",
            timeline=timeline_text or "Timeline not available",
            references=references
        )
    
    def _fallback_synthesis(
        self,
        topic: str,
        analyses: List[PaperAnalysis]
    ) -> LiteratureReview:
        """Create basic synthesis without LLM"""
        themes = self._organize_by_theme(analyses)
        timeline = self._build_timeline(analyses)
        
        executive = self._generate_executive(topic, analyses)
        markdown = self._generate_markdown(
            topic, analyses, executive, themes,
            ["Multiple approaches examined"],
            ["Various methodologies used"],
            ["Further research needed"],
            ["Continue development"],
            timeline
        )
        
        return LiteratureReview(
            topic=topic,
            generated_at=datetime.now(),
            total_papers=len(analyses),
            executive_summary=executive,
            themes=themes,
            consensus_findings=["Multiple approaches examined"],
            debates=["Various methodologies used"],
            research_gaps=["Further research needed"],
            future_directions=["Continue development"],
            timeline=timeline,
            markdown_content=markdown,
            papers=analyses
        )
