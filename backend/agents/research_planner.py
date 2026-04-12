"""
Research Planner Agent - Topic Decomposition & Research Strategy

Breaks down complex research topics into:
- Specific sub-questions to investigate
- Report outline/structure
- Optimized search queries for academic databases
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import re

from .base import BaseAgent, AgentResponse
from ..model_manager import TaskType

logger = logging.getLogger(__name__)


class ResearchScope(Enum):
    """Scope of the research"""
    NARROW = "narrow"       # Focused, specific topic
    MEDIUM = "medium"       # Balanced breadth and depth
    BROAD = "broad"         # Wide-ranging literature review


@dataclass
class ResearchPlan:
    """Complete research plan for a topic"""
    topic: str
    main_question: str
    sub_questions: List[str]
    outline: List[str]
    search_queries: List[str]
    scope: ResearchScope
    estimated_papers: int
    keywords: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "main_question": self.main_question,
            "sub_questions": self.sub_questions,
            "outline": self.outline,
            "search_queries": self.search_queries,
            "scope": self.scope.value,
            "estimated_papers": self.estimated_papers,
            "keywords": self.keywords
        }


# Prompt templates for research planning
DECOMPOSITION_PROMPT = '''You are a research planning assistant. Your task is to help decompose a research topic into a structured research plan.

Given the research topic: "{topic}"

Please provide:

## Main Research Question
Formulate the core question this research will answer.

## Sub-Questions (5-8)
List specific sub-questions that together will comprehensively address the main question. Each should be:
- Specific and answerable
- Cover different aspects of the topic
- Progressively build understanding

## Report Outline
Create an outline for the final literature review report:
1. Introduction
2. Background
3. [Topic-specific sections]
...
N. Conclusion & Future Directions

## Search Queries (8-12)
Generate search queries optimized for academic databases (arXiv, Google Scholar, Semantic Scholar).
Use quotes for exact phrases, AND/OR operators, and year filters.

## Keywords
List 5-10 key terms and concepts related to this topic.

Format your response with clear markdown headers.'''


class ResearchPlannerAgent(BaseAgent):
    """
    Agent for planning and structuring research investigations.
    
    Takes a research topic and produces:
    - Decomposed sub-questions
    - Report outline
    - Optimized search queries
    - Keyword list
    
    This is the first step in the deep research workflow.
    """
    
    SYSTEM_PROMPT = """You are an expert research planner specializing in academic literature review. 
Your role is to:
1. Decompose broad topics into specific, answerable questions
2. Create logical report structures
3. Generate effective search queries for academic databases
4. Identify key terminology and concepts

Be thorough, systematic, and think like a PhD researcher planning a literature review."""
    
    def __init__(self):
        super().__init__(name="ResearchPlannerAgent")
    
    def process(
        self,
        topic: str,
        scope: ResearchScope = ResearchScope.MEDIUM,
        max_papers: int = 15
    ) -> AgentResponse:
        """
        Create a comprehensive research plan for a topic.
        
        Args:
            topic: Research topic to investigate
            scope: How broad the research should be
            max_papers: Maximum papers to analyze
            
        Returns:
            AgentResponse with ResearchPlan
        """
        logger.info(f"Planning research for topic: {topic}")
        
        try:
            # Generate the research plan using LLM
            prompt = DECOMPOSITION_PROMPT.format(topic=topic)
            
            response = self.generate_text(
                prompt=prompt,
                system_prompt=self.SYSTEM_PROMPT,
                max_new_tokens=2048,
                temperature=0.7,
                task_type=TaskType.REASONING
            )
            
            # Parse the response into structured plan
            plan = self._parse_response(topic, response, scope, max_papers)
            
            return AgentResponse(
                content=response,
                metadata=plan.to_dict(),
                sources=["LLM-generated research plan"],
                confidence=0.85
            )
            
        except Exception as e:
            logger.error(f"Research planning failed: {e}")
            # Fallback to basic plan
            plan = self._create_fallback_plan(topic, scope, max_papers)
            return AgentResponse(
                content=f"Generated basic research plan for: {topic}",
                metadata=plan.to_dict(),
                sources=[],
                confidence=0.5
            )
        
        finally:
            self.cleanup()
    
    def _parse_response(
        self,
        topic: str,
        response: str,
        scope: ResearchScope,
        max_papers: int
    ) -> ResearchPlan:
        """Parse LLM response into structured ResearchPlan"""
        
        # Extract main question
        main_question = self._extract_section(response, "Main Research Question")
        if not main_question:
            main_question = f"What are the key aspects of {topic}?"
        
        # Extract sub-questions
        sub_questions = self._extract_list_section(response, "Sub-Questions")
        if len(sub_questions) < 3:
            sub_questions = self._generate_default_questions(topic)
        
        # Extract outline
        outline = self._extract_list_section(response, "Report Outline")
        if len(outline) < 3:
            outline = self._generate_default_outline(topic)
        
        # Extract search queries
        search_queries = self._extract_list_section(response, "Search Queries")
        if len(search_queries) < 3:
            search_queries = self._generate_search_queries(topic)
        
        # Extract keywords
        keywords = self._extract_list_section(response, "Keywords")
        if len(keywords) < 3:
            keywords = self._extract_keywords_from_topic(topic)
        
        return ResearchPlan(
            topic=topic,
            main_question=main_question,
            sub_questions=sub_questions[:10],  # Limit
            outline=outline[:15],
            search_queries=search_queries[:15],
            scope=scope,
            estimated_papers=max_papers,
            keywords=keywords[:10]
        )
    
    def _extract_section(self, text: str, section_name: str) -> str:
        """Extract text content under a section header"""
        pattern = rf'##\s*{section_name}\s*\n(.*?)(?=\n##|\Z)'
        match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""
    
    def _extract_list_section(self, text: str, section_name: str) -> List[str]:
        """Extract list items from a section"""
        section_text = self._extract_section(text, section_name)
        if not section_text:
            return []
        
        items = []
        for line in section_text.split('\n'):
            line = line.strip()
            # Match numbered items (1., 2., etc) or bullet points (-, *, •)
            if re.match(r'^(\d+\.|\-|\*|•)\s*', line):
                item = re.sub(r'^(\d+\.|\-|\*|•)\s*', '', line).strip()
                if item and len(item) > 5:  # Minimum length
                    items.append(item)
        
        return items
    
    def _generate_default_questions(self, topic: str) -> List[str]:
        """Generate default sub-questions for a topic"""
        return [
            f"What is the current state of research on {topic}?",
            f"What are the main approaches/methods used in {topic}?",
            f"What are the key findings and contributions in {topic}?",
            f"What are the current limitations and challenges in {topic}?",
            f"What are the future research directions for {topic}?",
            f"How has {topic} evolved over recent years?",
            f"What are the practical applications of {topic}?",
        ]
    
    def _generate_default_outline(self, topic: str) -> List[str]:
        """Generate default report outline"""
        return [
            "1. Introduction",
            "2. Background and Motivation",
            "3. Taxonomy of Approaches",
            "4. Key Methods and Techniques",
            "5. Experimental Evaluation",
            "6. Current Challenges",
            "7. Future Directions",
            "8. Conclusion",
            "References"
        ]
    
    def _generate_search_queries(self, topic: str) -> List[str]:
        """Generate search queries from topic"""
        base_queries = [
            f'"{topic}"',
            f'{topic} survey',
            f'{topic} review',
            f'{topic} state of the art',
            f'{topic} recent advances',
            f'{topic} benchmark',
            f'{topic} methods',
            f'{topic} deep learning',
            f'{topic} 2024',
            f'{topic} 2023',
        ]
        return base_queries
    
    def _extract_keywords_from_topic(self, topic: str) -> List[str]:
        """Extract keywords from topic string"""
        # Remove common words
        stop_words = {'the', 'a', 'an', 'in', 'on', 'at', 'for', 'to', 'of', 'and', 'or', 'is', 'are'}
        words = topic.lower().split()
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        return keywords
    
    def _create_fallback_plan(
        self,
        topic: str,
        scope: ResearchScope,
        max_papers: int
    ) -> ResearchPlan:
        """Create a basic fallback plan when LLM fails"""
        return ResearchPlan(
            topic=topic,
            main_question=f"What is the current state of research on {topic}?",
            sub_questions=self._generate_default_questions(topic),
            outline=self._generate_default_outline(topic),
            search_queries=self._generate_search_queries(topic),
            scope=scope,
            estimated_papers=max_papers,
            keywords=self._extract_keywords_from_topic(topic)
        )
    
    def refine_queries(
        self,
        initial_queries: List[str],
        found_papers_count: int,
        target_count: int
    ) -> List[str]:
        """
        Refine search queries based on initial results.
        
        If too few papers found, broaden queries.
        If too many, narrow them.
        """
        if found_papers_count < target_count * 0.5:
            # Broaden queries - remove quotes and restrictions
            refined = []
            for q in initial_queries:
                refined.append(q.replace('"', ''))
                if ' AND ' in q:
                    refined.append(q.split(' AND ')[0])
            return refined
        
        elif found_papers_count > target_count * 2:
            # Narrow queries - add recency filter
            refined = []
            for q in initial_queries:
                if '202' not in q:
                    refined.append(f'{q} 2023 OR 2024')
                else:
                    refined.append(q)
            return refined
        
        return initial_queries
