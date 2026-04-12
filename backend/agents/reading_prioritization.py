"""
Reading Prioritization Agent

Help researchers decide what to read and in what order:
- "Should I read this paper?" scoring based on user interests
- Estimate reading time and difficulty level
- Suggest reading order for a collection of papers
- Identify must-read sections vs skippable ones
"""

import logging
import re
import math
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper

logger = logging.getLogger(__name__)


class DifficultyLevel(Enum):
    """Paper difficulty levels"""
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class SectionImportance(Enum):
    """Section importance levels"""
    MUST_READ = "must_read"
    RECOMMENDED = "recommended"
    OPTIONAL = "optional"
    SKIPPABLE = "skippable"


@dataclass
class RelevanceScore:
    """Paper relevance score for a user"""
    overall_score: float  # 0-100
    interest_match: float  # How well it matches interests
    novelty_score: float  # How novel the content is
    impact_score: float  # Citation-based impact
    recency_score: float  # How recent
    reasoning: str
    recommendation: str  # "must read", "worth reading", "skim", "skip"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_score": round(self.overall_score, 1),
            "interest_match": round(self.interest_match, 1),
            "novelty_score": round(self.novelty_score, 1),
            "impact_score": round(self.impact_score, 1),
            "recency_score": round(self.recency_score, 1),
            "reasoning": self.reasoning,
            "recommendation": self.recommendation
        }


@dataclass
class ReadingEstimate:
    """Reading time and difficulty estimate"""
    total_minutes: int
    difficulty: DifficultyLevel
    complexity_factors: List[str]  # What makes it complex
    prerequisites: List[str]  # What you should know first
    sections_breakdown: Dict[str, int]  # Section -> minutes
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_minutes": self.total_minutes,
            "formatted_time": self._format_time(),
            "difficulty": self.difficulty.value,
            "complexity_factors": self.complexity_factors,
            "prerequisites": self.prerequisites,
            "sections_breakdown": self.sections_breakdown
        }
    
    def _format_time(self) -> str:
        hours = self.total_minutes // 60
        mins = self.total_minutes % 60
        if hours > 0:
            return f"{hours}h {mins}m"
        return f"{mins}m"


@dataclass
class PaperPriority:
    """Priority ranking for a paper in a collection"""
    paper_id: str
    title: str
    rank: int
    score: float
    reading_order_reason: str
    depends_on: List[str]  # Paper IDs to read first
    estimated_time: int  # minutes
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "rank": self.rank,
            "score": round(self.score, 1),
            "reading_order_reason": self.reading_order_reason,
            "depends_on": self.depends_on,
            "estimated_time": self.estimated_time
        }


@dataclass
class SectionAnalysis:
    """Analysis of a paper section"""
    section_name: str
    importance: SectionImportance
    estimated_minutes: int
    key_points: List[str]
    reason: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "section_name": self.section_name,
            "importance": self.importance.value,
            "estimated_minutes": self.estimated_minutes,
            "key_points": self.key_points[:3],
            "reason": self.reason
        }


@dataclass
class ReadingGuide:
    """Complete reading guide for a paper"""
    paper_id: str
    paper_title: str
    relevance: RelevanceScore
    reading_estimate: ReadingEstimate
    sections: List[SectionAnalysis]
    tldr: str
    quick_read_path: List[str]  # Sections for a quick read
    deep_read_path: List[str]  # Sections for thorough read
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "relevance": self.relevance.to_dict(),
            "reading_estimate": self.reading_estimate.to_dict(),
            "sections": [s.to_dict() for s in self.sections],
            "tldr": self.tldr,
            "quick_read_path": self.quick_read_path,
            "deep_read_path": self.deep_read_path
        }


class ReadingPrioritizationAgent(BaseAgent):
    """
    Agent for helping prioritize reading.
    
    Features:
    - Relevance scoring based on interests
    - Reading time and difficulty estimation
    - Reading order suggestions
    - Section importance analysis
    """
    
    # Average reading speeds (words per minute)
    READING_SPEEDS = {
        DifficultyLevel.BEGINNER: 200,
        DifficultyLevel.INTERMEDIATE: 150,
        DifficultyLevel.ADVANCED: 100,
        DifficultyLevel.EXPERT: 75
    }
    
    # Complexity indicators
    COMPLEXITY_INDICATORS = {
        "math_heavy": ["theorem", "proof", "lemma", "corollary", "∀", "∃", "∫", "∑", "∏"],
        "technical": ["algorithm", "implementation", "complexity", "asymptotic", "O(n)"],
        "theoretical": ["framework", "formalization", "axiom", "hypothesis"],
        "empirical": ["experiment", "benchmark", "ablation", "baseline"],
        "novel_concepts": ["we propose", "we introduce", "novel", "new approach"]
    }
    
    # Standard paper sections and their typical importance
    SECTION_IMPORTANCE = {
        "abstract": (SectionImportance.MUST_READ, 3),
        "introduction": (SectionImportance.MUST_READ, 10),
        "related work": (SectionImportance.OPTIONAL, 15),
        "background": (SectionImportance.RECOMMENDED, 10),
        "methodology": (SectionImportance.MUST_READ, 20),
        "method": (SectionImportance.MUST_READ, 20),
        "approach": (SectionImportance.MUST_READ, 20),
        "experiments": (SectionImportance.RECOMMENDED, 15),
        "results": (SectionImportance.MUST_READ, 10),
        "discussion": (SectionImportance.RECOMMENDED, 10),
        "conclusion": (SectionImportance.MUST_READ, 5),
        "future work": (SectionImportance.OPTIONAL, 5),
        "appendix": (SectionImportance.SKIPPABLE, 10),
        "references": (SectionImportance.SKIPPABLE, 0)
    }
    
    def __init__(self):
        super().__init__(name="ReadingPrioritizationAgent")
    
    def should_read(
        self,
        paper: Paper,
        user_interests: List[str],
        expertise_level: str = "intermediate"
    ) -> RelevanceScore:
        """
        Score whether a user should read this paper.
        
        Args:
            paper: Paper to analyze
            user_interests: List of user interest keywords
            expertise_level: User's expertise level
            
        Returns:
            RelevanceScore with recommendation
        """
        text = self._get_paper_text(paper)
        text_lower = text.lower()
        
        # Calculate interest match (0-100)
        interest_match = self._calculate_interest_match(text_lower, user_interests)
        
        # Calculate novelty (0-100)
        novelty_score = self._calculate_novelty(text_lower)
        
        # Calculate impact (0-100)
        impact_score = self._calculate_impact(paper)
        
        # Calculate recency (0-100)
        recency_score = self._calculate_recency(paper)
        
        # Overall score (weighted average)
        overall = (
            interest_match * 0.4 +
            novelty_score * 0.2 +
            impact_score * 0.25 +
            recency_score * 0.15
        )
        
        # Generate recommendation
        recommendation, reasoning = self._generate_recommendation(
            overall, interest_match, novelty_score, impact_score
        )
        
        return RelevanceScore(
            overall_score=overall,
            interest_match=interest_match,
            novelty_score=novelty_score,
            impact_score=impact_score,
            recency_score=recency_score,
            reasoning=reasoning,
            recommendation=recommendation
        )
    
    def estimate_reading_time(self, paper: Paper) -> ReadingEstimate:
        """
        Estimate reading time and difficulty.
        
        Args:
            paper: Paper to analyze
            
        Returns:
            ReadingEstimate with time and difficulty
        """
        text = self._get_paper_text(paper)
        
        # Count words
        word_count = len(text.split())
        
        # Determine difficulty
        difficulty, complexity_factors = self._assess_difficulty(text)
        
        # Calculate reading time
        speed = self.READING_SPEEDS[difficulty]
        base_time = word_count / speed
        
        # Add time for figures/equations
        figure_count = len(re.findall(r'Figure\s*\d+', text, re.IGNORECASE))
        equation_count = len(re.findall(r'\$[^$]+\$|\\\[|\\\(', text))
        
        extra_time = figure_count * 2 + equation_count * 1  # minutes
        total_minutes = int(base_time + extra_time)
        
        # Get prerequisites
        prerequisites = self._identify_prerequisites(text)
        
        # Section breakdown
        sections_breakdown = self._estimate_section_times(text, total_minutes)
        
        return ReadingEstimate(
            total_minutes=total_minutes,
            difficulty=difficulty,
            complexity_factors=complexity_factors,
            prerequisites=prerequisites,
            sections_breakdown=sections_breakdown
        )
    
    def suggest_reading_order(
        self,
        papers: List[Paper],
        user_interests: List[str] = None
    ) -> List[PaperPriority]:
        """
        Suggest reading order for a collection of papers.
        
        Args:
            papers: List of papers to order
            user_interests: Optional user interests for personalization
            
        Returns:
            List of PaperPriority in suggested order
        """
        if not papers:
            return []
        
        priorities = []
        
        for paper in papers:
            # Calculate base score
            text = self._get_paper_text(paper)
            
            # Get relevance if interests provided
            if user_interests:
                relevance = self.should_read(paper, user_interests)
                score = relevance.overall_score
            else:
                score = self._calculate_impact(paper)
            
            # Estimate time
            estimate = self.estimate_reading_time(paper)
            
            # Determine if this paper is foundational
            is_foundational = self._is_foundational(paper, papers)
            
            # Find dependencies (papers that should be read first)
            depends_on = self._find_dependencies(paper, papers)
            
            # Adjust score for foundational papers
            if is_foundational:
                score += 10
            
            # Generate reason
            if is_foundational:
                reason = "Foundational paper - read first for background"
            elif depends_on:
                reason = f"Read after: {', '.join(depends_on[:2])}"
            elif score > 80:
                reason = "Highly relevant to your interests"
            elif score > 60:
                reason = "Good match for your interests"
            else:
                reason = "Lower priority based on interests"
            
            priorities.append(PaperPriority(
                paper_id=paper.id,
                title=paper.title,
                rank=0,  # Will be set after sorting
                score=score,
                reading_order_reason=reason,
                depends_on=depends_on,
                estimated_time=estimate.total_minutes
            ))
        
        # Sort by score (higher first), respecting dependencies
        priorities = self._sort_by_dependencies(priorities)
        
        # Assign ranks
        for i, p in enumerate(priorities, 1):
            p.rank = i
        
        return priorities
    
    def analyze_sections(self, paper: Paper) -> List[SectionAnalysis]:
        """
        Identify must-read vs skippable sections.
        
        Args:
            paper: Paper to analyze
            
        Returns:
            List of SectionAnalysis
        """
        text = self._get_paper_text(paper)
        sections = []
        
        # Extract sections
        section_pattern = r'^(?:\d+\.?\s*)?([A-Z][a-zA-Z\s]+?)(?:\n|:)'
        matches = re.findall(section_pattern, text, re.MULTILINE)
        
        if not matches:
            # Fallback to standard sections
            matches = ["Abstract", "Introduction", "Methodology", "Results", "Conclusion"]
        
        total_estimate = self.estimate_reading_time(paper).total_minutes
        
        for section_name in matches[:10]:  # Limit to 10 sections
            section_lower = section_name.lower().strip()
            
            # Find importance and time
            for key, (importance, default_time) in self.SECTION_IMPORTANCE.items():
                if key in section_lower:
                    time_estimate = int(total_estimate * (default_time / 100))
                    
                    # Generate key points placeholder
                    key_points = self._extract_section_key_points(text, section_name)
                    
                    # Generate reason
                    if importance == SectionImportance.MUST_READ:
                        reason = "Core content - essential for understanding the paper"
                    elif importance == SectionImportance.RECOMMENDED:
                        reason = "Important context and details"
                    elif importance == SectionImportance.OPTIONAL:
                        reason = "Useful but not essential"
                    else:
                        reason = "Can be skipped unless deep reading"
                    
                    sections.append(SectionAnalysis(
                        section_name=section_name.strip(),
                        importance=importance,
                        estimated_minutes=max(time_estimate, 2),
                        key_points=key_points,
                        reason=reason
                    ))
                    break
            else:
                # Unknown section - mark as optional
                sections.append(SectionAnalysis(
                    section_name=section_name.strip(),
                    importance=SectionImportance.OPTIONAL,
                    estimated_minutes=5,
                    key_points=["See paper for details"],
                    reason="Supplementary content"
                ))
        
        return sections
    
    def generate_reading_guide(
        self,
        paper: Paper,
        user_interests: List[str] = None
    ) -> ReadingGuide:
        """
        Generate comprehensive reading guide.
        
        Args:
            paper: Paper to analyze
            user_interests: Optional user interests
            
        Returns:
            ReadingGuide with all analysis
        """
        interests = user_interests or []
        
        # Get all components
        relevance = self.should_read(paper, interests) if interests else RelevanceScore(
            overall_score=50, interest_match=50, novelty_score=50,
            impact_score=50, recency_score=50,
            reasoning="No interests provided for personalized scoring",
            recommendation="worth reading"
        )
        
        reading_estimate = self.estimate_reading_time(paper)
        sections = self.analyze_sections(paper)
        
        # Generate TL;DR
        tldr = self._generate_tldr(paper)
        
        # Quick read path (must-read sections only)
        quick_path = [
            s.section_name for s in sections
            if s.importance == SectionImportance.MUST_READ
        ]
        
        # Deep read path (all except skippable)
        deep_path = [
            s.section_name for s in sections
            if s.importance != SectionImportance.SKIPPABLE
        ]
        
        return ReadingGuide(
            paper_id=paper.id,
            paper_title=paper.title,
            relevance=relevance,
            reading_estimate=reading_estimate,
            sections=sections,
            tldr=tldr,
            quick_read_path=quick_path,
            deep_read_path=deep_path
        )
    
    def process(
        self,
        paper: Paper,
        user_interests: List[str] = None
    ) -> AgentResponse:
        """Process reading prioritization request"""
        logger.info(f"Generating reading guide for: {paper.title}")
        
        try:
            guide = self.generate_reading_guide(paper, user_interests)
            
            return AgentResponse(
                content=f"Reading guide for: {paper.title}",
                metadata=guide.to_dict(),
                sources=[paper.title],
                confidence=0.8
            )
            
        except Exception as e:
            logger.error(f"Reading guide generation failed: {e}")
            return AgentResponse(
                content=f"Failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
    
    # ===== Helper Methods =====
    
    def _get_paper_text(self, paper: Paper) -> str:
        if hasattr(paper, 'text') and paper.text:
            return paper.text
        return paper.abstract or paper.title
    
    def _calculate_interest_match(self, text: str, interests: List[str]) -> float:
        if not interests:
            return 50.0
        
        matches = sum(1 for i in interests if i.lower() in text)
        match_ratio = matches / len(interests)
        return min(100, match_ratio * 100 + 20)  # Base score of 20
    
    def _calculate_novelty(self, text: str) -> float:
        novelty_indicators = [
            "we propose", "we introduce", "novel", "new approach",
            "first", "state-of-the-art", "sota", "breakthrough"
        ]
        count = sum(1 for ind in novelty_indicators if ind in text)
        return min(100, count * 15 + 30)
    
    def _calculate_impact(self, paper: Paper) -> float:
        # Use citation count if available
        citations = getattr(paper, 'citation_count', 0) or 0
        
        # Log scale for citations
        if citations > 0:
            return min(100, math.log10(citations + 1) * 30 + 20)
        return 40.0
    
    def _calculate_recency(self, paper: Paper) -> float:
        if hasattr(paper, 'publication_date') and paper.publication_date:
            from datetime import datetime
            age_days = (datetime.now() - paper.publication_date).days
            # Newer = higher score
            return max(0, 100 - (age_days / 30))  # Lose 1 point per month
        return 50.0
    
    def _generate_recommendation(
        self,
        overall: float,
        interest: float,
        novelty: float,
        impact: float
    ) -> Tuple[str, str]:
        if overall >= 80:
            return "must read", f"Highly relevant (score: {overall:.0f}). Strong match with your interests."
        elif overall >= 60:
            return "worth reading", f"Good fit (score: {overall:.0f}). Relevant to your research area."
        elif overall >= 40:
            return "skim", f"Moderate relevance (score: {overall:.0f}). Consider skimming key sections."
        else:
            return "skip", f"Low relevance (score: {overall:.0f}). May not align with your current focus."
    
    def _assess_difficulty(self, text: str) -> Tuple[DifficultyLevel, List[str]]:
        text_lower = text.lower()
        factors = []
        score = 0
        
        for category, indicators in self.COMPLEXITY_INDICATORS.items():
            count = sum(1 for ind in indicators if ind.lower() in text_lower)
            if count >= 2:
                factors.append(category.replace("_", " ").title())
                score += 1
        
        # Check for math symbols
        math_count = len(re.findall(r'[∀∃∫∑∏∈∉⊂⊃∪∩]|\\frac|\\sum|\\int', text))
        if math_count > 5:
            factors.append("Heavy mathematical notation")
            score += 2
        
        if score <= 1:
            return DifficultyLevel.BEGINNER, factors or ["Accessible content"]
        elif score <= 2:
            return DifficultyLevel.INTERMEDIATE, factors
        elif score <= 3:
            return DifficultyLevel.ADVANCED, factors
        else:
            return DifficultyLevel.EXPERT, factors
    
    def _identify_prerequisites(self, text: str) -> List[str]:
        prerequisites = []
        text_lower = text.lower()
        
        prereq_map = {
            "transformer": "Attention mechanisms and Transformers",
            "attention": "Neural attention mechanisms",
            "backpropagation": "Neural network basics",
            "gradient": "Calculus and optimization",
            "probability": "Probability theory",
            "bayesian": "Bayesian statistics",
            "reinforcement learning": "RL fundamentals",
            "convolution": "CNN basics"
        }
        
        for keyword, prereq in prereq_map.items():
            if keyword in text_lower and prereq not in prerequisites:
                prerequisites.append(prereq)
        
        return prerequisites[:5]
    
    def _estimate_section_times(self, text: str, total: int) -> Dict[str, int]:
        times = {}
        remaining = total
        
        for section, (_, percentage) in self.SECTION_IMPORTANCE.items():
            time = int(total * percentage / 100)
            if time > 0:
                times[section.title()] = time
                remaining -= time
        
        if remaining > 0:
            times["Other"] = remaining
        
        return times
    
    def _is_foundational(self, paper: Paper, all_papers: List[Paper]) -> bool:
        # Check if this paper is cited by others in the collection
        title_lower = paper.title.lower()
        for other in all_papers:
            if other.id != paper.id:
                other_text = self._get_paper_text(other).lower()
                # Simple check - if title appears in other paper
                if title_lower[:30] in other_text:
                    return True
        return False
    
    def _find_dependencies(self, paper: Paper, all_papers: List[Paper]) -> List[str]:
        deps = []
        text = self._get_paper_text(paper).lower()
        
        for other in all_papers:
            if other.id != paper.id:
                # Check if this paper cites the other
                if other.title.lower()[:30] in text:
                    deps.append(other.id)
        
        return deps[:3]
    
    def _sort_by_dependencies(self, priorities: List[PaperPriority]) -> List[PaperPriority]:
        # Simple sort: papers with no dependencies first, then by score
        def sort_key(p):
            return (len(p.depends_on), -p.score)
        
        return sorted(priorities, key=sort_key)
    
    def _extract_section_key_points(self, text: str, section_name: str) -> List[str]:
        # Simplified extraction
        return [f"Key content from {section_name}"]
    
    def _generate_tldr(self, paper: Paper) -> str:
        if hasattr(paper, 'abstract') and paper.abstract:
            # First sentence or two
            sentences = paper.abstract.split('.')
            return '. '.join(sentences[:2]) + '.'
        return paper.title
