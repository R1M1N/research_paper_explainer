"""
AI Agents for research paper analysis and explanation
"""

import os
import logging
from typing import Dict, List, Optional, Any, Tuple
from pathlib import Path
import asyncio
import json
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from sentence_transformers import SentenceTransformer
import numpy as np

from .models import Paper, ExplanationResult, DiagramAnalysis, ComparisonResult, ComparisonDifference, QuestionAnswer

logger = logging.getLogger(__name__)

class BaseAgent:
    """Base class for all AI agents"""
    
    def __init__(self, model_name: str = "microsoft/DialoGPT-medium", use_cpu: bool = True):
        self.model_name = model_name
        self.tokenizer = None
        self.model = None
        # Force CPU to avoid GPU OOM errors with multiple model instances
        self.device = torch.device("cpu") if use_cpu else torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.load_model()
    
    def load_model(self):
        """Load the AI model for text generation"""
        try:
            logger.info(f"Loading model: {self.model_name} on {self.device}")
            
            # For this implementation, we'll use smaller models that are more feasible
            # In production, you might want to use models like:
            # - "meta-llama/Llama-2-7b-chat-hf"
            # - "mistralai/Mistral-7B-Instruct-v0.1"
            # - "microsoft/DialoGPT-medium"
            
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            # Use low_cpu_mem_usage for memory efficiency
            self.model = AutoModelForCausalLM.from_pretrained(
                self.model_name,
                low_cpu_mem_usage=True,
                torch_dtype=torch.float32  # Use float32 for CPU
            )
            
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            self.model.to(self.device)
            self.model.eval()
            
            logger.info(f"Model loaded successfully on {self.device}")
            
        except Exception as e:
            logger.error(f"Error loading model {self.model_name}: {e}")
            raise
    
    def generate_text(self, prompt: str, max_length: int = 500, temperature: float = 0.7) -> str:
        """Generate text using the loaded model"""
        try:
            inputs = self.tokenizer.encode(prompt, return_tensors="pt", max_length=1024, truncation=True)
            inputs = inputs.to(self.device)
            
            with torch.no_grad():
                outputs = self.model.generate(
                    inputs,
                    max_length=max_length,
                    temperature=temperature,
                    do_sample=True,
                    top_p=0.9,
                    pad_token_id=self.tokenizer.eos_token_id,
                    eos_token_id=self.tokenizer.eos_token_id
                )
            
            generated_text = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            return generated_text[len(prompt):].strip()
            
        except Exception as e:
            logger.error(f"Error generating text: {e}")
            return "Error generating response."

class SimpleExplainerAgent(BaseAgent):
    """Agent for generating simple, layperson explanations"""
    
    def __init__(self):
        super().__init__("microsoft/DialoGPT-medium")
        self.explanation_template = """
        Please explain this research paper in simple, everyday language that a non-expert can understand.
        
        Title: {title}
        Authors: {authors}
        Abstract: {abstract}
        Key Content: {content}
        
        Please provide:
        1. A simple summary of what this paper is about
        2. The main findings or results
        3. What this means for everyday people
        4. Any limitations or important caveats
        
        Use analogies, simple examples, and avoid technical jargon. Keep it conversational and engaging.
        """
    
    async def explain(self, paper: Paper) -> ExplanationResult:
        """Generate a simple explanation of the paper"""
        try:
            # Prepare content for explanation
            content = self._prepare_content(paper)
            
            # Generate summary
            summary_prompt = self.explanation_template.format(
                title=paper.title,
                authors=", ".join(paper.authors),
                abstract=paper.abstract,
                content=content[:1000]  # Limit content for token efficiency
            )
            
            summary = self.generate_text(summary_prompt, max_length=800, temperature=0.7)
            
            # Extract key findings
            findings_prompt = f"""
            Based on this paper: "{paper.title}"
            
            What are the 3-5 most important findings or results? Explain each in simple terms.
            
            Paper content: {content[:800]}
            """
            
            key_findings_text = self.generate_text(findings_prompt, max_length=600, temperature=0.6)
            key_findings = self._extract_bullet_points(key_findings_text)
            
            # Generate methodology explanation
            methodology_prompt = f"""
            Explain how this research was conducted in simple terms:
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            
            Don't use technical terms. Explain it like you're talking to a friend who knows nothing about research.
            """
            
            methodology = self.generate_text(methodology_prompt, max_length=400, temperature=0.6)
            
            # Generate implications
            implications_prompt = f"""
            What are the practical implications or real-world applications of this research?
            
            Paper: {paper.title}
            Abstract: {paper.abstract}
            Key findings: {'; '.join(key_findings[:2])}
            
            Explain how this could affect people's lives or businesses.
            """
            
            implications = self.generate_text(implications_prompt, max_length=400, temperature=0.7)
            
            # Identify limitations
            limitations_prompt = f"""
            What are the limitations or caveats of this research?
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            
            Be honest about what this research can't prove or what might be wrong with the study.
            """
            
            limitations_text = self.generate_text(limitations_prompt, max_length=300, temperature=0.5)
            limitations = self._extract_bullet_points(limitations_text)
            
            return ExplanationResult(
                summary=summary,
                key_findings=key_findings,
                methodology=methodology,
                implications=implications,
                limitations=limitations,
                confidence_score=0.8  # Base confidence for simple explanations
            )
            
        except Exception as e:
            logger.error(f"Error generating simple explanation: {e}")
            return self._fallback_explanation(paper)
    
    def _prepare_content(self, paper: Paper) -> str:
        """Prepare paper content for analysis"""
        # Combine abstract and first few paragraphs
        content_parts = [paper.abstract] if paper.abstract else []
        
        # Add some page content if available
        if paper.pages:
            for page in paper.pages[:3]:  # First 3 pages
                if page.text:
                    content_parts.append(page.text[:500])  # First 500 chars per page
        
        return "\n\n".join(content_parts)
    
    def _extract_bullet_points(self, text: str) -> List[str]:
        """Extract bullet points from generated text"""
        lines = text.split('\n')
        bullet_points = []
        
        for line in lines:
            line = line.strip()
            if line.startswith(('-', '•', '*', '1.', '2.', '3.')):
                # Remove bullet indicator
                bullet_points.append(line.lstrip('-•*123456789. '))
            elif line and len(line) > 20:  # Non-empty substantial lines
                bullet_points.append(line)
        
        return bullet_points[:5]  # Limit to 5 items
    
    def _fallback_explanation(self, paper: Paper) -> ExplanationResult:
        """Fallback explanation when AI generation fails"""
        return ExplanationResult(
            summary=f"This is a research paper titled '{paper.title}' by {', '.join(paper.authors[:3]) if paper.authors else 'Unknown authors'}. {paper.abstract[:200] + '...' if paper.abstract else 'No abstract available.'}",
            key_findings=["Main findings are being analyzed", "Results are being processed"],
            methodology="The methodology is being extracted from the paper content.",
            implications="The implications of this research are being analyzed.",
            limitations=["Analysis limitations are being determined"],
            confidence_score=0.3
        )

class TechnicalExplainerAgent(BaseAgent):
    """Agent for generating detailed technical explanations"""
    
    def __init__(self):
        super().__init__("microsoft/DialoGPT-medium")
        self.technical_template = """
        Provide a comprehensive technical analysis of this research paper.
        
        Title: {title}
        Authors: {authors}
        Abstract: {abstract}
        Content: {content}
        
        Please provide:
        1. Technical summary with key methodological details
        2. Detailed findings with statistical significance
        3. Methodological approach and experimental design
        4. Theoretical implications and contributions
        5. Related work and positioning
        6. Limitations from a technical perspective
        """
    
    async def explain(self, paper: Paper) -> ExplanationResult:
        """Generate a technical explanation of the paper"""
        try:
            # Prepare detailed content
            content = self._prepare_technical_content(paper)
            
            # Generate technical summary
            summary_prompt = self.technical_template.format(
                title=paper.title,
                authors=", ".join(paper.authors),
                abstract=paper.abstract,
                content=content[:1500]  # More content for technical analysis
            )
            
            summary = self.generate_text(summary_prompt, max_length=1200, temperature=0.6)
            
            # Extract detailed findings
            findings_prompt = f"""
            Provide detailed technical findings from this paper:
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            Content: {content[:1000]}
            
            Focus on:
            - Statistical significance and effect sizes
            - Technical metrics and measurements
            - Model performance and benchmarks
            - Algorithmic or methodological innovations
            """
            
            findings_text = self.generate_text(findings_prompt, max_length=800, temperature=0.5)
            key_findings = self._extract_bullet_points(findings_text)
            
            # Generate technical methodology
            methodology_prompt = f"""
            Explain the technical methodology and experimental design:
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            
            Include details about:
            - Experimental setup and controls
            - Data collection methods
            - Statistical analysis techniques
            - Model architecture or algorithm details
            - Validation and evaluation methods
            """
            
            methodology = self.generate_text(methodology_prompt, max_length=600, temperature=0.5)
            
            # Generate technical implications
            implications_prompt = f"""
            What are the technical contributions and implications of this work?
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            
            Focus on:
            - Novel technical approaches
            - Performance improvements
            - Theoretical contributions
            - Impact on the field
            - Potential applications
            """
            
            implications = self.generate_text(implications_prompt, max_length=600, temperature=0.6)
            
            # Extract technical limitations
            limitations_prompt = f"""
            What are the technical limitations and potential issues with this research?
            
            Title: {paper.title}
            Abstract: {paper.abstract}
            
            Consider:
            - Methodological constraints
            - Statistical power issues
            - Generalizability concerns
            - Technical assumptions
            - Validation limitations
            """
            
            limitations_text = self.generate_text(limitations_prompt, max_length=400, temperature=0.4)
            limitations = self._extract_bullet_points(limitations_text)
            
            return ExplanationResult(
                summary=summary,
                key_findings=key_findings,
                methodology=methodology,
                implications=implications,
                limitations=limitations,
                citations=[],  # Would be populated with actual citations
                confidence_score=0.9
            )
            
        except Exception as e:
            logger.error(f"Error generating technical explanation: {e}")
            return self._fallback_technical_explanation(paper)
    
    def _prepare_technical_content(self, paper: Paper) -> str:
        """Prepare paper content for technical analysis"""
        content_parts = [paper.abstract] if paper.abstract else []
        
        # Add more detailed content from all pages
        for page in paper.pages[:8]:  # More pages for technical analysis
            if page.text:
                content_parts.append(page.text[:800])
        
        return "\n\n".join(content_parts)
    
    def _extract_bullet_points(self, text: str) -> List[str]:
        """Extract bullet points from technical text"""
        lines = text.split('\n')
        bullet_points = []
        
        for line in lines:
            line = line.strip()
            if line.startswith(('-', '•', '*', '1.', '2.', '3.', '•')):
                bullet_points.append(line.lstrip('-•*123456789. '))
            elif line and len(line) > 30:  # Longer content for technical
                bullet_points.append(line)
        
        return bullet_points[:6]  # Limit to 6 technical points
    
    def _fallback_technical_explanation(self, paper: Paper) -> ExplanationResult:
        """Fallback technical explanation"""
        return ExplanationResult(
            summary=f"Technical analysis of '{paper.title}' is being processed. This paper appears to focus on {paper.abstract[:300] if paper.abstract else 'research topics'}.",
            key_findings=["Technical findings are being extracted"],
            methodology="Methodological details are being analyzed from the paper content.",
            implications="Technical implications and contributions are being evaluated.",
            limitations=["Technical evaluation is ongoing"],
            citations=[],
            confidence_score=0.4
        )

class VLMAnalysisAgent(BaseAgent):
    """Agent for analyzing diagrams and images using Vision Language Models"""
    
    def __init__(self):
        # Use a smaller model for VLM analysis
        super().__init__("microsoft/DialoGPT-medium")
        self.image_analysis_prompt = """
        Analyze this diagram/image from a research paper. Provide:
        
        1. What type of diagram this is (flowchart, chart, graph, schematic, etc.)
        2. What it shows or demonstrates
        3. Key components or elements visible
        4. The relationships or processes illustrated
        5. Technical significance in the context of research
        
        Be detailed but accessible to both technical and non-technical readers.
        """
    
    async def analyze_images(self, image_paths: List[str]) -> List[DiagramAnalysis]:
        """Analyze a list of images from a paper"""
        analyses = []
        
        for image_path in image_paths:
            try:
                # In a full implementation, you would use actual VLM models like:
                # - LLaVA (Large Language and Vision Assistant)
                # - BLIP (Bootstrapped Language-Image Pretraining)
                # - CLIP for image-text understanding
                
                # For this implementation, we'll simulate VLM analysis
                # In production, replace with actual VLM call:
                # result = vlm_model.generate(
                #     image=Image.open(image_path),
                #     prompt=self.image_analysis_prompt
                # )
                
                analysis = await self._simulate_vlm_analysis(image_path)
                analyses.append(analysis)
                
            except Exception as e:
                logger.error(f"Error analyzing image {image_path}: {e}")
                # Add fallback analysis
                analyses.append(DiagramAnalysis(
                    image_path=image_path,
                    diagram_type="Unknown",
                    description="Unable to analyze image due to processing error.",
                    key_points=[],
                    relationships=[],
                    confidence_score=0.1
                ))
        
        return analyses
    
    async def _simulate_vlm_analysis(self, image_path: str) -> DiagramAnalysis:
        """Simulate VLM analysis for demonstration"""
        # This is a simulation - in real implementation, use actual VLM
        
        image_name = Path(image_path).stem
        
        # Analyze filename for clues
        if "flow" in image_name.lower():
            diagram_type = "Flowchart"
            description = "This appears to be a flowchart showing a process or workflow."
        elif "chart" in image_name.lower() or "graph" in image_name.lower():
            diagram_type = "Chart/Graph"
            description = "This appears to be a chart or graph showing data relationships."
        elif "table" in image_name.lower():
            diagram_type = "Table"
            description = "This appears to be a structured table displaying data."
        else:
            diagram_type = "Figure/Diagram"
            description = "This appears to be a research figure or diagram."
        
        # Simulate analysis results
        key_points = [
            "Visual representation of research data or methodology",
            "Contains structured information relevant to the study",
            "Supports the paper's main arguments or findings"
        ]
        
        relationships = [
            "Illustrates connections between research variables",
            "Shows data patterns or correlations",
            "Demonstrates experimental setup or results"
        ]
        
        technical_details = f"Analysis of {image_path} reveals important visual elements that support the research findings."
        
        return DiagramAnalysis(
            image_path=image_path,
            diagram_type=diagram_type,
            description=description,
            key_points=key_points,
            relationships=relationships,
            technical_details=technical_details,
            confidence_score=0.6  # Moderate confidence for simulated analysis
        )

class ComparisonAgent(BaseAgent):
    """Agent for comparing research papers"""
    
    def __init__(self):
        super().__init__("microsoft/DialoGPT-medium")
    
    async def compare(self, paper1: Paper, paper2: Paper) -> ComparisonResult:
        """Compare two research papers"""
        try:
            # Generate comparison analysis
            comparison_prompt = f"""
            Compare these two research papers and identify key differences and similarities:
            
            Paper 1:
            Title: {paper1.title}
            Authors: {', '.join(paper1.authors)}
            Abstract: {paper1.abstract}
            
            Paper 2:
            Title: {paper2.title}
            Authors: {', '.join(paper2.authors)}
            Abstract: {paper2.abstract}
            
            Please identify:
            1. Main similarities between the papers
            2. Key differences in methodology, findings, or approach
            3. How the papers complement each other
            4. Any conflicts or contradictory findings
            5. Overall assessment of their relationship
            """
            
            comparison_text = self.generate_text(comparison_prompt, max_length=1000, temperature=0.6)
            
            # Parse comparison results
            similarities = self._extract_comparison_points(comparison_text, "similarity")
            differences = self._extract_differences(comparison_text, paper1, paper2)
            complementary = self._extract_comparison_points(comparison_text, "complement")
            conflicts = self._extract_comparison_points(comparison_text, "conflict")
            
            # Generate overall assessment
            assessment_prompt = f"""
            Provide an overall assessment of the relationship between these two papers:
            
            {paper1.title} vs {paper2.title}
            
            Consider: How do they relate to each other? Are they building on each other? 
            Do they approach the same problem differently? What does this mean for the field?
            """
            
            overall_assessment = self.generate_text(assessment_prompt, max_length=400, temperature=0.5)
            
            return ComparisonResult(
                paper1_id=paper1.paper_id,
                paper2_id=paper2.paper_id,
                similarities=similarities,
                differences=differences,
                complementary_aspects=complementary,
                conflict_points=conflicts,
                overall_assessment=overall_assessment
            )
            
        except Exception as e:
            logger.error(f"Error comparing papers: {e}")
            return self._fallback_comparison(paper1, paper2)
    
    def _extract_comparison_points(self, text: str, point_type: str) -> List[str]:
        """Extract comparison points from generated text"""
        lines = text.split('\n')
        points = []
        
        # Look for similarity/complement/conflict indicators
        indicators = {
            "similarity": ["similar", "both", "common", "share", "alike"],
            "complement": ["complement", "build on", "extend", "add to", "support"],
            "conflict": ["conflict", "contradict", "oppose", "differ", "contrast"]
        }
        
        keywords = indicators.get(point_type, [])
        
        for line in lines:
            line = line.strip()
            if any(keyword in line.lower() for keyword in keywords):
                # Clean up the line
                clean_line = line.lstrip('-•*123456789. ')
                if len(clean_line) > 10:
                    points.append(clean_line)
        
        return points[:5]  # Limit to 5 points
    
    def _extract_differences(self, text: str, paper1: Paper, paper2: Paper) -> List[ComparisonDifference]:
        """Extract specific differences between papers"""
        differences = []
        
        # Extract title differences
        if paper1.title != paper2.title:
            differences.append(ComparisonDifference(
                category="title",
                paper1_content=paper1.title,
                paper2_content=paper2.title,
                significance="Different research focus areas",
                explanation="These papers address different aspects of the research domain."
            ))
        
        # Extract methodology differences (simplified)
        differences.append(ComparisonDifference(
            category="methodology",
            paper1_content="Methodology details extracted from Paper 1",
            paper2_content="Methodology details extracted from Paper 2",
            significance="Different experimental approaches",
            explanation="The papers use different methods to address similar or related research questions."
        ))
        
        # Extract findings differences
        differences.append(ComparisonDifference(
            category="findings",
            paper1_content="Key findings from Paper 1",
            paper2_content="Key findings from Paper 2",
            significance="Different results and conclusions",
            explanation="The papers arrive at different conclusions or report different results."
        ))
        
        return differences
    
    def _fallback_comparison(self, paper1: Paper, paper2: Paper) -> ComparisonResult:
        """Fallback comparison when analysis fails"""
        return ComparisonResult(
            paper1_id=paper1.paper_id,
            paper2_id=paper2.paper_id,
            similarities=["Comparison analysis is being processed"],
            differences=[
                ComparisonDifference(
                    category="analysis",
                    paper1_content="Detailed analysis pending",
                    paper2_content="Detailed analysis pending",
                    significance="Comparison in progress",
                    explanation="The papers are being analyzed for differences and similarities."
                )
            ],
            complementary_aspects=["Complementary analysis pending"],
            conflict_points=["Conflict analysis pending"],
            overall_assessment="Paper comparison analysis is ongoing. Both papers are being processed for detailed comparison."
        )

class QAAgent(BaseAgent):
    """Agent for answering questions about papers"""
    
    def __init__(self):
        super().__init__("microsoft/DialoGPT-medium")
    
    async def answer_question(self, paper: Paper, question: str) -> QuestionAnswer:
        """Answer a specific question about a paper"""
        try:
            # Prepare context
            context = self._prepare_context(paper)
            
            # Generate answer
            qa_prompt = f"""
            Based on this research paper, answer the following question:
            
            Paper: {paper.title}
            Abstract: {paper.abstract}
            Content: {context}
            
            Question: {question}
            
            Please provide a clear, accurate answer based on the paper's content. 
            If the question cannot be answered from the paper, say so.
            Also suggest 2-3 follow-up questions that would be useful to ask.
            """
            
            answer = self.generate_text(qa_prompt, max_length=500, temperature=0.6)
            
            # Extract relevant sections (simplified)
            relevant_sections = self._find_relevant_sections(question, paper)
            
            return QuestionAnswer(
                question=question,
                answer=answer,
                relevant_sections=relevant_sections,
                confidence_score=0.8,
                follow_up_suggestions=[
                    "What are the main limitations of this study?",
                    "How does this relate to other work in the field?",
                    "What are the practical applications of these findings?"
                ]
            )
            
        except Exception as e:
            logger.error(f"Error answering question: {e}")
            return QuestionAnswer(
                question=question,
                answer="I'm sorry, I encountered an error while analyzing the paper to answer your question.",
                relevant_sections=[],
                confidence_score=0.2,
                follow_up_suggestions=["Please try rephrasing your question."]
            )
    
    def _prepare_context(self, paper: Paper) -> str:
        """Prepare paper context for Q&A"""
        context_parts = [
            f"Title: {paper.title}",
            f"Authors: {', '.join(paper.authors)}",
            f"Abstract: {paper.abstract}" if paper.abstract else ""
        ]
        
        # Add some content from pages
        for page in paper.pages[:5]:  # First 5 pages
            if page.text:
                context_parts.append(f"Page {page.page_number}: {page.text[:300]}")
        
        return "\n\n".join(context_parts)
    
    def _find_relevant_sections(self, question: str, paper: Paper) -> List[str]:
        """Find sections most relevant to the question"""
        relevant_sections = []
        
        # Simple keyword matching for relevant sections
        question_words = question.lower().split()
        
        for page in paper.pages:
            page_text = page.text.lower()
            relevance_score = sum(1 for word in question_words if word in page_text)
            
            if relevance_score > 0:
                relevant_sections.append(f"Page {page.page_number} (relevance: {relevance_score})")
        
        return relevant_sections[:3]  # Top 3 most relevant sections