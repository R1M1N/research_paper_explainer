"""
Visual Analyzer Agent - VLM-based Figure and Diagram Analysis

Comprehensive visual understanding for research papers:
- Figure analysis (architecture diagrams, flowcharts)
- Chart interpretation (bar, line, scatter plots)
- Table extraction and summarization
- Equation explanation
- Visual summary generation
"""

import logging
import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from enum import Enum
import base64
import torch
from PIL import Image

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import get_model_manager, TaskType

logger = logging.getLogger(__name__)


class FigureType(Enum):
    """Types of figures found in research papers"""
    DIAGRAM = "diagram"           # Architecture, system, flow diagrams
    CHART = "chart"               # Bar, line, scatter, pie charts
    TABLE = "table"               # Tabular data
    EQUATION = "equation"         # Mathematical formulas
    PHOTO = "photo"               # Real-world images
    ILLUSTRATION = "illustration" # Concept illustrations
    SCREENSHOT = "screenshot"     # UI/software screenshots
    UNKNOWN = "unknown"


@dataclass
class FigureAnalysis:
    """Comprehensive analysis of a single figure"""
    image_path: str
    figure_number: Optional[int]
    figure_type: FigureType
    title: str
    description: str
    key_elements: List[str]
    insights: List[str]
    data_extracted: Optional[Dict[str, Any]]  # For charts/tables
    relation_to_paper: str
    confidence: float
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "image_path": self.image_path,
            "figure_number": self.figure_number,
            "figure_type": self.figure_type.value,
            "title": self.title,
            "description": self.description,
            "key_elements": self.key_elements,
            "insights": self.insights,
            "data_extracted": self.data_extracted,
            "relation_to_paper": self.relation_to_paper,
            "confidence": self.confidence
        }


@dataclass
class VisualSummary:
    """Summary of all visual elements in a paper"""
    paper_id: str
    total_figures: int
    figure_analyses: List[FigureAnalysis]
    visual_overview: str
    key_visual_findings: List[str]
    figure_type_counts: Dict[str, int]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "total_figures": self.total_figures,
            "figures": [f.to_dict() for f in self.figure_analyses],
            "visual_overview": self.visual_overview,
            "key_visual_findings": self.key_visual_findings,
            "figure_type_counts": self.figure_type_counts
        }


# Specialized prompts for different figure types
PROMPTS = {
    "general": """Analyze this figure from a research paper.

Paper Title: {title}
Paper Context: {context}

Please provide:
1. **Figure Type**: What kind of figure is this (diagram, chart, table, photo, illustration)?
2. **Description**: What does this figure show in detail?
3. **Key Elements**: List the main components or elements visible
4. **Key Insights**: What are the 2-3 most important takeaways?
5. **Paper Relevance**: How does this figure support the paper's main findings?

Format your response with clear sections.""",

    "diagram": """Analyze this architecture/system diagram from a research paper.

Paper Title: {title}

Describe in detail:
1. **System Components**: What are the main building blocks shown?
2. **Connections**: How do components connect or interact?
3. **Data Flow**: What is the flow of information/data?
4. **Key Design Decisions**: What architectural choices are visible?
5. **Purpose**: What does this diagram illustrate about the paper's approach?

Be specific about component names, arrows, and relationships.""",

    "chart": """Analyze this chart/graph from a research paper.

Paper Title: {title}

Extract and interpret:
1. **Chart Type**: Bar, line, scatter, heatmap, pie, etc.
2. **Axes**: What do X and Y axes represent? Include units if visible
3. **Data Series**: What different data series or categories are shown?
4. **Trends**: What patterns or trends are visible in the data?
5. **Key Values**: What are the notable data points (max, min, intersections)?
6. **Conclusions**: What does this chart demonstrate?

If you can read specific values, include them.""",

    "table": """Extract and analyze this table from a research paper.

Paper Title: {title}

Extract:
1. **Column Headers**: List all column names
2. **Row Structure**: What do rows represent?
3. **Key Data Points**: Important values that stand out
4. **Comparisons**: What is being compared in this table?
5. **Best/Worst Values**: Highlight the best and worst results if applicable
6. **Main Conclusion**: What does this table demonstrate?

Try to extract as much data as you can read.""",

    "equation": """Analyze this mathematical equation or formula from a research paper.

Paper Title: {title}
Surrounding Context: {context}

Explain:
1. **Equation Type**: What kind of equation is this (loss function, probability, optimization)?
2. **Variables**: Identify and explain each variable/symbol
3. **Meaning**: What does this equation compute or represent?
4. **Intuition**: Explain in plain English what this equation does
5. **Significance**: Why is this equation important to the paper?

Make it understandable to someone with basic math knowledge."""
}


class VisualAnalyzerAgent(BaseAgent):
    """
    Agent for analyzing visual elements in research papers using Vision-Language Models.
    
    Features:
    - Automatic figure type detection
    - Specialized analysis for diagrams, charts, tables, equations
    - Visual summary generation
    - Context-aware interpretation
    
    Uses Qwen2.5-VL-3B or Moondream2 for visual understanding.
    """
    
    def __init__(self):
        super().__init__(name="VisualAnalyzerAgent")
        self._vlm_model = None
        self._vlm_processor = None
    
    def _load_vlm(self):
        """Load the Vision-Language Model (HF or Ollama metadata)"""
        if self._vlm_model is not None:
            return True
        
        try:
            model_info = self.model_manager.load_model_for_task(TaskType.VISION_UNDERSTANDING)
            if model_info:
                self._vlm_info = model_info
                if isinstance(model_info, dict) and model_info.get("type") == "ollama":
                    self._vlm_model = model_info["model_id"]
                    logger.info(f"VLM (Ollama: {self._vlm_model}) ready")
                else:
                    self._vlm_processor = model_info.get("processor")
                    self._vlm_model = model_info.get("model")
                    logger.info("VLM (Local HF) loaded successfully")
                return True
            else:
                logger.warning("No VLM available in model manager")
                return False
        except Exception as e:
            logger.error(f"Failed to load VLM: {e}")
            return False
    
    def _unload_vlm(self):
        """Unload VLM to free memory"""
        if self._vlm_model is not None:
            self.model_manager.unload_model(TaskType.VISION_UNDERSTANDING)
            self._vlm_model = None
            self._vlm_processor = None
            self._vlm_info = None
            logger.info("VLM unloaded")
    
    def _analyze_with_vlm(
        self,
        image_path: str,
        prompt: str,
        max_tokens: int = 1024
    ) -> str:
        """Analyze an image using the selected VLM (Local or Ollama)"""
        if not self._load_vlm():
            return self._fallback_analysis(image_path)
        
        # Case 1: Ollama VLM
        if hasattr(self, '_vlm_info') and self._vlm_info.get("type") == "ollama":
            try:
                import base64
                logger.info(f"Analyzing image via Ollama VLM: {self._vlm_model}")
                # Ollama expects base64-encoded images
                with open(image_path, "rb") as f:
                    image_b64 = base64.b64encode(f.read()).decode("utf-8")
                return self.model_manager.call_ollama(
                    model_id=self._vlm_model,
                    prompt=prompt,
                    images=[image_b64]
                )
            except Exception as e:
                logger.error(f"Ollama VLM analysis failed: {e}")
                return self._fallback_analysis(image_path)

        # Case 2: Local Transformers VLM
        try:
            if not self._vlm_model or not self._vlm_processor:
                return self._fallback_analysis(image_path)
                
            image = Image.open(image_path).convert("RGB")
            
            # Formatting logic for local models
            messages = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": prompt}]}]
            
            try:
                text = self._vlm_processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                inputs = self._vlm_processor(text=[text], images=[image], padding=True, return_tensors="pt")
            except:
                inputs = self._vlm_processor(prompt, images=image, return_tensors="pt")
            
            if torch.cuda.is_available():
                inputs = {k: v.to(self._vlm_model.device) if hasattr(v, 'to') else v for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = self._vlm_model.generate(
                    **inputs,
                    max_new_tokens=max_tokens,
                    do_sample=True,
                    temperature=0.7,
                    pad_token_id=self._vlm_processor.tokenizer.pad_token_id if hasattr(self._vlm_processor, 'tokenizer') else 0
                )
            
            # Decode logic
            if hasattr(outputs, 'shape') and len(outputs.shape) > 1:
                input_len = inputs.get('input_ids', inputs.get('pixel_values')).shape[-1] if 'input_ids' in inputs else 0
                output_ids = outputs[:, input_len:]
            else:
                output_ids = outputs
            
            return self._vlm_processor.decode(output_ids[0], skip_special_tokens=True).strip()
            
        except Exception as e:
            logger.error(f"Local VLM analysis failed: {e}")
            return self._fallback_analysis(image_path)
    
    def _fallback_analysis(self, image_path: str) -> str:
        """Provide fallback analysis when VLM is unavailable"""
        filename = os.path.basename(image_path)
        return f"""**Analysis Unavailable**

Image: {filename}

VLM analysis could not be performed. Please verify:
1. VLM model (Qwen2.5-VL-3B) is properly installed
2. Sufficient GPU memory is available
3. Image file is valid and readable

You can manually inspect the figure at: {image_path}"""
    
    def _detect_figure_type(self, analysis_text: str) -> FigureType:
        """Detect figure type from VLM analysis"""
        text_lower = analysis_text.lower()
        
        if any(term in text_lower for term in ['architecture', 'system diagram', 'flowchart', 'pipeline', 'framework']):
            return FigureType.DIAGRAM
        elif any(term in text_lower for term in ['bar chart', 'line graph', 'scatter plot', 'histogram', 'pie chart', 'heatmap', 'chart', 'plot']):
            return FigureType.CHART
        elif any(term in text_lower for term in ['table', 'rows', 'columns', 'tabular']):
            return FigureType.TABLE
        elif any(term in text_lower for term in ['equation', 'formula', 'mathematical', 'expression']):
            return FigureType.EQUATION
        elif any(term in text_lower for term in ['photo', 'photograph', 'real-world image']):
            return FigureType.PHOTO
        elif any(term in text_lower for term in ['screenshot', 'ui', 'interface']):
            return FigureType.SCREENSHOT
        elif any(term in text_lower for term in ['illustration', 'concept', 'schematic']):
            return FigureType.ILLUSTRATION
        else:
            return FigureType.UNKNOWN
    
    def _parse_analysis(
        self,
        raw_analysis: str,
        image_path: str,
        figure_type: FigureType
    ) -> FigureAnalysis:
        """Parse VLM output into structured FigureAnalysis"""
        lines = raw_analysis.split('\n')
        
        # Extract key elements (bullet points or numbered items)
        key_elements = []
        insights = []
        description = ""
        title = ""
        relation = ""
        
        current_section = None
        
        for line in lines:
            line_stripped = line.strip()
            
            # Detect sections
            if 'description' in line_stripped.lower() or 'show' in line_stripped.lower():
                current_section = 'description'
            elif 'element' in line_stripped.lower() or 'component' in line_stripped.lower():
                current_section = 'elements'
            elif 'insight' in line_stripped.lower() or 'takeaway' in line_stripped.lower():
                current_section = 'insights'
            elif 'relevan' in line_stripped.lower() or 'paper' in line_stripped.lower():
                current_section = 'relation'
            
            # Extract bullet points
            if line_stripped.startswith(('-', '•', '*')) or (line_stripped[:2].isdigit() and line_stripped[2:3] in '.):'):
                clean_item = line_stripped.lstrip('-•*0123456789.) ').strip()
                if current_section == 'elements':
                    key_elements.append(clean_item)
                elif current_section == 'insights':
                    insights.append(clean_item)
        
        # If parsing didn't work well, use the full text
        if not description:
            description = raw_analysis[:500] if len(raw_analysis) > 500 else raw_analysis
        
        if not key_elements:
            # Try to extract anything that looks like a key point
            for line in lines:
                if '**' in line:
                    key_elements.append(line.replace('**', '').strip())
        
        return FigureAnalysis(
            image_path=image_path,
            figure_number=self._extract_figure_number(image_path),
            figure_type=figure_type,
            title=title or f"{figure_type.value.title()} Analysis",
            description=description,
            key_elements=key_elements[:10],  # Limit to 10
            insights=insights[:5],  # Limit to 5
            data_extracted=None,  # Would need specialized parsing for charts/tables
            relation_to_paper=relation or "See full analysis",
            confidence=0.7 if key_elements else 0.4
        )
    
    def _extract_figure_number(self, image_path: str) -> Optional[int]:
        """Try to extract figure number from filename"""
        import re
        filename = os.path.basename(image_path)
        match = re.search(r'(?:fig(?:ure)?|img|image)[_-]?(\d+)', filename, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return None
    
    def process(
        self,
        paper: Paper,
        specific_figure: Optional[int] = None
    ) -> AgentResponse:
        """
        Analyze visual elements in a paper.
        
        Args:
            paper: Paper object with extracted images
            specific_figure: Optional specific figure number to analyze
            
        Returns:
            AgentResponse with visual analysis
        """
        logger.info(f"Analyzing visuals for paper: {paper.title}")
        
        if not hasattr(paper, 'images') or not paper.images:
            return AgentResponse(
                content="No figures or images found in this paper.",
                metadata={"paper_id": paper.id, "total_figures": 0},
                sources=[],
                confidence=1.0
            )
        
        try:
            # Get paper context for analysis
            context = paper.abstract or paper.text[:1000] if hasattr(paper, 'text') else ""
            
            # Analyze figures
            analyses = []
            for idx, image_path in enumerate(paper.images):
                if specific_figure is not None and idx + 1 != specific_figure:
                    continue
                
                if not os.path.exists(image_path):
                    logger.warning(f"Image not found: {image_path}")
                    continue
                
                logger.info(f"Analyzing figure {idx + 1}/{len(paper.images)}")
                analysis = self.analyze_figure(image_path, paper.title, context)
                analyses.append(analysis)
            
            # Generate summary
            summary = self._generate_visual_summary(paper.id, analyses)
            
            # Strip thinking blocks for clean output
            clean_overview = self._clean_thinking_blocks(summary.visual_overview)
            
            return AgentResponse(
                content=clean_overview,
                metadata=summary.to_dict(),
                sources=[f"Figure {a.figure_number or idx+1}" for idx, a in enumerate(analyses)],
                confidence=sum(a.confidence for a in analyses) / len(analyses) if analyses else 0.5
            )
            
        except Exception as e:
            logger.error(f"Visual analysis error: {e}")
            return AgentResponse(
                content=f"Visual analysis encountered an error: {str(e)}",
                metadata={"paper_id": paper.id, "error": str(e)},
                sources=[],
                confidence=0.0
            )
        
        finally:
            self._unload_vlm()
    
    def analyze_figure(
        self,
        image_path: str,
        paper_title: str = "",
        paper_context: str = ""
    ) -> FigureAnalysis:
        """
        Analyze a single figure comprehensively.
        
        Args:
            image_path: Path to the figure image
            paper_title: Title of the paper for context
            paper_context: Additional context (abstract, surrounding text)
            
        Returns:
            FigureAnalysis with detailed analysis
        """
        # First pass: general analysis to detect type
        general_prompt = PROMPTS["general"].format(
            title=paper_title or "Unknown",
            context=paper_context[:500] if paper_context else "Not available"
        )
        
        initial_analysis = self._analyze_with_vlm(image_path, general_prompt)
        figure_type = self._detect_figure_type(initial_analysis)
        
        # Second pass: specialized analysis if type detected
        if figure_type in [FigureType.DIAGRAM, FigureType.CHART, FigureType.TABLE]:
            specialized_prompt = PROMPTS.get(figure_type.value, PROMPTS["general"])
            specialized_prompt = specialized_prompt.format(
                title=paper_title or "Unknown",
                context=paper_context[:500] if paper_context else ""
            )
            detailed_analysis = self._analyze_with_vlm(image_path, specialized_prompt)
            
            # Combine analyses
            full_analysis = f"{initial_analysis}\n\n--- Detailed Analysis ---\n\n{detailed_analysis}"
        else:
            full_analysis = initial_analysis
        
        return self._parse_analysis(full_analysis, image_path, figure_type)
    
    def analyze_diagram(self, image_path: str, paper_title: str = "") -> FigureAnalysis:
        """Specialized diagram analysis"""
        prompt = PROMPTS["diagram"].format(title=paper_title)
        analysis = self._analyze_with_vlm(image_path, prompt)
        return self._parse_analysis(analysis, image_path, FigureType.DIAGRAM)
    
    def analyze_chart(self, image_path: str, paper_title: str = "") -> FigureAnalysis:
        """Specialized chart analysis"""
        prompt = PROMPTS["chart"].format(title=paper_title)
        analysis = self._analyze_with_vlm(image_path, prompt)
        return self._parse_analysis(analysis, image_path, FigureType.CHART)
    
    def analyze_table(self, image_path: str, paper_title: str = "") -> FigureAnalysis:
        """Specialized table analysis"""
        prompt = PROMPTS["table"].format(title=paper_title)
        analysis = self._analyze_with_vlm(image_path, prompt)
        return self._parse_analysis(analysis, image_path, FigureType.TABLE)
    
    def analyze_equation(
        self,
        image_path: str,
        paper_title: str = "",
        surrounding_context: str = ""
    ) -> FigureAnalysis:
        """Specialized equation/formula analysis"""
        prompt = PROMPTS["equation"].format(
            title=paper_title,
            context=surrounding_context[:500] if surrounding_context else "Not provided"
        )
        analysis = self._analyze_with_vlm(image_path, prompt)
        return self._parse_analysis(analysis, image_path, FigureType.EQUATION)
    
    def _generate_visual_summary(
        self,
        paper_id: str,
        analyses: List[FigureAnalysis]
    ) -> VisualSummary:
        """Generate a summary of all visual elements"""
        # Count figure types
        type_counts = {}
        for analysis in analyses:
            fig_type = analysis.figure_type.value
            type_counts[fig_type] = type_counts.get(fig_type, 0) + 1
        
        # Collect key findings
        all_insights = []
        for analysis in analyses:
            all_insights.extend(analysis.insights[:2])  # Top 2 from each
        
        # Generate overview
        if analyses:
            overview_parts = [
                f"This paper contains {len(analyses)} visual elements:",
                ""
            ]
            for fig_type, count in type_counts.items():
                overview_parts.append(f"- {count} {fig_type}(s)")
            
            overview_parts.append("")
            overview_parts.append("**Key Visual Highlights:**")
            for i, analysis in enumerate(analyses[:5], 1):  # Top 5 figures
                overview_parts.append(f"{i}. {analysis.title}: {analysis.description[:100]}...")
            
            overview = "\n".join(overview_parts)
        else:
            overview = "No visual elements were found or could be analyzed."
        
        return VisualSummary(
            paper_id=paper_id,
            total_figures=len(analyses),
            figure_analyses=analyses,
            visual_overview=overview,
            key_visual_findings=all_insights[:10],  # Top 10 insights
            figure_type_counts=type_counts
        )
    
    def answer_about_figure(
        self,
        image_path: str,
        question: str,
        paper_title: str = "",
        paper_context: str = ""
    ) -> Dict[str, Any]:
        """
        Answer a specific question about a figure.
        
        This enables interactive figure Q&A - users can ask questions
        about specific aspects of a figure and get focused answers.
        
        Args:
            image_path: Path to the figure image
            question: User's question about the figure
            paper_title: Title of the paper for context
            paper_context: Additional context (abstract, surrounding text)
            
        Returns:
            Dict with answer and confidence
        """
        if not os.path.exists(image_path):
            return {
                "answer": f"Figure not found at: {image_path}",
                "confidence": 0.0,
                "question": question
            }
        
        # Build interactive Q&A prompt
        qa_prompt = f"""You are analyzing a figure from a research paper.

Paper Title: {paper_title or 'Unknown'}
Paper Context: {paper_context[:500] if paper_context else 'Not available'}

User Question: {question}

Please answer the user's question about this figure. Be specific, accurate, and helpful.
Focus directly on what the user is asking about.
If you cannot determine the answer from the figure, say so clearly.

Provide a clear, concise answer:"""

        try:
            answer = self._analyze_with_vlm(image_path, qa_prompt, max_tokens=512)
            
            return {
                "question": question,
                "answer": answer.strip(),
                "confidence": 0.8 if answer and len(answer) > 20 else 0.4,
                "figure_path": image_path
            }
            
        except Exception as e:
            logger.error(f"Figure Q&A failed: {e}")
            return {
                "question": question,
                "answer": f"Unable to analyze figure: {str(e)}",
                "confidence": 0.0,
                "figure_path": image_path
            }
        
        finally:
            self._unload_vlm()
    
    def compare_figures(
        self,
        image_path_1: str,
        image_path_2: str,
        paper_title: str = ""
    ) -> Dict[str, Any]:
        """
        Compare two figures from a paper.
        
        Useful for seeing progression, before/after, or comparing results.
        
        Args:
            image_path_1: Path to first figure
            image_path_2: Path to second figure
            paper_title: Paper title for context
            
        Returns:
            Dict with comparison analysis
        """
        # Analyze both figures
        analysis_1 = self.analyze_figure(image_path_1, paper_title)
        analysis_2 = self.analyze_figure(image_path_2, paper_title)
        
        comparison = {
            "figure_1": {
                "path": image_path_1,
                "type": analysis_1.figure_type.value,
                "description": analysis_1.description
            },
            "figure_2": {
                "path": image_path_2,
                "type": analysis_2.figure_type.value,
                "description": analysis_2.description
            },
            "similarities": [],
            "differences": [],
            "relationship": ""
        }
        
        # Simple comparison logic
        if analysis_1.figure_type == analysis_2.figure_type:
            comparison["similarities"].append(f"Both are {analysis_1.figure_type.value}s")
        else:
            comparison["differences"].append(
                f"Different types: {analysis_1.figure_type.value} vs {analysis_2.figure_type.value}"
            )
        
        # Check for common elements
        elements_1 = set(analysis_1.key_elements)
        elements_2 = set(analysis_2.key_elements)
        common = elements_1 & elements_2
        if common:
            comparison["similarities"].extend(list(common)[:3])
        
        unique_1 = elements_1 - elements_2
        unique_2 = elements_2 - elements_1
        if unique_1:
            comparison["differences"].append(f"Figure 1 unique: {', '.join(list(unique_1)[:3])}")
        if unique_2:
            comparison["differences"].append(f"Figure 2 unique: {', '.join(list(unique_2)[:3])}")
        
        return comparison
    
    def generate_figure_caption(
        self,
        image_path: str,
        paper_title: str = "",
        style: str = "academic"
    ) -> str:
        """
        Generate a publication-ready caption for a figure.
        
        Args:
            image_path: Path to figure
            paper_title: Paper title
            style: 'academic', 'simple', or 'detailed'
            
        Returns:
            Generated caption string
        """
        style_instructions = {
            "academic": "Write a formal, academic-style caption suitable for publication. Include key findings shown.",
            "simple": "Write a brief, clear caption that a general audience can understand.",
            "detailed": "Write a comprehensive caption explaining all visible elements and their significance."
        }
        
        prompt = f"""Analyze this figure from a research paper and generate a caption.

Paper Title: {paper_title or 'Unknown'}

Instructions: {style_instructions.get(style, style_instructions['academic'])}

Generate only the caption text, nothing else:"""

        try:
            caption = self._analyze_with_vlm(image_path, prompt, max_tokens=256)
            return caption.strip()
        except Exception as e:
            logger.error(f"Caption generation failed: {e}")
            return f"Figure from {paper_title or 'research paper'}"
        finally:
            self._unload_vlm()

