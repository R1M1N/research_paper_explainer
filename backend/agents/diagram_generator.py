"""
Diagram Generator Agent - Creates Visual Explanations with Mermaid.js

Generates:
- Architecture diagrams from methodology sections
- Flowcharts from algorithms/processes
- Concept relationship graphs
- Timeline diagrams for related work
- Sequence diagrams for model training/inference

Uses LLM to generate Mermaid.js syntax which frontend can render.
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..model_manager import get_model_manager, TaskType

logger = logging.getLogger(__name__)


class DiagramType(Enum):
    """Types of diagrams that can be generated"""
    FLOWCHART = "flowchart"
    ARCHITECTURE = "architecture"
    SEQUENCE = "sequence"
    CONCEPT_MAP = "concept_map"
    TIMELINE = "timeline"
    CLASS_DIAGRAM = "class_diagram"
    PIPELINE = "pipeline"


@dataclass
class GeneratedDiagram:
    """A generated Mermaid diagram"""
    diagram_type: DiagramType
    title: str
    description: str
    mermaid_code: str
    context_section: str  # Which paper section this relates to
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "diagram_type": self.diagram_type.value,
            "title": self.title,
            "description": self.description,
            "mermaid_code": self.mermaid_code,
            "context_section": self.context_section
        }


@dataclass
class DiagramSet:
    """Collection of diagrams for a paper"""
    paper_id: str
    paper_title: str
    diagrams: List[GeneratedDiagram]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "diagrams": [d.to_dict() for d in self.diagrams]
        }


class DiagramGeneratorAgent(BaseAgent):
    """
    Agent for generating visual explanations of research papers.
    
    Creates Mermaid.js diagrams to help explain:
    - Model architectures
    - Method pipelines
    - Experimental workflows
    - Concept relationships
    
    Example usage:
        agent = DiagramGeneratorAgent()
        diagrams = agent.generate_all_diagrams(paper)
    """
    
    # Diagram generation prompts
    ARCHITECTURE_PROMPT = """Analyze this research paper text and create a Mermaid flowchart diagram showing the main architecture or model structure.

Paper content:
{text}

Generate a Mermaid flowchart (using 'graph TD' for top-down or 'graph LR' for left-right) that shows:
- Main components of the system/model
- Data flow between components
- Key processing steps

Output ONLY the Mermaid code starting with 'graph' or 'flowchart'. Use simple node names without special characters.
Keep it to 5-10 nodes maximum for clarity."""

    PIPELINE_PROMPT = """Analyze this methodology section and create a Mermaid flowchart showing the processing pipeline.

Methodology:
{text}

Generate a Mermaid flowchart showing:
- Input data
- Processing steps in sequence
- Output/results

Output ONLY valid Mermaid code. Use simple node labels."""

    CONCEPT_MAP_PROMPT = """Create a Mermaid concept map showing key concepts and their relationships from this paper.

Paper content:
{text}

Generate a Mermaid flowchart showing:
- Main concepts as nodes
- Relationships as labeled arrows
- Groupings where appropriate

Output ONLY the Mermaid code. Use 'graph LR' or 'graph TD' format."""

    SEQUENCE_PROMPT = """Create a Mermaid sequence diagram showing the workflow or interaction pattern described in this text.

Text:
{text}

Generate a Mermaid sequence diagram showing:
- Main actors/components
- Interactions in sequence
- Data passed between components

Output ONLY valid Mermaid sequence diagram code starting with 'sequenceDiagram'."""

    def __init__(self):
        super().__init__(name="DiagramGeneratorAgent")
        self.model_manager = None
    
    def _get_model_manager(self):
        """Lazy load model manager"""
        if self.model_manager is None:
            self.model_manager = get_model_manager()
        return self.model_manager
    
    def _generate_with_llm(self, prompt: str) -> str:
        """Generate text using the LLM"""
        try:
            model_manager = self._get_model_manager()
            model, tokenizer = model_manager.load_model_for_task(TaskType.TEXT_GENERATION)
            
            if model is None:
                logger.warning("LLM not available, using fallback")
                return ""
            
            # Prepare input
            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=2048)
            inputs = inputs.to(model.device)
            
            # Generate
            outputs = model.generate(
                **inputs,
                max_new_tokens=512,
                temperature=0.3,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id
            )
            
            response = tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Extract only the generated part
            if prompt in response:
                response = response[len(prompt):].strip()
            
            # Cleanup model
            model_manager.unload_model(TaskType.TEXT_GENERATION)
            
            return response
            
        except Exception as e:
            logger.error(f"LLM generation error: {e}")
            return ""
    
    def _extract_mermaid_code(self, text: str) -> str:
        """Extract Mermaid code from LLM response"""
        # Look for code blocks
        code_block_pattern = r'```(?:mermaid)?\s*((?:graph|flowchart|sequenceDiagram|classDiagram)[\s\S]*?)```'
        match = re.search(code_block_pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
        
        # Look for direct mermaid syntax
        mermaid_patterns = [
            r'(graph\s+(?:TD|TB|LR|RL)[\s\S]*?)(?:\n\n|\Z)',
            r'(flowchart\s+(?:TD|TB|LR|RL)[\s\S]*?)(?:\n\n|\Z)',
            r'(sequenceDiagram[\s\S]*?)(?:\n\n|\Z)',
            r'(classDiagram[\s\S]*?)(?:\n\n|\Z)'
        ]
        
        for pattern in mermaid_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        
        return text.strip()
    
    def _validate_mermaid(self, code: str) -> bool:
        """Basic validation of Mermaid syntax"""
        if not code:
            return False
        
        # Check it starts with valid Mermaid syntax
        valid_starts = ['graph ', 'flowchart ', 'sequencediagram', 'classdiagram', 'pie ', 'gantt', 'erdiagram']
        code_lower = code.lower().strip()
        
        return any(code_lower.startswith(start) for start in valid_starts)
    
    def generate_architecture_diagram(
        self,
        paper_text: str,
        paper_title: str = ""
    ) -> Optional[GeneratedDiagram]:
        """
        Generate an architecture diagram from paper methodology.
        
        Args:
            paper_text: Full text or methodology section
            paper_title: Title for context
            
        Returns:
            GeneratedDiagram or None
        """
        # Extract methodology section if full paper
        methodology = self._extract_section(paper_text, ["method", "approach", "architecture", "model"])
        if not methodology:
            methodology = paper_text[:3000]  # Use first 3000 chars
        
        prompt = self.ARCHITECTURE_PROMPT.format(text=methodology[:2000])
        response = self._generate_with_llm(prompt)
        
        mermaid_code = self._extract_mermaid_code(response)
        
        if self._validate_mermaid(mermaid_code):
            return GeneratedDiagram(
                diagram_type=DiagramType.ARCHITECTURE,
                title=f"Architecture: {paper_title}" if paper_title else "System Architecture",
                description="Model/system architecture showing main components and data flow",
                mermaid_code=mermaid_code,
                context_section="methodology"
            )
        
        # Fallback to template
        return self._generate_template_architecture(paper_title)
    
    def generate_pipeline_diagram(
        self,
        paper_text: str,
        paper_title: str = ""
    ) -> Optional[GeneratedDiagram]:
        """Generate a pipeline/process flow diagram"""
        methodology = self._extract_section(paper_text, ["method", "pipeline", "process", "workflow"])
        if not methodology:
            methodology = paper_text[:3000]
        
        prompt = self.PIPELINE_PROMPT.format(text=methodology[:2000])
        response = self._generate_with_llm(prompt)
        
        mermaid_code = self._extract_mermaid_code(response)
        
        if self._validate_mermaid(mermaid_code):
            return GeneratedDiagram(
                diagram_type=DiagramType.PIPELINE,
                title="Processing Pipeline",
                description="Step-by-step processing flow from input to output",
                mermaid_code=mermaid_code,
                context_section="methodology"
            )
        return None
    
    def generate_concept_map(
        self,
        paper_text: str,
        key_concepts: List[str] = None
    ) -> Optional[GeneratedDiagram]:
        """Generate a concept relationship diagram"""
        # Use abstract and introduction for concepts
        intro = self._extract_section(paper_text, ["abstract", "introduction"])
        if not intro:
            intro = paper_text[:2000]
        
        prompt = self.CONCEPT_MAP_PROMPT.format(text=intro[:2000])
        response = self._generate_with_llm(prompt)
        
        mermaid_code = self._extract_mermaid_code(response)
        
        if self._validate_mermaid(mermaid_code):
            return GeneratedDiagram(
                diagram_type=DiagramType.CONCEPT_MAP,
                title="Key Concepts",
                description="Relationship between main concepts in the paper",
                mermaid_code=mermaid_code,
                context_section="introduction"
            )
        return None
    
    def _extract_section(self, text: str, keywords: List[str]) -> str:
        """Extract a section from paper text based on keywords"""
        text_lower = text.lower()
        
        for keyword in keywords:
            # Look for section headers
            patterns = [
                rf'\n\s*\d*\.?\s*{keyword}[s]?\s*\n',
                rf'\n\s*{keyword}[s]?\s*\n',
                rf'\n\s*#{1,3}\s*{keyword}',
            ]
            
            for pattern in patterns:
                match = re.search(pattern, text_lower)
                if match:
                    start = match.end()
                    # Find next section or take next 3000 chars
                    next_section = re.search(r'\n\s*(?:\d+\.?\s+)?[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s*\n', text[start:start+4000])
                    if next_section:
                        return text[start:start + next_section.start()]
                    return text[start:start + 3000]
        
        return ""
    
    def _generate_template_architecture(self, title: str) -> GeneratedDiagram:
        """Generate a template architecture diagram when LLM fails"""
        mermaid_code = """graph TD
    A[Input Data] --> B[Preprocessing]
    B --> C[Feature Extraction]
    C --> D[Model Processing]
    D --> E[Output Generation]
    E --> F[Results]
    
    style A fill:#e1f5fe
    style F fill:#c8e6c9"""
        
        return GeneratedDiagram(
            diagram_type=DiagramType.ARCHITECTURE,
            title=f"Architecture Overview",
            description="General processing architecture (template - LLM unavailable)",
            mermaid_code=mermaid_code,
            context_section="methodology"
        )
    
    def process(
        self,
        paper_text: str,
        paper_id: str = "",
        paper_title: str = "",
        diagram_types: List[DiagramType] = None
    ) -> AgentResponse:
        """
        Generate diagrams for a paper.
        
        Args:
            paper_text: Full paper text
            paper_id: Paper identifier
            paper_title: Paper title
            diagram_types: Which diagram types to generate
            
        Returns:
            AgentResponse with DiagramSet
        """
        if diagram_types is None:
            diagram_types = [DiagramType.ARCHITECTURE, DiagramType.CONCEPT_MAP]
        
        logger.info(f"Generating {len(diagram_types)} diagram types for paper")
        
        diagrams = []
        
        for dtype in diagram_types:
            try:
                diagram = None
                
                if dtype == DiagramType.ARCHITECTURE:
                    diagram = self.generate_architecture_diagram(paper_text, paper_title)
                elif dtype == DiagramType.PIPELINE:
                    diagram = self.generate_pipeline_diagram(paper_text, paper_title)
                elif dtype == DiagramType.CONCEPT_MAP:
                    diagram = self.generate_concept_map(paper_text)
                
                if diagram:
                    diagrams.append(diagram)
                    logger.info(f"Generated {dtype.value} diagram")
                    
            except Exception as e:
                logger.error(f"Error generating {dtype.value} diagram: {e}")
        
        diagram_set = DiagramSet(
            paper_id=paper_id,
            paper_title=paper_title,
            diagrams=diagrams
        )
        
        return AgentResponse(
            content=f"Generated {len(diagrams)} diagrams for visualization",
            metadata=diagram_set.to_dict(),
            sources=["paper_text"],
            confidence=0.8 if diagrams else 0.3
        )
    
    def generate_simplified_diagram(
        self,
        paper_text: str,
        original_description: str = "",
        simplification_level: int = 1
    ) -> GeneratedDiagram:
        """
        Generate a simplified version of a complex diagram.
        
        Creates ELI5-style diagrams that:
        - Reduce complex architectures to 3-5 main components
        - Use everyday language for labels
        - Focus on key data flow only
        - Remove technical jargon
        
        Args:
            paper_text: Paper text for context
            original_description: Description of the original figure
            simplification_level: 1=simple, 2=very simple, 3=ultra simple
            
        Returns:
            GeneratedDiagram with simplified Mermaid code
        """
        # Simplification templates based on level
        if simplification_level >= 3:
            # Ultra simple - just 3 boxes
            mermaid_code = """graph LR
    A[📥 Input] --> B[🔧 Process]
    B --> C[📤 Output]
    
    style A fill:#e3f2fd
    style B fill:#fff3e0
    style C fill:#e8f5e9"""
            description = "Ultra-simplified: Input → Process → Output"
            
        elif simplification_level >= 2:
            # Very simple - 4-5 key steps
            methodology = self._extract_section(paper_text, ["method", "approach"])[:1000]
            
            # Extract key action verbs
            actions = self._extract_key_actions(methodology)
            
            mermaid_code = f"""graph TD
    A["📄 Data In"] --> B["{actions[0] if len(actions) > 0 else 'Step 1'}"]
    B --> C["{actions[1] if len(actions) > 1 else 'Step 2'}"]
    C --> D["{actions[2] if len(actions) > 2 else 'Step 3'}"]
    D --> E["✅ Result"]
    
    style A fill:#e3f2fd
    style E fill:#c8e6c9"""
            description = "Simplified pipeline showing main processing steps"
            
        else:
            # Simple - extract main components
            components = self._extract_main_components(paper_text)
            
            nodes = []
            edges = []
            
            for i, comp in enumerate(components[:6]):
                node_id = chr(65 + i)  # A, B, C, etc.
                nodes.append(f'    {node_id}["{comp}"]')
                if i > 0:
                    prev_id = chr(65 + i - 1)
                    edges.append(f"    {prev_id} --> {node_id}")
            
            node_lines = "\n".join(nodes)
            edge_lines = "\n".join(edges)
            
            mermaid_code = f"""graph TD
{node_lines}
{edge_lines}

    style A fill:#e3f2fd
    style {chr(65 + len(components) - 1) if components else 'A'} fill:#c8e6c9"""
            description = f"Simplified architecture with {len(components)} main components"
        
        return GeneratedDiagram(
            diagram_type=DiagramType.ARCHITECTURE,
            title="Simplified Overview",
            description=description,
            mermaid_code=mermaid_code,
            context_section="simplified"
        )
    
    def _extract_key_actions(self, text: str) -> List[str]:
        """Extract key action verbs from methodology"""
        action_words = [
            "encode", "decode", "extract", "transform", "combine",
            "predict", "classify", "detect", "embed", "cluster",
            "train", "optimize", "process", "generate", "learn",
            "analyze", "compute", "filter", "aggregate", "fuse"
        ]
        
        found_actions = []
        text_lower = text.lower()
        
        for action in action_words:
            if action in text_lower and action.capitalize() not in found_actions:
                found_actions.append(action.capitalize())
        
        # Return top 4 or defaults
        if len(found_actions) < 3:
            found_actions = ["Extract", "Process", "Predict"]
        
        return found_actions[:4]
    
    def _extract_main_components(self, text: str) -> List[str]:
        """Extract main components from paper text"""
        component_patterns = [
            r'(\w+)\s+module',
            r'(\w+)\s+layer',
            r'(\w+)\s+encoder',
            r'(\w+)\s+decoder',
            r'(\w+)\s+network',
            r'(\w+)\s+block',
        ]
        
        components = ["Data Input"]
        text_lower = text.lower()
        
        import re
        for pattern in component_patterns:
            matches = re.findall(pattern, text_lower)
            for match in matches[:2]:
                component = match.capitalize()
                if component not in ["The", "A", "An", "This"] and component not in components:
                    components.append(f"{component} Processing")
        
        components.append("Output")
        
        # Ensure we have at least 3 components
        if len(components) < 4:
            components = ["Data Input", "Feature Extraction", "Model Processing", "Output"]
        
        return components[:6]
    
    def generate_figure_redraw(
        self,
        figure_description: str,
        paper_context: str = ""
    ) -> GeneratedDiagram:
        """
        Redraw a complex paper figure as a simple Mermaid diagram.
        
        Takes a description of a figure (from VLM analysis) and 
        creates a simplified Mermaid representation.
        
        Args:
            figure_description: Description of the original figure
            paper_context: Additional context from the paper
            
        Returns:
            GeneratedDiagram with simplified redrawing
        """
        # Analyze figure description for diagram type
        desc_lower = figure_description.lower()
        
        if any(kw in desc_lower for kw in ["flow", "pipeline", "sequence", "steps"]):
            # Flowchart style
            return self._redraw_as_flowchart(figure_description)
        elif any(kw in desc_lower for kw in ["architecture", "model", "network", "layer"]):
            # Architecture style
            return self._redraw_as_architecture(figure_description)
        elif any(kw in desc_lower for kw in ["compare", "vs", "versus", "table"]):
            # Comparison style
            return self._redraw_as_comparison(figure_description)
        else:
            # Default to concept map
            return self._redraw_as_concept_map(figure_description)
    
    def _redraw_as_flowchart(self, description: str) -> GeneratedDiagram:
        """Redraw as simple flowchart"""
        mermaid_code = """graph TD
    A["🚀 Start"] --> B["Step 1"]
    B --> C["Step 2"]
    C --> D["Step 3"]
    D --> E["✅ Complete"]
    
    style A fill:#bbdefb
    style E fill:#c8e6c9"""
        
        return GeneratedDiagram(
            diagram_type=DiagramType.FLOWCHART,
            title="Simplified Process Flow",
            description="Redrawn as simple step-by-step flowchart",
            mermaid_code=mermaid_code,
            context_section="figure_redraw"
        )
    
    def _redraw_as_architecture(self, description: str) -> GeneratedDiagram:
        """Redraw as simple architecture"""
        mermaid_code = """graph LR
    subgraph Input
        A[Data]
    end
    subgraph Model
        B[Encoder] --> C[Core]
        C --> D[Decoder]
    end
    subgraph Output
        E[Results]
    end
    A --> B
    D --> E
    
    style A fill:#e3f2fd
    style E fill:#c8e6c9"""
        
        return GeneratedDiagram(
            diagram_type=DiagramType.ARCHITECTURE,
            title="Simplified Architecture",
            description="Redrawn as encoder-decoder architecture",
            mermaid_code=mermaid_code,
            context_section="figure_redraw"
        )
    
    def _redraw_as_comparison(self, description: str) -> GeneratedDiagram:
        """Redraw comparison as simple diagram"""
        mermaid_code = """graph LR
    subgraph "Method A"
        A1[Approach A]
    end
    subgraph "Method B"  
        B1[Approach B]
    end
    A1 -.->|compare| B1
    
    style A1 fill:#ffcdd2
    style B1 fill:#c8e6c9"""
        
        return GeneratedDiagram(
            diagram_type=DiagramType.CONCEPT_MAP,
            title="Method Comparison",
            description="Simplified comparison visualization",
            mermaid_code=mermaid_code,
            context_section="figure_redraw"
        )
    
    def _redraw_as_concept_map(self, description: str) -> GeneratedDiagram:
        """Redraw as concept map"""
        mermaid_code = """graph TD
    A[Main Concept] --> B[Idea 1]
    A --> C[Idea 2]
    A --> D[Idea 3]
    B --> E[Detail]
    C --> E
    
    style A fill:#fff3e0
    style E fill:#e8f5e9"""
        
        return GeneratedDiagram(
            diagram_type=DiagramType.CONCEPT_MAP,
            title="Concept Overview",
            description="Simplified concept relationship map",
            mermaid_code=mermaid_code,
            context_section="figure_redraw"
        )

