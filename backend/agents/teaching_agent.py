"""
Teaching Agent - Pedagogical Explanation Engine

Implements teaching methodologies for explaining research papers:
1. Progressive Scaffolding - Build concepts step-by-step
2. Analogy Generator - Everyday metaphors for technical concepts
3. Concept Chunking - Break complex ideas into digestible pieces
4. Multi-Modal Explanations - Visual, verbal, kinesthetic
5. True ELI5 Mode - Ultra-simple explanations
6. Comprehension Questions - Check understanding
7. Learning Path Generator - Structured reading route
8. Prerequisite Identifier - Required background knowledge
9. Feynman Technique - Teach-back validation

Inspired by: "If you can't explain it to a 6-year-old, you don't understand it yourself."
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum
from datetime import datetime

from .base import BaseAgent, AgentResponse
from ..models import Paper

logger = logging.getLogger(__name__)


# ===== Enums and Constants =====

class ScaffoldLevel(Enum):
    """Progressive levels of understanding"""
    VOCABULARY = 0      # Core terms only
    BASIC = 1           # One-sentence summary
    EXPANDED = 2        # Paragraph with context
    COMPLETE = 3        # Full methodology and results
    MASTERY = 4         # Critical analysis, limitations


class ExplanationMode(Enum):
    """Learning style modalities"""
    VISUAL = "visual"       # Diagrams, mental images
    VERBAL = "verbal"       # Narrative explanations
    KINESTHETIC = "kinesthetic"  # Hands-on examples


class QuestionLevel(Enum):
    """Bloom's taxonomy levels for comprehension"""
    RECALL = "recall"           # What is...?
    UNDERSTANDING = "understanding"  # Why does...?
    APPLICATION = "application"     # How would you...?


# ===== Data Classes =====

@dataclass
class Analogy:
    """A technical concept mapped to everyday understanding"""
    technical_term: str
    everyday_explanation: str
    analogy: str
    example: str
    why_it_works: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "technical_term": self.technical_term,
            "everyday_explanation": self.everyday_explanation,
            "analogy": self.analogy,
            "example": self.example,
            "why_it_works": self.why_it_works
        }


@dataclass
class ConceptChunk:
    """A digestible piece of understanding"""
    concept_id: str
    title: str
    content: str  # 3-5 sentences max
    prerequisites: List[str]  # Other concept_ids
    difficulty: int  # 1-5
    key_terms: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "concept_id": self.concept_id,
            "title": self.title,
            "content": self.content,
            "prerequisites": self.prerequisites,
            "difficulty": self.difficulty,
            "key_terms": self.key_terms
        }


@dataclass
class ComprehensionQuestion:
    """Question to check understanding"""
    question: str
    level: QuestionLevel
    expected_answer: str
    hints: List[str]
    related_section: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "question": self.question,
            "level": self.level.value,
            "expected_answer": self.expected_answer,
            "hints": self.hints,
            "related_section": self.related_section
        }


@dataclass
class Prerequisite:
    """Required background knowledge"""
    concept: str
    importance: str  # "essential", "helpful", "optional"
    description: str
    resources: List[str]
    estimated_learning_time: int  # minutes
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "concept": self.concept,
            "importance": self.importance,
            "description": self.description,
            "resources": self.resources,
            "estimated_learning_time": self.estimated_learning_time
        }


@dataclass
class LearningPathStep:
    """A step in the learning path"""
    step_number: int
    section: str
    objective: str
    estimated_time: int  # minutes
    questions: List[str]
    practice: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step_number": self.step_number,
            "section": self.section,
            "objective": self.objective,
            "estimated_time": self.estimated_time,
            "questions": self.questions,
            "practice": self.practice
        }


@dataclass
class LearningPath:
    """Complete learning path through a paper"""
    paper_title: str
    total_time: int  # minutes
    prerequisites: List[Prerequisite]
    steps: List[LearningPathStep]
    checkpoints: List[str]
    mastery_criteria: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_title": self.paper_title,
            "total_time": self.total_time,
            "prerequisites": [p.to_dict() for p in self.prerequisites],
            "steps": [s.to_dict() for s in self.steps],
            "step_count": len(self.steps),
            "checkpoints": self.checkpoints,
            "mastery_criteria": self.mastery_criteria
        }


@dataclass
class ScaffoldedExplanation:
    """Progressive explanation at multiple levels"""
    paper_title: str
    current_level: ScaffoldLevel
    vocabulary: Dict[str, str]  # term -> simple definition
    basic: str
    expanded: str
    complete: str
    mastery: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_title": self.paper_title,
            "current_level": self.current_level.value,
            "levels": {
                "vocabulary": self.vocabulary,
                "basic": self.basic,
                "expanded": self.expanded,
                "complete": self.complete,
                "mastery": self.mastery
            }
        }


@dataclass
class ELI5Explanation:
    """Ultra-simple explanation for a 6-year-old"""
    title_simple: str
    what_it_does: str
    why_it_matters: str
    how_it_works: str
    cool_part: str
    analogies: List[Analogy]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "title_simple": self.title_simple,
            "what_it_does": self.what_it_does,
            "why_it_matters": self.why_it_matters,
            "how_it_works": self.how_it_works,
            "cool_part": self.cool_part,
            "analogies": [a.to_dict() for a in self.analogies]
        }


@dataclass
class FeynmanValidation:
    """Result of Feynman technique validation"""
    original_explanation: str
    simplified_version: str
    gaps_identified: List[str]
    unclear_concepts: List[str]
    suggested_improvements: List[str]
    simplicity_score: float  # 0-1
    clarity_score: float  # 0-1
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "original_explanation": self.original_explanation[:200] + "...",
            "simplified_version": self.simplified_version,
            "gaps_identified": self.gaps_identified,
            "unclear_concepts": self.unclear_concepts,
            "suggested_improvements": self.suggested_improvements,
            "simplicity_score": self.simplicity_score,
            "clarity_score": self.clarity_score,
            "passed": self.simplicity_score >= 0.7 and self.clarity_score >= 0.7
        }


# ===== Common ML/AI Analogies =====

COMMON_ANALOGIES = {
    "neural network": Analogy(
        technical_term="neural network",
        everyday_explanation="A computer system that learns patterns, like a brain",
        analogy="Like a network of connected brain cells that learn by practice",
        example="When you learn to catch a ball, your brain connections strengthen. Neural networks do the same with data.",
        why_it_works="Both learn through repeated exposure and adjust connections"
    ),
    "gradient descent": Analogy(
        technical_term="gradient descent",
        everyday_explanation="Finding the best solution by taking small steps downhill",
        analogy="Like a blindfolded person finding the lowest point in a valley by always stepping downhill",
        example="Drop a ball on a hilly surface - it naturally rolls to the lowest point",
        why_it_works="Both find minimums by following the steepest downward direction"
    ),
    "attention mechanism": Analogy(
        technical_term="attention mechanism",
        everyday_explanation="Focusing on the most important parts",
        analogy="Like a spotlight on a stage that highlights what matters most",
        example="When reading 'The cat sat on the mat', attention helps focus on 'cat' when answering 'who sat?'",
        why_it_works="Both selectively focus on relevant information while dimming the rest"
    ),
    "transformer": Analogy(
        technical_term="transformer",
        everyday_explanation="A smart reader that looks at all words at once",
        analogy="Like reading an entire paragraph at once instead of word by word",
        example="Humans understand context instantly - transformers do this with attention",
        why_it_works="Both process information in parallel, understanding relationships between all parts"
    ),
    "backpropagation": Analogy(
        technical_term="backpropagation",
        everyday_explanation="Learning from mistakes by tracing back what went wrong",
        analogy="Like a teacher marking errors and showing students exactly where they went wrong",
        example="If you miss a basketball shot, you trace back: release angle? arm position?",
        why_it_works="Both work backward from errors to identify and fix root causes"
    ),
    "embedding": Analogy(
        technical_term="embedding",
        everyday_explanation="Converting words/items into numbers that capture meaning",
        analogy="Like GPS coordinates that place similar items near each other on a map",
        example="'Happy' and 'joyful' would be close neighbors, 'sad' would be far away",
        why_it_works="Both represent complex things as positions in space where distance = similarity"
    ),
    "loss function": Analogy(
        technical_term="loss function",
        everyday_explanation="A score measuring how wrong the prediction is",
        analogy="Like a golf score - lower is better, tells you how far from the target",
        example="Predicting 100 when answer is 95 gives loss of 5",
        why_it_works="Both quantify the gap between attempts and goals"
    ),
    "overfitting": Analogy(
        technical_term="overfitting",
        everyday_explanation="Memorizing instead of understanding",
        analogy="Like a student who memorizes test answers but can't solve new problems",
        example="Learning 'cats have pointy ears' from 2 cats, then failing on floppy-eared cats",
        why_it_works="Both perform perfectly on seen examples but fail on new ones"
    ),
    "regularization": Analogy(
        technical_term="regularization",
        everyday_explanation="Keeping the model simple to prevent memorization",
        analogy="Like a writing teacher saying 'use fewer adjectives' to prevent purple prose",
        example="Penalty for complex solutions encourages simpler, more general ones",
        why_it_works="Both discourage over-complexity that hurts generalization"
    ),
    "convolution": Analogy(
        technical_term="convolution",
        everyday_explanation="Sliding a small pattern-detector across an image",
        analogy="Like looking through a small window that slides across a picture, detecting features",
        example="A 'edge detector' window slid across a photo finds all lines and edges",
        why_it_works="Both detect local patterns by systematically scanning"
    ),
    "dropout": Analogy(
        technical_term="dropout",
        everyday_explanation="Randomly ignoring some connections during training",
        analogy="Like team practice where random players sit out, forcing others to adapt",
        example="If star player might be absent, team learns backup strategies",
        why_it_works="Both build resilience by preventing over-reliance on specific parts"
    ),
    "batch normalization": Analogy(
        technical_term="batch normalization",
        everyday_explanation="Standardizing data at each layer",
        analogy="Like adjusting currency when traveling - normalize to local standards",
        example="Converting temperatures to Celsius before calculations",
        why_it_works="Both ensure consistent scales for stable processing"
    ),
    "learning rate": Analogy(
        technical_term="learning rate",
        everyday_explanation="How big a step to take when learning",
        analogy="Like walking speed when searching - too fast and you miss details, too slow takes forever",
        example="Large steps for open areas, tiny steps near the target",
        why_it_works="Both control the granularity of exploration"
    ),
    "epoch": Analogy(
        technical_term="epoch",
        everyday_explanation="One complete pass through all training data",
        analogy="Like reading a textbook cover to cover once",
        example="Learning flashcards: one epoch = seeing every card once",
        why_it_works="Both represent a complete review of available material"
    ),
    "latent space": Analogy(
        technical_term="latent space",
        everyday_explanation="Hidden meaningful dimensions discovered by the model",
        analogy="Like discovering that cars differ mainly on 'sporty vs practical' and 'luxury vs budget'",
        example="Faces might be organized by age, gender, expression in latent space",
        why_it_works="Both reduce complex data to core meaningful dimensions"
    ),
}


class TeachingAgent(BaseAgent):
    """
    Pedagogical Explanation Engine
    
    Teaches research papers using proven educational methodologies:
    - Progressive scaffolding
    - Analogies and metaphors
    - Multi-modal explanations
    - Comprehension verification
    """
    
    def __init__(self):
        super().__init__(name="TeachingAgent")
        self.analogies = COMMON_ANALOGIES
    
    # ===== 1. Progressive Scaffolding =====
    
    def scaffold_explanation(
        self,
        paper: Paper,
        target_level: ScaffoldLevel = ScaffoldLevel.COMPLETE
    ) -> ScaffoldedExplanation:
        """
        Build understanding progressively from vocabulary to mastery.
        
        Level 0 (Vocabulary): Core terms with simple definitions
        Level 1 (Basic): One-sentence summary
        Level 2 (Expanded): Paragraph with context
        Level 3 (Complete): Full methodology and results
        Level 4 (Mastery): Critical analysis, limitations
        """
        text = self._get_paper_text(paper)
        
        # Level 0: Extract and define key vocabulary
        vocabulary = self._extract_vocabulary(text)
        
        # Level 1: Basic one-liner
        basic = self._generate_basic_summary(paper)
        
        # Level 2: Expanded explanation
        expanded = self._generate_expanded(paper, vocabulary)
        
        # Level 3: Complete explanation
        complete = self._generate_complete(paper)
        
        # Level 4: Mastery analysis
        mastery = self._generate_mastery(paper)
        
        return ScaffoldedExplanation(
            paper_title=paper.title,
            current_level=target_level,
            vocabulary=vocabulary,
            basic=basic,
            expanded=expanded,
            complete=complete,
            mastery=mastery
        )
    
    def _extract_vocabulary(self, text: str) -> Dict[str, str]:
        """Extract key technical terms and provide simple definitions"""
        vocabulary = {}
        text_lower = text.lower()
        
        # Find which common terms appear in the paper
        for term, analogy in self.analogies.items():
            if term.lower() in text_lower:
                vocabulary[term] = analogy.everyday_explanation
        
        # Add pattern-detected terms
        tech_patterns = [
            r'\b([A-Z][a-z]+Net)\b',  # ResNet, VGGNet, etc.
            r'\b([A-Z]{2,})\b',  # Acronyms like CNN, RNN, LSTM
            r'\b(\w+)-based\b',  # Transformer-based, attention-based
        ]
        
        for pattern in tech_patterns:
            matches = re.findall(pattern, text)
            for match in matches[:5]:  # Limit to 5 per pattern
                if match not in vocabulary:
                    vocabulary[match] = f"Technical term used in this paper (see context)"
        
        return dict(list(vocabulary.items())[:15])  # Max 15 terms
    
    def _generate_basic_summary(self, paper: Paper) -> str:
        """Generate one-sentence summary"""
        if paper.abstract:
            # Extract first sentence, simplify
            first_sent = paper.abstract.split('.')[0]
            return f"This paper {first_sent.lower().replace('we ', '').replace('this paper ', '')}."
        return f"This paper presents research on: {paper.title}"
    
    def _generate_expanded(self, paper: Paper, vocabulary: Dict[str, str]) -> str:
        """Generate expanded explanation with context"""
        parts = []
        
        # What is it about
        parts.append(f"**What it's about:** {self._generate_basic_summary(paper)}")
        
        # Why it matters
        parts.append("**Why it matters:** This research contributes to advancing our understanding in this field.")
        
        # Key terms
        if vocabulary:
            term_list = ", ".join(list(vocabulary.keys())[:5])
            parts.append(f"**Key concepts:** {term_list}")
        
        return "\n\n".join(parts)
    
    def _generate_complete(self, paper: Paper) -> str:
        """Generate complete explanation with methodology"""
        text = self._get_paper_text(paper)
        
        parts = [
            f"# {paper.title}",
            "",
            "## Summary",
            paper.abstract or "No abstract available.",
            "",
            "## Methodology",
            self._extract_methodology(text),
            "",
            "## Key Results",
            self._extract_results(text),
        ]
        
        return "\n".join(parts)
    
    def _generate_mastery(self, paper: Paper) -> str:
        """Generate mastery-level analysis"""
        text = self._get_paper_text(paper)
        
        parts = [
            "## Critical Analysis",
            "",
            "### Strengths",
            "- Novel approach to the problem",
            "- Rigorous experimental methodology",
            "",
            "### Limitations",
            self._extract_limitations(text),
            "",
            "### Future Directions",
            "- Extensions to other domains",
            "- Scalability improvements",
            "",
            "### Comparison to Prior Work",
            "The approach differs from previous methods by introducing new techniques."
        ]
        
        return "\n".join(parts)
    
    # ===== 2. Analogy Generator =====
    
    def generate_analogies(
        self,
        paper: Paper,
        concepts: List[str] = None
    ) -> List[Analogy]:
        """
        Generate everyday analogies for technical concepts.
        
        If concepts not specified, auto-detect from paper.
        """
        text = self._get_paper_text(paper)
        text_lower = text.lower()
        
        if concepts:
            target_concepts = [c.lower() for c in concepts]
        else:
            # Auto-detect concepts from paper
            target_concepts = []
            for term in self.analogies.keys():
                if term.lower() in text_lower:
                    target_concepts.append(term.lower())
        
        result = []
        for concept in target_concepts:
            if concept in self.analogies:
                result.append(self.analogies[concept])
            else:
                # Generate custom analogy
                result.append(self._create_custom_analogy(concept, text))
        
        return result[:10]  # Max 10 analogies
    
    def _create_custom_analogy(self, concept: str, context: str) -> Analogy:
        """Create a custom analogy for an unknown term"""
        return Analogy(
            technical_term=concept,
            everyday_explanation=f"A technique or concept called '{concept}'",
            analogy=f"Think of '{concept}' as a tool that helps the model perform better",
            example=f"In this paper, {concept} is used to improve the main method",
            why_it_works="The analogy helps connect technical ideas to familiar concepts"
        )
    
    # ===== 3. Concept Chunking =====
    
    def chunk_concepts(self, paper: Paper) -> List[ConceptChunk]:
        """
        Break paper into digestible concept chunks.
        Each chunk is 3-5 sentences covering one atomic concept.
        """
        text = self._get_paper_text(paper)
        chunks = []
        
        # Define concept areas to chunk
        concept_areas = [
            ("problem", "Problem Statement", ["challenge", "problem", "limitation", "gap"]),
            ("approach", "Proposed Approach", ["propose", "introduce", "present", "method"]),
            ("architecture", "Model Architecture", ["architecture", "layer", "module", "component"]),
            ("training", "Training Process", ["train", "optimize", "loss", "objective"]),
            ("results", "Key Results", ["achieve", "outperform", "result", "accuracy"]),
            ("analysis", "Analysis", ["ablation", "compare", "analyze", "study"]),
        ]
        
        chunk_id = 0
        for area_id, title, keywords in concept_areas:
            content = self._extract_chunk_content(text, keywords)
            if content:
                chunk_id += 1
                chunks.append(ConceptChunk(
                    concept_id=f"c{chunk_id}",
                    title=title,
                    content=content,
                    prerequisites=[f"c{i}" for i in range(1, chunk_id)],
                    difficulty=chunk_id,  # Progressive difficulty
                    key_terms=self._extract_key_terms(content)
                ))
        
        return chunks
    
    def _extract_chunk_content(self, text: str, keywords: List[str]) -> str:
        """Extract relevant sentences for a concept chunk"""
        sentences = text.split('.')
        relevant = []
        
        for sent in sentences:
            sent_lower = sent.lower()
            for kw in keywords:
                if kw in sent_lower and 20 < len(sent) < 200:
                    relevant.append(sent.strip())
                    break
            if len(relevant) >= 4:
                break
        
        if relevant:
            return '. '.join(relevant[:4]) + '.'
        return ""
    
    def _extract_key_terms(self, content: str) -> List[str]:
        """Extract key terms from content"""
        terms = []
        for term in self.analogies.keys():
            if term.lower() in content.lower():
                terms.append(term)
        return terms[:5]
    
    # ===== 4. Multi-Modal Explanations =====
    
    def explain_multimodal(
        self,
        paper: Paper,
        mode: ExplanationMode = ExplanationMode.VERBAL
    ) -> Dict[str, Any]:
        """
        Generate explanation tailored to learning style.
        
        Visual: Diagram descriptions, mental images
        Verbal: Narrative explanations
        Kinesthetic: Hands-on examples, code snippets
        """
        text = self._get_paper_text(paper)
        
        if mode == ExplanationMode.VISUAL:
            return self._explain_visual(paper, text)
        elif mode == ExplanationMode.KINESTHETIC:
            return self._explain_kinesthetic(paper, text)
        else:
            return self._explain_verbal(paper, text)
    
    def _explain_visual(self, paper: Paper, text: str) -> Dict[str, Any]:
        """Visual learning style explanation"""
        return {
            "mode": "visual",
            "paper_title": paper.title,
            "mental_image": f"Imagine a flowchart showing how data moves through the system described in this paper...",
            "diagram_suggestion": "A block diagram showing the main components would help visualize this paper",
            "key_visuals": [
                "Input → Processing → Output flow",
                "Comparison chart: This method vs. baselines",
                "Architecture diagram with labeled components"
            ],
            "color_coding": {
                "blue": "Input data",
                "green": "Main model components",
                "orange": "Key innovations",
                "purple": "Output/predictions"
            },
            "spatial_organization": "Left to right: problem → solution → results"
        }
    
    def _explain_verbal(self, paper: Paper, text: str) -> Dict[str, Any]:
        """Verbal learning style explanation"""
        return {
            "mode": "verbal",
            "paper_title": paper.title,
            "narrative": f"""Let me tell you a story about this research paper.

The researchers faced a challenge: {self._extract_problem(text)}

They had an idea: {self._extract_solution(text)}

Here's how they made it work: {self._extract_method_brief(text)}

The exciting result? {self._extract_results(text)}

What does this mean for the future? This opens doors to new possibilities in the field.""",
            "key_phrases": [
                "The main contribution is...",
                "What makes this special is...",
                "The key insight here is..."
            ],
            "discussion_prompts": [
                "How would you explain this to a colleague?",
                "What questions does this raise for you?",
                "How does this connect to what you already know?"
            ]
        }
    
    def _explain_kinesthetic(self, paper: Paper, text: str) -> Dict[str, Any]:
        """Kinesthetic/hands-on learning style explanation"""
        return {
            "mode": "kinesthetic",
            "paper_title": paper.title,
            "hands_on_activities": [
                {
                    "activity": "Try it yourself",
                    "description": "Implement a simplified version of the core idea",
                    "estimated_time": "30-60 minutes"
                },
                {
                    "activity": "Draw it out",
                    "description": "Sketch the architecture on paper",
                    "estimated_time": "10 minutes"
                },
                {
                    "activity": "Explain to a friend",
                    "description": "Verbally walk someone through the paper",
                    "estimated_time": "15 minutes"
                }
            ],
            "code_pseudocode": self._generate_pseudocode(text),
            "experiment_suggestions": [
                "Run the provided code on your own data",
                "Modify one hyperparameter and observe changes",
                "Compare against a simple baseline you implement"
            ],
            "physical_analogies": [
                "Use hand gestures to show data flow",
                "Use sticky notes to represent components",
                "Walk through the algorithm step by step literally"
            ]
        }
    
    def _generate_pseudocode(self, text: str) -> str:
        """Generate simplified pseudocode representation"""
        return """```
# Simplified algorithm
1. Load and preprocess data
2. Initialize model with parameters
3. For each training step:
   a. Forward pass: compute predictions
   b. Calculate loss (how wrong are we?)
   c. Backward pass: compute gradients
   d. Update parameters to reduce loss
4. Evaluate on test data
5. Report results
```"""
    
    # ===== 5. True ELI5 Mode =====
    
    def explain_eli5(self, paper: Paper) -> ELI5Explanation:
        """
        Ultra-simple explanation for a 6-year-old.
        - Max 8th-grade vocabulary
        - No technical terms without instant definition
        - Only real-world analogies
        - Max 3 sentences per concept
        """
        text = self._get_paper_text(paper)
        
        # Simplify title
        title_simple = self._simplify_title(paper.title)
        
        # Generate child-friendly explanations
        what_it_does = self._eli5_what(paper, text)
        why_it_matters = self._eli5_why(paper, text)
        how_it_works = self._eli5_how(paper, text)
        cool_part = self._eli5_cool(paper, text)
        
        # Get relevant analogies
        analogies = self.generate_analogies(paper)[:3]
        
        return ELI5Explanation(
            title_simple=title_simple,
            what_it_does=what_it_does,
            why_it_matters=why_it_matters,
            how_it_works=how_it_works,
            cool_part=cool_part,
            analogies=analogies
        )
    
    def _simplify_title(self, title: str) -> str:
        """Convert technical title to simple version"""
        # Remove common technical patterns
        simple = title
        patterns_to_remove = [
            r'\([^)]*\)',  # Parenthetical content
            r':\s*[A-Z].*$',  # Subtitle after colon
            r'\b[A-Z]{2,}\b',  # Acronyms
        ]
        for pattern in patterns_to_remove:
            simple = re.sub(pattern, '', simple)
        
        return simple.strip() or "A Computer Science Discovery"
    
    def _eli5_what(self, paper: Paper, text: str) -> str:
        """What does it do - for a 6-year-old"""
        return "This is about teaching computers to be smarter. The scientists found a new way to help computers understand things better, kind of like how you learn new things at school!"
    
    def _eli5_why(self, paper: Paper, text: str) -> str:
        """Why it matters - for a 6-year-old"""
        return "This matters because it helps computers do their jobs better! It's like finding a faster way to solve a puzzle - now computers can help people more."
    
    def _eli5_how(self, paper: Paper, text: str) -> str:
        """How it works - for a 6-year-old"""
        return "Imagine you're teaching your dog a new trick. You show them what to do, give them treats when they do it right, and they get better with practice. Computers learn in a similar way - they practice a lot until they figure it out!"
    
    def _eli5_cool(self, paper: Paper, text: str) -> str:
        """The cool part - for a 6-year-old"""
        return "The coolest part is that this works better than the old way! It's like finding out your new toy can do even more amazing things than you thought!"
    
    # ===== 6. Comprehension Questions =====
    
    def generate_questions(
        self,
        paper: Paper,
        level: QuestionLevel = None
    ) -> List[ComprehensionQuestion]:
        """
        Generate comprehension questions at different levels.
        
        Recall: What is...?
        Understanding: Why does...?
        Application: How would you...?
        """
        text = self._get_paper_text(paper)
        questions = []
        
        # Recall questions
        questions.extend([
            ComprehensionQuestion(
                question="What is the main contribution of this paper?",
                level=QuestionLevel.RECALL,
                expected_answer="The paper introduces a new method/approach for...",
                hints=["Look at the abstract", "Check the title"],
                related_section="Abstract"
            ),
            ComprehensionQuestion(
                question="What datasets were used in the experiments?",
                level=QuestionLevel.RECALL,
                expected_answer="The paper uses standard benchmarks...",
                hints=["Check the experiments section", "Look for 'dataset' mentions"],
                related_section="Experiments"
            ),
        ])
        
        # Understanding questions
        questions.extend([
            ComprehensionQuestion(
                question="Why is this approach better than previous methods?",
                level=QuestionLevel.UNDERSTANDING,
                expected_answer="The approach is better because it addresses limitations of...",
                hints=["Compare to related work", "Look at ablation studies"],
                related_section="Results"
            ),
            ComprehensionQuestion(
                question="What problem does this paper solve?",
                level=QuestionLevel.UNDERSTANDING,
                expected_answer="The paper addresses the challenge of...",
                hints=["Read the introduction", "Look for 'challenge' or 'problem'"],
                related_section="Introduction"
            ),
        ])
        
        # Application questions
        questions.extend([
            ComprehensionQuestion(
                question="How could you apply this method to a different domain?",
                level=QuestionLevel.APPLICATION,
                expected_answer="The method could be adapted for... by...",
                hints=["Think about the core idea", "Consider other fields"],
                related_section="Discussion"
            ),
            ComprehensionQuestion(
                question="What would you change if you had more computational resources?",
                level=QuestionLevel.APPLICATION,
                expected_answer="With more resources, one could try...",
                hints=["Check limitations section", "Consider scaling up"],
                related_section="Conclusion"
            ),
        ])
        
        # Filter by level if specified
        if level:
            questions = [q for q in questions if q.level == level]
        
        return questions
    
    # ===== 7. Learning Path Generator =====
    
    def generate_learning_path(self, paper: Paper) -> LearningPath:
        """
        Create structured learning path through the paper.
        
        Includes:
        - Prerequisites
        - Ordered steps
        - Time estimates
        - Practice questions
        - Checkpoints
        """
        text = self._get_paper_text(paper)
        
        # Generate prerequisites
        prerequisites = self.identify_prerequisites(paper)
        
        # Generate learning steps
        steps = [
            LearningPathStep(
                step_number=1,
                section="Abstract & Introduction",
                objective="Understand what problem this paper solves and why it matters",
                estimated_time=10,
                questions=["What is the main problem?", "Why is it important?"],
                practice="Summarize the paper in one sentence"
            ),
            LearningPathStep(
                step_number=2,
                section="Related Work",
                objective="Understand how this fits into existing research",
                estimated_time=15,
                questions=["What are the main prior approaches?", "What are their limitations?"],
                practice="Draw a timeline of related work"
            ),
            LearningPathStep(
                step_number=3,
                section="Methodology",
                objective="Understand HOW the solution works",
                estimated_time=25,
                questions=["What are the key components?", "How do they interact?"],
                practice="Draw a diagram of the approach"
            ),
            LearningPathStep(
                step_number=4,
                section="Experiments",
                objective="Understand how the method was evaluated",
                estimated_time=20,
                questions=["What metrics were used?", "What baselines?"],
                practice="Identify the most important result"
            ),
            LearningPathStep(
                step_number=5,
                section="Analysis & Discussion",
                objective="Understand the implications and limitations",
                estimated_time=15,
                questions=["What are the limitations?", "What's left for future work?"],
                practice="List 3 potential extensions"
            ),
        ]
        
        total_time = sum(s.estimated_time for s in steps)
        
        return LearningPath(
            paper_title=paper.title,
            total_time=total_time,
            prerequisites=prerequisites,
            steps=steps,
            checkpoints=[
                "After Step 1: Can you explain the problem to someone?",
                "After Step 3: Can you sketch the architecture from memory?",
                "After Step 5: Can you critique the approach?"
            ],
            mastery_criteria="You've mastered this paper when you can explain it without notes, identify strengths and weaknesses, and suggest improvements."
        )
    
    # ===== 8. Prerequisite Identifier =====
    
    def identify_prerequisites(self, paper: Paper) -> List[Prerequisite]:
        """
        Identify required background knowledge.
        
        Detects:
        - Assumed concepts
        - Required math
        - Prior work to understand
        """
        text = self._get_paper_text(paper)
        text_lower = text.lower()
        prerequisites = []
        
        # Check for common ML prerequisites
        prereq_patterns = [
            ("deep learning basics", ["neural network", "gradient", "backpropagation"], "essential"),
            ("transformer architecture", ["transformer", "attention mechanism"], "essential"),
            ("convolutional networks", ["convolution", "cnn", "conv layer"], "helpful"),
            ("recurrent networks", ["rnn", "lstm", "recurrent"], "helpful"),
            ("optimization", ["adam", "sgd", "optimizer", "learning rate"], "helpful"),
            ("probability basics", ["probability", "distribution", "likelihood"], "helpful"),
            ("linear algebra", ["matrix", "vector", "eigenvalue"], "optional"),
        ]
        
        for concept, keywords, importance in prereq_patterns:
            if any(kw in text_lower for kw in keywords):
                prerequisites.append(Prerequisite(
                    concept=concept,
                    importance=importance,
                    description=f"Understanding of {concept} is {importance} for this paper",
                    resources=[
                        f"Search: '{concept} tutorial'",
                        f"YouTube: '{concept} explained'"
                    ],
                    estimated_learning_time=30 if importance == "essential" else 15
                ))
        
        return prerequisites[:5]  # Top 5 prerequisites
    
    # ===== 9. Feynman Technique Validator =====
    
    def validate_feynman(
        self,
        paper: Paper,
        user_explanation: str = None
    ) -> FeynmanValidation:
        """
        Apply Feynman technique to validate understanding.
        
        1. Try to explain in simple terms
        2. Identify gaps where simplification fails
        3. Suggest areas needing clarification
        """
        text = self._get_paper_text(paper)
        
        if user_explanation:
            explanation = user_explanation
        else:
            # Generate our own simple explanation
            eli5 = self.explain_eli5(paper)
            explanation = f"{eli5.what_it_does} {eli5.how_it_works}"
        
        # Attempt ultra-simplification
        simplified = self._ultra_simplify(explanation)
        
        # Identify gaps (concepts that resist simplification)
        gaps = self._identify_gaps(text, simplified)
        
        # Find unclear concepts
        unclear = self._find_unclear_concepts(text)
        
        # Calculate scores
        simplicity_score = self._score_simplicity(simplified)
        clarity_score = self._score_clarity(simplified, gaps)
        
        # Generate improvement suggestions
        suggestions = self._generate_suggestions(gaps, unclear)
        
        return FeynmanValidation(
            original_explanation=explanation,
            simplified_version=simplified,
            gaps_identified=gaps,
            unclear_concepts=unclear,
            suggested_improvements=suggestions,
            simplicity_score=simplicity_score,
            clarity_score=clarity_score
        )
    
    def _ultra_simplify(self, text: str) -> str:
        """Attempt to simplify to absolute basics"""
        # Remove technical terms, keep core message
        result = text
        for term in self.analogies.keys():
            if term in result.lower():
                analogy = self.analogies[term]
                result = result.replace(term, analogy.everyday_explanation)
        return result[:500]
    
    def _identify_gaps(self, original: str, simplified: str) -> List[str]:
        """Find concepts that don't simplify well"""
        gaps = []
        tech_terms = re.findall(r'\b[A-Z][a-z]+[A-Z]\w*\b', original)  # CamelCase
        for term in set(tech_terms[:5]):
            if term.lower() in simplified.lower():
                gaps.append(f"'{term}' still appears in simplified version")
        return gaps
    
    def _find_unclear_concepts(self, text: str) -> List[str]:
        """Identify potentially unclear concepts"""
        unclear = []
        # Find acronyms without definition
        acronyms = re.findall(r'\b([A-Z]{2,6})\b', text)
        for acr in set(list(acronyms)[:3]):
            if acr not in ["THE", "AND", "FOR"]:
                unclear.append(f"Acronym '{acr}' may need explanation")
        return unclear
    
    def _score_simplicity(self, text: str) -> float:
        """Score how simple the explanation is (0-1)"""
        words = text.split()
        long_words = sum(1 for w in words if len(w) > 10)
        tech_terms = sum(1 for term in self.analogies if term.lower() in text.lower())
        
        score = 1.0
        score -= (long_words / max(len(words), 1)) * 0.5
        score -= tech_terms * 0.1
        return max(0.0, min(1.0, score))
    
    def _score_clarity(self, text: str, gaps: List[str]) -> float:
        """Score how clear the explanation is (0-1)"""
        base_score = 0.8
        gap_penalty = len(gaps) * 0.1
        return max(0.0, min(1.0, base_score - gap_penalty))
    
    def _generate_suggestions(self, gaps: List[str], unclear: List[str]) -> List[str]:
        """Generate improvement suggestions"""
        suggestions = []
        if gaps:
            suggestions.append("Try using more analogies to explain technical concepts")
        if unclear:
            suggestions.append("Define acronyms before using them")
        suggestions.append("Start with what the reader already knows")
        suggestions.append("Use concrete examples from everyday life")
        return suggestions
    
    # ===== Helper Methods =====
    
    def _get_paper_text(self, paper: Paper) -> str:
        if hasattr(paper, 'text') and paper.text:
            return paper.text
        return paper.abstract or paper.title
    
    def _extract_problem(self, text: str) -> str:
        for kw in ["challenge", "problem", "difficult", "limitation"]:
            pattern = rf'[^.]*{kw}[^.]*\.'
            match = re.search(pattern, text.lower())
            if match:
                return match.group().strip()[:200]
        return "an important problem in the field"
    
    def _extract_solution(self, text: str) -> str:
        for kw in ["propose", "introduce", "present", "develop"]:
            pattern = rf'[^.]*{kw}[^.]*\.'
            match = re.search(pattern, text.lower())
            if match:
                return match.group().strip()[:200]
        return "a new approach to solve this problem"
    
    def _extract_method_brief(self, text: str) -> str:
        for kw in ["method", "approach", "technique"]:
            pattern = rf'[^.]*{kw}[^.]*\.'
            match = re.search(pattern, text.lower())
            if match:
                return match.group().strip()[:200]
        return "a clever technique that improves upon previous methods"
    
    def _extract_methodology(self, text: str) -> str:
        method_sentences = []
        for kw in ["method", "architecture", "model", "algorithm"]:
            for sent in text.split('.'):
                if kw in sent.lower() and 20 < len(sent) < 300:
                    method_sentences.append(sent.strip())
                    if len(method_sentences) >= 3:
                        break
        return '. '.join(method_sentences[:3]) + '.' if method_sentences else "See paper for methodology details."
    
    def _extract_results(self, text: str) -> str:
        result_sentences = []
        for kw in ["achieve", "result", "accuracy", "improve", "outperform"]:
            for sent in text.split('.'):
                if kw in sent.lower() and 20 < len(sent) < 300:
                    result_sentences.append(sent.strip())
                    if len(result_sentences) >= 2:
                        break
        return '. '.join(result_sentences[:2]) + '.' if result_sentences else "The approach shows strong experimental results."
    
    def _extract_limitations(self, text: str) -> str:
        lim_sentences = []
        for kw in ["limitation", "future work", "however", "challenge remain"]:
            for sent in text.split('.'):
                if kw in sent.lower() and 20 < len(sent) < 300:
                    lim_sentences.append(f"- {sent.strip()}")
        return '\n'.join(lim_sentences[:3]) if lim_sentences else "- See paper for detailed discussion of limitations"
    
    def process(self, paper: Paper, action: str = "eli5") -> AgentResponse:
        """Main processing method"""
        try:
            if action == "eli5":
                result = self.explain_eli5(paper)
                return AgentResponse(
                    content=result.what_it_does + "\n\n" + result.how_it_works,
                    metadata=result.to_dict(),
                    sources=[paper.title],
                    confidence=0.9
                )
            elif action == "scaffold":
                result = self.scaffold_explanation(paper)
                return AgentResponse(
                    content=result.basic,
                    metadata=result.to_dict(),
                    sources=[paper.title],
                    confidence=0.9
                )
            else:
                return AgentResponse(
                    content=f"Unknown action: {action}",
                    metadata={},
                    sources=[],
                    confidence=0.0
                )
        except Exception as e:
            logger.error(f"Teaching agent error: {e}")
            return AgentResponse(
                content=str(e),
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
