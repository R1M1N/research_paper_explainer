"""
Equation Explainer Agent - Step-by-Step Mathematical Explanation

Provides comprehensive equation explanations:
- Variable identification and meaning
- Step-by-step derivation breakdown
- Numerical examples
- Related equations and concepts
- LaTeX to plain English translation
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..model_manager import get_model_manager, TaskType

logger = logging.getLogger(__name__)


@dataclass
class Variable:
    """A variable or symbol in an equation"""
    symbol: str
    meaning: str
    typical_values: str = ""
    units: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "symbol": self.symbol,
            "meaning": self.meaning,
            "typical_values": self.typical_values,
            "units": self.units
        }


@dataclass
class EquationStep:
    """A step in equation derivation or simplification"""
    step_number: int
    equation: str
    explanation: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "equation": self.equation,
            "explanation": self.explanation
        }


@dataclass
class EquationExplanation:
    """Complete explanation of an equation"""
    original_equation: str
    equation_name: str
    plain_english: str
    variables: List[Variable]
    derivation_steps: List[EquationStep]
    numerical_example: str
    intuitive_explanation: str
    related_concepts: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_equation": self.original_equation,
            "equation_name": self.equation_name,
            "plain_english": self.plain_english,
            "variables": [v.to_dict() for v in self.variables],
            "derivation_steps": [s.to_dict() for s in self.derivation_steps],
            "numerical_example": self.numerical_example,
            "intuitive_explanation": self.intuitive_explanation,
            "related_concepts": self.related_concepts
        }


class EquationExplainerAgent(BaseAgent):
    """
    Agent for explaining mathematical equations in research papers.
    
    Features:
    - Identify all variables and their meanings
    - Break down complex equations step by step
    - Provide numerical examples
    - Translate math to plain English
    - Connect to related concepts
    
    Example usage:
        agent = EquationExplainerAgent()
        explanation = agent.explain_equation("E = mc^2", "physics paper")
    """
    
    EQUATION_PROMPT = """You are a helpful math tutor explaining an equation from a research paper.

Equation: {equation}
Context from paper: {context}

Please provide a comprehensive explanation including:

1. **Name**: What is this equation called?
2. **Plain English**: Explain what this equation means in simple terms (1-2 sentences)
3. **Variables**: List each variable/symbol and its meaning
4. **Intuition**: Give an intuitive understanding of why this equation works
5. **Example**: Provide a concrete numerical example
6. **Related Concepts**: List 2-3 related concepts

Format your response clearly with sections."""

    VARIABLE_EXTRACTION_PROMPT = """Extract all variables and symbols from this equation and explain their meaning:

Equation: {equation}
Paper context: {context}

For each variable, provide:
- Symbol
- Meaning
- Typical values (if applicable)
- Units (if applicable)

Format: symbol: meaning (values, units)"""

    def __init__(self):
        super().__init__(name="EquationExplainerAgent")
        self.model_manager = None
        
        # Common equation templates for fallback
        self.known_equations = {
            "attention": {
                "name": "Scaled Dot-Product Attention",
                "plain_english": "Measures how much focus to put on different parts of the input when producing each output",
                "variables": [
                    Variable("Q", "Query matrix - what we're looking for", "d_k dimensional", "none"),
                    Variable("K", "Key matrix - what we match against", "d_k dimensional", "none"),
                    Variable("V", "Value matrix - what we retrieve", "d_v dimensional", "none"),
                    Variable("d_k", "Dimension of keys", "64, 512", "none")
                ]
            },
            "softmax": {
                "name": "Softmax Function",
                "plain_english": "Converts a vector of numbers into probabilities that sum to 1",
                "variables": [
                    Variable("x_i", "Input value at position i", "any real number", "none"),
                    Variable("e", "Euler's number", "~2.718", "none")
                ]
            },
            "cross_entropy": {
                "name": "Cross-Entropy Loss",
                "plain_english": "Measures how different the predicted probability distribution is from the true distribution",
                "variables": [
                    Variable("y", "True label (one-hot encoded)", "0 or 1", "none"),
                    Variable("p", "Predicted probability", "0 to 1", "none")
                ]
            }
        }
    
    def _get_model_manager(self):
        """Lazy load model manager"""
        if self.model_manager is None:
            self.model_manager = get_model_manager()
        return self.model_manager
    
    def _generate_with_llm(self, prompt: str) -> str:
        """Generate explanation using LLM"""
        try:
            model_manager = self._get_model_manager()
            model, tokenizer = model_manager.load_model_for_task(TaskType.TEXT_GENERATION)
            
            if model is None:
                return ""
            
            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048)
            inputs = inputs.to(model.device)
            
            outputs = model.generate(
                **inputs,
                max_new_tokens=1024,
                temperature=0.4,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id
            )
            
            response = tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            if prompt in response:
                response = response[len(prompt):].strip()
            
            model_manager.unload_model(TaskType.TEXT_GENERATION)
            
            return response
            
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            return ""
    
    def _extract_latex(self, text: str) -> List[str]:
        """Extract LaTeX equations from text"""
        equations = []
        
        # Inline math: $...$
        inline = re.findall(r'\$([^$]+)\$', text)
        equations.extend(inline)
        
        # Display math: $$...$$
        display = re.findall(r'\$\$([^$]+)\$\$', text)
        equations.extend(display)
        
        # LaTeX environments: \begin{equation}...\end{equation}
        env_pattern = r'\\begin\{(?:equation|align|gather)\*?\}(.*?)\\end\{(?:equation|align|gather)\*?\}'
        environments = re.findall(env_pattern, text, re.DOTALL)
        equations.extend(environments)
        
        return [eq.strip() for eq in equations if eq.strip()]
    
    def _identify_equation_type(self, equation: str) -> Optional[str]:
        """Identify if this matches a known equation type"""
        equation_lower = equation.lower()
        
        if 'softmax' in equation_lower or 'exp' in equation_lower and 'sum' in equation_lower:
            return "softmax"
        if 'attention' in equation_lower or ('q' in equation_lower and 'k' in equation_lower and 'v' in equation_lower):
            return "attention"
        if 'log' in equation_lower and ('y' in equation_lower or 'p' in equation_lower):
            return "cross_entropy"
        
        return None
    
    def _parse_llm_explanation(self, response: str, equation: str) -> EquationExplanation:
        """Parse LLM response into structured explanation"""
        # Extract sections from response
        name = self._extract_section(response, ["name", "equation name", "called"])
        plain_english = self._extract_section(response, ["plain english", "simple terms", "means"])
        intuition = self._extract_section(response, ["intuition", "why", "understanding"])
        example = self._extract_section(response, ["example", "numerical"])
        
        # Extract variables (simplified)
        variables = self._extract_variables_from_response(response)
        
        # Extract related concepts
        related = self._extract_list_section(response, ["related", "concepts", "see also"])
        
        return EquationExplanation(
            original_equation=equation,
            equation_name=name or "Mathematical Expression",
            plain_english=plain_english or "This equation describes a mathematical relationship.",
            variables=variables,
            derivation_steps=[],  # Would need more complex parsing
            numerical_example=example or "",
            intuitive_explanation=intuition or "",
            related_concepts=related or []
        )
    
    def _extract_section(self, text: str, keywords: List[str]) -> str:
        """Extract a section from response text"""
        lines = text.split('\n')
        
        for i, line in enumerate(lines):
            line_lower = line.lower()
            if any(kw in line_lower for kw in keywords):
                # Get content after colon or next line
                if ':' in line:
                    content = line.split(':', 1)[1].strip()
                    if content:
                        return content
                # Check next line
                if i + 1 < len(lines):
                    return lines[i + 1].strip()
        
        return ""
    
    def _extract_list_section(self, text: str, keywords: List[str]) -> List[str]:
        """Extract a list from response text"""
        section = self._extract_section(text, keywords)
        if not section:
            return []
        
        # Split by common list separators
        items = re.split(r'[,;•\-\d+\.\)]', section)
        return [item.strip() for item in items if item.strip()]
    
    def _extract_variables_from_response(self, response: str) -> List[Variable]:
        """Extract variables from LLM response"""
        variables = []
        
        # Look for variable: meaning patterns
        var_patterns = [
            r'[•\-\*]\s*([A-Za-z_][A-Za-z_0-9]*)\s*[:\-–]\s*(.+?)(?:\n|$)',
            r'([A-Za-z])\s*=\s*(.+?)(?:\n|$)',
        ]
        
        for pattern in var_patterns:
            matches = re.findall(pattern, response)
            for symbol, meaning in matches:
                if symbol and meaning and len(symbol) <= 3:
                    variables.append(Variable(
                        symbol=symbol.strip(),
                        meaning=meaning.strip()[:100]
                    ))
        
        return variables[:10]  # Limit to 10 variables
    
    def explain_equation(
        self,
        equation: str,
        context: str = ""
    ) -> EquationExplanation:
        """
        Provide comprehensive explanation of an equation.
        
        Args:
            equation: The equation (LaTeX or plain text)
            context: Surrounding text from paper
            
        Returns:
            EquationExplanation with full breakdown
        """
        # Check for known equation types
        eq_type = self._identify_equation_type(equation)
        if eq_type and eq_type in self.known_equations:
            known = self.known_equations[eq_type]
            return EquationExplanation(
                original_equation=equation,
                equation_name=known["name"],
                plain_english=known["plain_english"],
                variables=known["variables"],
                derivation_steps=[],
                numerical_example="",
                intuitive_explanation="",
                related_concepts=[]
            )
        
        # Use LLM for explanation
        prompt = self.EQUATION_PROMPT.format(equation=equation, context=context[:500])
        response = self._generate_with_llm(prompt)
        
        if response:
            return self._parse_llm_explanation(response, equation)
        
        # Fallback
        return EquationExplanation(
            original_equation=equation,
            equation_name="Mathematical Expression",
            plain_english="This equation expresses a mathematical relationship.",
            variables=[],
            derivation_steps=[],
            numerical_example="",
            intuitive_explanation="",
            related_concepts=[]
        )
    
    def explain_all_equations(
        self,
        paper_text: str,
        max_equations: int = 10
    ) -> List[EquationExplanation]:
        """Extract and explain all equations in a paper"""
        equations = self._extract_latex(paper_text)
        
        explanations = []
        for eq in equations[:max_equations]:
            if len(eq) > 5:  # Skip very short expressions
                exp = self.explain_equation(eq, paper_text[:500])
                explanations.append(exp)
        
        return explanations
    
    def process(
        self,
        equation: str = None,
        paper_text: str = None,
        context: str = ""
    ) -> AgentResponse:
        """
        Explain equation(s).
        
        Args:
            equation: Single equation to explain
            paper_text: Full paper text (to extract all equations)
            context: Additional context
            
        Returns:
            AgentResponse with explanation(s)
        """
        if equation:
            explanation = self.explain_equation(equation, context)
            return AgentResponse(
                content=explanation.plain_english,
                metadata=explanation.to_dict(),
                sources=["equation"],
                confidence=0.8
            )
        
        if paper_text:
            explanations = self.explain_all_equations(paper_text)
            return AgentResponse(
                content=f"Explained {len(explanations)} equations",
                metadata={"equations": [e.to_dict() for e in explanations]},
                sources=["paper"],
                confidence=0.7 if explanations else 0.3
            )
        
        return AgentResponse(
            content="No equation provided",
            metadata={},
            sources=[],
            confidence=0.0
        )
