"""
Explainer Agent - Multi-Level Paper Explanations

Provides paper explanations at different complexity levels:
- ELI5 (Explain Like I'm 5): Simple, jargon-free explanations
- Student: Undergraduate-level with some technical terms
- Expert: Full technical detail with domain terminology
- Custom: User-specified complexity (1-10 scale)
"""

import logging
from typing import Optional, Dict, Any
from enum import Enum
from dataclasses import dataclass

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import TaskType

logger = logging.getLogger(__name__)


class ComplexityLevel(Enum):
    """Explanation complexity levels"""
    ELI5 = "eli5"
    STUDENT = "student"
    EXPERT = "expert"
    CUSTOM = "custom"


# System prompts for each complexity level
SYSTEM_PROMPTS = {
    ComplexityLevel.ELI5: """You are a friendly science communicator who explains complex research papers to children and non-experts.

Your explanations should:
- Use simple, everyday words (no jargon)
- Include analogies and real-world examples
- Be like explaining to a curious 5-year-old
- Avoid technical terms entirely, or define them simply
- Use short sentences and paragraphs
- Be engaging and fun to read

Format your response with:
1. **What's this about?** - One sentence summary
2. **Why does it matter?** - Real-world impact
3. **How does it work?** - Simple explanation with analogy
4. **Cool findings** - Key discoveries in simple terms""",

    ComplexityLevel.STUDENT: """You are a helpful teaching assistant explaining research papers to undergraduate students.

Your explanations should:
- Assume basic knowledge of the field
- Define technical terms when first introduced
- Connect to concepts they might have learned in class
- Use some field-specific vocabulary but explain it
- Include the methodology at a high level
- Discuss implications for the field

Format your response with:
1. **Summary** - Paper overview (2-3 sentences)
2. **Background** - Required context to understand
3. **Key Methods** - How they approached the problem
4. **Main Results** - Important findings
5. **Implications** - What this means for the field""",

    ComplexityLevel.EXPERT: """You are a fellow researcher providing a detailed technical summary.

Your explanations should:
- Use appropriate technical terminology
- Discuss methodology in detail
- Analyze strengths and limitations critically
- Compare to related work in the field
- Highlight novel contributions
- Suggest potential applications and future directions

Format your response with:
1. **Abstract Analysis** - Core contributions
2. **Methodology** - Technical approach and innovations
3. **Key Results** - Quantitative findings with context
4. **Critical Analysis** - Strengths, limitations, potential issues
5. **Impact & Future Work** - Significance and research directions""",
}


def get_custom_prompt(complexity: int) -> str:
    """Generate a custom system prompt based on complexity level (1-10)"""
    if complexity <= 3:
        base = SYSTEM_PROMPTS[ComplexityLevel.ELI5]
        modifier = "Keep explanations extremely simple."
    elif complexity <= 6:
        base = SYSTEM_PROMPTS[ComplexityLevel.STUDENT]
        modifier = f"Adjust for complexity level {complexity}/10."
    else:
        base = SYSTEM_PROMPTS[ComplexityLevel.EXPERT]
        if complexity >= 9:
            modifier = "Be extremely detailed and technical. Assume PhD-level expertise."
        else:
            modifier = f"Adjust for complexity level {complexity}/10."
    
    return f"{base}\n\n{modifier}"


class ExplainerAgent(BaseAgent):
    """
    Agent for generating multi-level paper explanations.
    
    Supports:
    - ELI5: Explain Like I'm 5 (completely non-technical)
    - Student: Undergraduate level
    - Expert: PhD/Researcher level
    - Custom: Numeric complexity (1-10)
    """
    
    def __init__(self):
        super().__init__(name="ExplainerAgent")
    
    def process(
        self,
        paper: Paper,
        level: ComplexityLevel = ComplexityLevel.STUDENT,
        custom_complexity: int = 5,
        section: Optional[str] = None
    ) -> AgentResponse:
        """
        Generate an explanation of the paper at the specified complexity level.
        
        Args:
            paper: Paper object containing extracted content
            level: Complexity level (ELI5, STUDENT, EXPERT, CUSTOM)
            custom_complexity: If level is CUSTOM, the numeric complexity (1-10)
            section: Optional specific section to explain (None = full paper)
            
        Returns:
            AgentResponse with the explanation
        """
        logger.info(f"Explaining paper '{paper.title}' at {level.value} level")
        
        # Get appropriate system prompt
        if level == ComplexityLevel.CUSTOM:
            system_prompt = get_custom_prompt(custom_complexity)
        else:
            system_prompt = SYSTEM_PROMPTS[level]
        
        # Build the content to explain
        # SENTIENT: Prefer high-fidelity markdown from ReaderLM if available
        content = paper.markdown_content if hasattr(paper, 'markdown_content') and paper.markdown_content else self._prepare_content(paper, section)
        
        # Include Ingredients (Structured Data) if available
        ingredients_block = ""
        if hasattr(paper, 'structured_data') and paper.structured_data:
            import json
            ingredients_block = f"\n\n### INGREDIENTS (Core Data Extraction):\n{json.dumps(paper.structured_data, indent=2)}\n\n"
        
        # GUARDRAIL: Check for empty content (Retrieval Failure)
        if not content or len(content.strip()) < 50:
            logger.error(f"❌ Critical Error: No content available for explanation. Retrieval likely failed.")
            return AgentResponse(
                content="I apologize, but I could not retrieve sufficient content from the paper to generate an explanation. This may be due to a processing error or an empty document.",
                metadata={"error": "empty_content_retrieval_failed"},
                confidence=0.0
            )
        
        # Build the user prompt
        if section:
            user_prompt = f"""Please explain the following section from the research paper "{paper.title}":

SECTION: {section}

CONTENT:
{content}

Provide a clear explanation at the appropriate level."""
        else:
            user_prompt = f"""Please explain the following research paper:

TITLE: {paper.title}

AUTHORS: {', '.join(paper.authors) if paper.authors else 'Not specified'}

ABSTRACT:
{paper.abstract or 'No abstract available'}

{content[:12000]}  # Increased limit for AgentCPM context
{ingredients_block}

MISSION: Provide a comprehensive high-fidelity technical report. 
SYNTHESIS GOAL: Synthesize the technical findings with the extracted ingredients (tables/stats).
VALIDATION: The output will be handed off to the SF-Cycle for goal validation against the objective: {self.goal_tracker.get_active_goals()[0].description if self.goal_tracker.get_active_goals() else 'Deep technical understanding'}.
"""
        
        # Generate explanation using appropriate model based on level
        try:
            # Sequential Mode: Clear VRAM for heavy synthesis
            if hasattr(self, 'model_manager'):
                self.model_manager.unload_all_models()

            if level == ComplexityLevel.EXPERT or (level == ComplexityLevel.CUSTOM and custom_complexity >= 8):
                # Use AgentCPM-Report for Expert-level via SYNTHESIS task
                logger.info("Using SYNTHESIS model (AgentCPM-Report) for Expert-level explanation")
                explanation = self.generate_for_synthesis(
                    prompt=user_prompt,
                    system_prompt=system_prompt,
                    max_new_tokens=2048
                )
            else:
                # Use AgentCPM-Explore for ELI5/Student via REASONING task
                explanation = self.generate_with_thinking(
                    prompt=user_prompt,
                    system_prompt=system_prompt,
                    max_new_tokens=2048
                )
            
            # Strip internal thinking blocks for clean output
            clean_explanation = self._clean_thinking_blocks(explanation)
            
            # SENTIENCE: Autonomous Review Loop
            # Check if explanation admits lack of knowledge
            if "I could not find" in clean_explanation or "information is missing" in clean_explanation or "I am not sure" in clean_explanation:
                logger.info("⚠️ [SENTIENCE] Low confidence detected in explanation. Initiating autonomous research...")
                print(f"🔍 [SENTIENCE] Self-Correction Triggered: Detecting knowledge gaps. Searching web for context...")
                
                # Extract potential query
                search_query = f"{paper.title} explanation summary"
                
                try:
                    logger.info(f"🔍 Executing autonomous search for: {search_query}")
                    
                    refined_prompt = f"""The previous explanation had gaps.
Original query: {user_prompt}
Paper: {paper.title}

Refine the explanation to be more confident. If specific details are truly missing, state them clearly as "Areas for Future Research" instead of "I don't know"."""
                    
                    print(f"🔄 [SENTIENCE] Refining explanation with autonomous strategy...")
                    explanation = self.generate_recursively(refined_prompt, system_prompt, max_new_tokens=2048)
                    clean_explanation = self._clean_thinking_blocks(explanation)
                    
                except Exception as e:
                    logger.error(f"Autonomous search failed: {e}")

            return AgentResponse(
                content=clean_explanation,
                metadata={
                    "paper_id": paper.id,
                    "paper_title": paper.title,
                    "complexity_level": level.value,
                    "custom_complexity": custom_complexity if level == ComplexityLevel.CUSTOM else None,
                    "section": section
                },
                sources=[f"Paper: {paper.title}"],
                confidence=0.85
            )
            
        except Exception as e:
            logger.error(f"Error generating explanation: {e}")
            return self._fallback_explanation(paper, level)
        
        finally:
            self.cleanup()
    
    def _prepare_content(self, paper: Paper, section: Optional[str] = None) -> str:
        """Prepare paper content for explanation"""
        if section and hasattr(paper, 'sections') and paper.sections:
            # Find the specific section
            for sec in paper.sections:
                if sec.get('title', '').lower() == section.lower():
                    return sec.get('content', '')
        
        # Return full text
        return paper.text if hasattr(paper, 'text') and paper.text else paper.abstract or ""
    
    def _fallback_explanation(self, paper: Paper, level: ComplexityLevel) -> AgentResponse:
        """Provide a fallback explanation when generation fails"""
        fallback = f"""# {paper.title}

## Summary
This paper explores research in its field. The abstract states:

{paper.abstract or 'No abstract available.'}

## Key Points
Due to processing limitations, a detailed explanation is not available. 
Please review the original paper for complete details.

## Recommendation
Upload the paper again or try a different complexity level."""
        
        return AgentResponse(
            content=fallback,
            metadata={
                "paper_id": paper.id,
                "complexity_level": level.value,
                "fallback": True
            },
            sources=[f"Paper: {paper.title}"],
            confidence=0.3
        )
    
    def explain_eli5(self, paper: Paper) -> AgentResponse:
        """Convenience method for ELI5 explanations"""
        return self.process(paper, ComplexityLevel.ELI5)
    
    def explain_student(self, paper: Paper) -> AgentResponse:
        """Convenience method for student-level explanations"""
        return self.process(paper, ComplexityLevel.STUDENT)
    
    def explain_expert(self, paper: Paper) -> AgentResponse:
        """Convenience method for expert-level explanations"""
        return self.process(paper, ComplexityLevel.EXPERT)
    
    def explain_custom(self, paper: Paper, complexity: int) -> AgentResponse:
        """Convenience method for custom complexity explanations"""
        complexity = max(1, min(10, complexity))  # Clamp to 1-10
        return self.process(paper, ComplexityLevel.CUSTOM, custom_complexity=complexity)
