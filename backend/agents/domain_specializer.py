"""
Domain Specialization Agent - Fine-tuned Domain Models (Feature #10)

Provides domain-specific understanding for specialized fields:
- Machine Learning / Deep Learning
- Bioinformatics / Computational Biology
- Physics / Quantum Computing
- Chemistry / Materials Science
- Medicine / Clinical Research
- Economics / Finance

Features:
1. Domain-specific vocabulary and terminology
2. Specialized explanation prompts per field
3. Domain concept relationships
4. Field-specific notation handling
5. Training data generation for fine-tuning
"""

import logging
import re
import json
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set, Tuple
from datetime import datetime
from pathlib import Path
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import ModelManager, TaskType

logger = logging.getLogger(__name__)


class DomainType(Enum):
    """Supported research domains."""
    MACHINE_LEARNING = "machine_learning"
    DEEP_LEARNING = "deep_learning"
    NLP = "nlp"
    COMPUTER_VISION = "computer_vision"
    BIOINFORMATICS = "bioinformatics"
    PHYSICS = "physics"
    QUANTUM_COMPUTING = "quantum_computing"
    CHEMISTRY = "chemistry"
    MEDICINE = "medicine"
    ECONOMICS = "economics"
    GENERAL = "general"


@dataclass
class DomainTerm:
    """A domain-specific term with definition."""
    term: str
    definition: str
    domain: DomainType
    aliases: List[str] = field(default_factory=list)
    related_terms: List[str] = field(default_factory=list)
    notation: str = ""  # LaTeX or special notation
    difficulty: str = "intermediate"  # beginner, intermediate, advanced, expert
    
    def to_dict(self) -> Dict:
        return {
            "term": self.term,
            "definition": self.definition,
            "domain": self.domain.value,
            "aliases": self.aliases,
            "related_terms": self.related_terms,
            "notation": self.notation,
            "difficulty": self.difficulty
        }


@dataclass
class DomainVocabulary:
    """Complete vocabulary for a domain."""
    domain: DomainType
    terms: List[DomainTerm]
    acronyms: Dict[str, str]
    notation_guide: Dict[str, str]
    common_equations: List[Dict[str, str]]
    
    def to_dict(self) -> Dict:
        return {
            "domain": self.domain.value,
            "terms": [t.to_dict() for t in self.terms],
            "term_count": len(self.terms),
            "acronyms": self.acronyms,
            "notation_guide": self.notation_guide,
            "common_equations": self.common_equations
        }


@dataclass
class DomainExplanation:
    """Domain-specialized explanation."""
    original_text: str
    domain: DomainType
    simplified_text: str
    terms_explained: Dict[str, str]
    equations_explained: Dict[str, str]
    analogies: List[str]
    prerequisites: List[str]
    confidence: float
    
    def to_dict(self) -> Dict:
        return {
            "original_text": self.original_text[:200] + "..." if len(self.original_text) > 200 else self.original_text,
            "domain": self.domain.value,
            "simplified_text": self.simplified_text,
            "terms_explained": self.terms_explained,
            "equations_explained": self.equations_explained,
            "analogies": self.analogies,
            "prerequisites": self.prerequisites,
            "confidence": self.confidence
        }


@dataclass  
class TrainingExample:
    """Example for fine-tuning a domain-specific model."""
    domain: DomainType
    input_text: str
    target_output: str
    task_type: str  # explanation, qa, summary, terminology
    difficulty: str
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        return {
            "domain": self.domain.value,
            "input_text": self.input_text,
            "target_output": self.target_output,
            "task_type": self.task_type,
            "difficulty": self.difficulty,
            "created_at": self.created_at.isoformat()
        }
    
    def to_training_format(self) -> Dict:
        """Convert to format suitable for model fine-tuning."""
        return {
            "messages": [
                {"role": "system", "content": f"You are a {self.domain.value} expert explaining concepts."},
                {"role": "user", "content": self.input_text},
                {"role": "assistant", "content": self.target_output}
            ]
        }


# =============================================================================
# Domain-Specific Vocabularies
# =============================================================================

DOMAIN_VOCABULARIES = {
    DomainType.MACHINE_LEARNING: {
        "terms": [
            ("supervised learning", "Learning from labeled examples where input-output pairs are provided"),
            ("unsupervised learning", "Learning patterns from unlabeled data without explicit guidance"),
            ("reinforcement learning", "Learning by trial and error with rewards and penalties"),
            ("gradient descent", "Optimization algorithm that iteratively adjusts parameters to minimize loss"),
            ("loss function", "Measures how far model predictions are from actual values"),
            ("overfitting", "When a model memorizes training data but fails on new data"),
            ("regularization", "Techniques to prevent overfitting by constraining model complexity"),
            ("cross-validation", "Evaluating model by training on subsets and testing on holdout"),
            ("feature engineering", "Creating new input variables to improve model performance"),
            ("hyperparameter", "Settings configured before training, not learned from data"),
            ("epoch", "One complete pass through the entire training dataset"),
            ("batch size", "Number of samples processed before model update"),
            ("learning rate", "Step size for parameter updates during optimization"),
        ],
        "acronyms": {
            "ML": "Machine Learning",
            "SVM": "Support Vector Machine",
            "RF": "Random Forest",
            "XGBoost": "Extreme Gradient Boosting",
            "KNN": "K-Nearest Neighbors",
            "PCA": "Principal Component Analysis",
            "ROC": "Receiver Operating Characteristic",
            "AUC": "Area Under Curve",
            "MAE": "Mean Absolute Error",
            "MSE": "Mean Squared Error",
            "RMSE": "Root Mean Squared Error",
        },
        "equations": [
            {"name": "Cross-Entropy Loss", "latex": r"L = -\sum_{i} y_i \log(\hat{y}_i)", "meaning": "Measures difference between predicted and actual probability distributions"},
            {"name": "Gradient Update", "latex": r"\theta_{t+1} = \theta_t - \eta \nabla L(\theta)", "meaning": "Update parameters by subtracting scaled gradient"},
            {"name": "L2 Regularization", "latex": r"L_{reg} = L + \lambda \sum \theta^2", "meaning": "Add penalty for large parameter values"},
        ]
    },
    
    DomainType.DEEP_LEARNING: {
        "terms": [
            ("neural network", "Computational model inspired by biological neurons connected in layers"),
            ("backpropagation", "Algorithm to calculate gradients by propagating errors backward"),
            ("activation function", "Non-linear transformation applied to neuron outputs"),
            ("ReLU", "Rectified Linear Unit - outputs max(0, x), most common activation"),
            ("dropout", "Randomly disabling neurons during training to prevent overfitting"),
            ("batch normalization", "Normalizing layer inputs to stabilize and accelerate training"),
            ("convolution", "Sliding filter operation to extract local features from input"),
            ("pooling", "Downsampling operation to reduce spatial dimensions"),
            ("attention mechanism", "Allows model to focus on relevant parts of input"),
            ("transformer", "Architecture using self-attention instead of recurrence"),
            ("embedding", "Dense vector representation of discrete inputs like words"),
            ("fine-tuning", "Adapting a pre-trained model to a specific task"),
            ("transfer learning", "Using knowledge from one task to help with another"),
        ],
        "acronyms": {
            "DL": "Deep Learning",
            "CNN": "Convolutional Neural Network",
            "RNN": "Recurrent Neural Network",
            "LSTM": "Long Short-Term Memory",
            "GRU": "Gated Recurrent Unit",
            "GAN": "Generative Adversarial Network",
            "VAE": "Variational Autoencoder",
            "MLP": "Multi-Layer Perceptron",
            "GPU": "Graphics Processing Unit",
            "TPU": "Tensor Processing Unit",
            "FLOPS": "Floating Point Operations Per Second",
        },
        "equations": [
            {"name": "Softmax", "latex": r"\sigma(z_i) = \frac{e^{z_i}}{\sum_j e^{z_j}}", "meaning": "Converts logits to probability distribution"},
            {"name": "Attention", "latex": r"\text{Attention}(Q,K,V) = \text{softmax}\left(\frac{QK^T}{\sqrt{d_k}}\right)V", "meaning": "Compute weighted sum of values based on query-key similarity"},
            {"name": "LSTM Gates", "latex": r"f_t = \sigma(W_f \cdot [h_{t-1}, x_t] + b_f)", "meaning": "Forget gate deciding what information to discard"},
        ]
    },
    
    DomainType.NLP: {
        "terms": [
            ("tokenization", "Breaking text into smaller units like words or subwords"),
            ("word embedding", "Dense vector representation capturing word semantics"),
            ("language model", "Model that predicts probability of word sequences"),
            ("BERT", "Bidirectional Encoder for understanding context from both sides"),
            ("GPT", "Generative Pre-trained Transformer for text generation"),
            ("sequence-to-sequence", "Model mapping input sequence to output sequence"),
            ("named entity recognition", "Identifying and classifying named entities in text"),
            ("sentiment analysis", "Determining emotional tone of text"),
            ("machine translation", "Automatically translating between languages"),
            ("question answering", "Extracting answers from context given questions"),
            ("text summarization", "Condensing long text while preserving key information"),
            ("perplexity", "Measure of how well a model predicts text, lower is better"),
        ],
        "acronyms": {
            "NLP": "Natural Language Processing",
            "NLU": "Natural Language Understanding",
            "NLG": "Natural Language Generation",
            "POS": "Part-of-Speech",
            "NER": "Named Entity Recognition",
            "QA": "Question Answering",
            "MT": "Machine Translation",
            "LLM": "Large Language Model",
            "BLEU": "Bilingual Evaluation Understudy",
            "ROUGE": "Recall-Oriented Understudy for Gisting Evaluation",
            "BPE": "Byte Pair Encoding",
        },
        "equations": [
            {"name": "Perplexity", "latex": r"PP(W) = 2^{H(W)} = 2^{-\frac{1}{N}\sum \log_2 P(w_i)}", "meaning": "Exponentiated cross-entropy, measures language model quality"},
            {"name": "BLEU Score", "latex": r"\text{BLEU} = \text{BP} \cdot \exp\left(\sum_{n=1}^{N} w_n \log p_n\right)", "meaning": "Measures translation quality by comparing n-grams"},
        ]
    },
    
    DomainType.COMPUTER_VISION: {
        "terms": [
            ("image classification", "Assigning a single label to an entire image"),
            ("object detection", "Locating and classifying multiple objects in an image"),
            ("semantic segmentation", "Classifying every pixel in an image"),
            ("instance segmentation", "Distinguishing individual object instances"),
            ("feature map", "Intermediate representation capturing learned patterns"),
            ("receptive field", "Region of input that affects a particular feature"),
            ("anchor box", "Predefined bounding boxes of various sizes for detection"),
            ("non-max suppression", "Removing redundant overlapping detections"),
            ("data augmentation", "Creating variations of training images for robustness"),
            ("ResNet", "Residual Network using skip connections for very deep networks"),
            ("YOLO", "You Only Look Once - real-time object detection"),
        ],
        "acronyms": {
            "CV": "Computer Vision",
            "IoU": "Intersection over Union",
            "mAP": "Mean Average Precision",
            "FPN": "Feature Pyramid Network",
            "RoI": "Region of Interest",
            "NMS": "Non-Maximum Suppression",
            "FCN": "Fully Convolutional Network",
            "ViT": "Vision Transformer",
        },
        "equations": [
            {"name": "IoU", "latex": r"\text{IoU} = \frac{|A \cap B|}{|A \cup B|}", "meaning": "Overlap ratio between predicted and ground truth boxes"},
            {"name": "Focal Loss", "latex": r"FL(p_t) = -\alpha_t (1-p_t)^\gamma \log(p_t)", "meaning": "Down-weights easy examples to focus on hard ones"},
        ]
    },
    
    DomainType.BIOINFORMATICS: {
        "terms": [
            ("gene expression", "Process by which genetic information becomes functional products"),
            ("RNA sequencing", "Technique to analyze transcriptome using next-gen sequencing"),
            ("protein folding", "Process by which a protein assumes its 3D structure"),
            ("AlphaFold", "Deep learning system for predicting protein structure"),
            ("sequence alignment", "Arranging sequences to identify similar regions"),
            ("BLAST", "Basic Local Alignment Search Tool for sequence similarity"),
            ("phylogenetic tree", "Diagram showing evolutionary relationships"),
            ("gene ontology", "Standardized vocabulary describing gene functions"),
            ("CRISPR", "Clustered Regularly Interspaced Short Palindromic Repeats"),
            ("single-cell analysis", "Analyzing individual cells rather than bulk tissue"),
        ],
        "acronyms": {
            "DNA": "Deoxyribonucleic Acid",
            "RNA": "Ribonucleic Acid",
            "mRNA": "Messenger RNA",
            "scRNA-seq": "Single-cell RNA sequencing",
            "GWAS": "Genome-Wide Association Study",
            "SNP": "Single Nucleotide Polymorphism",
            "PDB": "Protein Data Bank",
            "MSA": "Multiple Sequence Alignment",
            "GO": "Gene Ontology",
        },
        "equations": [
            {"name": "BLAST E-value", "latex": r"E = Kmn \cdot e^{-\lambda S}", "meaning": "Expected number of alignments by chance with score ≥ S"},
        ]
    },
    
    DomainType.PHYSICS: {
        "terms": [
            ("quantum state", "Mathematical description of a quantum system"),
            ("superposition", "Quantum system existing in multiple states simultaneously"),
            ("entanglement", "Correlation between particles stronger than classical"),
            ("wave function", "Mathematical function describing quantum state probabilities"),
            ("Hamiltonian", "Operator representing total energy of a system"),
            ("Schrödinger equation", "Fundamental equation governing quantum evolution"),
            ("spin", "Intrinsic angular momentum of particles"),
            ("photon", "Quantum of electromagnetic radiation"),
        ],
        "acronyms": {
            "QM": "Quantum Mechanics",
            "QFT": "Quantum Field Theory",
            "QED": "Quantum Electrodynamics",
            "GR": "General Relativity",
            "SR": "Special Relativity",
        },
        "equations": [
            {"name": "Schrödinger Equation", "latex": r"i\hbar\frac{\partial}{\partial t}|\Psi\rangle = \hat{H}|\Psi\rangle", "meaning": "Describes time evolution of quantum state"},
            {"name": "E=mc²", "latex": r"E = mc^2", "meaning": "Mass-energy equivalence"},
        ]
    },
    
    DomainType.QUANTUM_COMPUTING: {
        "terms": [
            ("qubit", "Quantum bit, can be 0, 1, or superposition of both"),
            ("quantum gate", "Basic operation on qubits, analogous to logic gates"),
            ("quantum circuit", "Sequence of quantum gates forming an algorithm"),
            ("quantum supremacy", "Quantum computer solving problem intractable classically"),
            ("decoherence", "Loss of quantum coherence due to environment interaction"),
            ("error correction", "Techniques to protect quantum information from errors"),
        ],
        "acronyms": {
            "QC": "Quantum Computing",
            "NISQ": "Noisy Intermediate-Scale Quantum",
            "VQE": "Variational Quantum Eigensolver",
            "QAOA": "Quantum Approximate Optimization Algorithm",
        },
        "equations": [
            {"name": "Qubit State", "latex": r"|\psi\rangle = \alpha|0\rangle + \beta|1\rangle", "meaning": "Superposition of basis states with complex amplitudes"},
            {"name": "Hadamard Gate", "latex": r"H = \frac{1}{\sqrt{2}}\begin{pmatrix} 1 & 1 \\ 1 & -1 \end{pmatrix}", "meaning": "Creates superposition from basis state"},
        ]
    },
    
    DomainType.MEDICINE: {
        "terms": [
            ("clinical trial", "Research study testing new treatments in humans"),
            ("randomized controlled trial", "Gold standard study with random treatment assignment"),
            ("placebo", "Inactive treatment used as control"),
            ("biomarker", "Measurable indicator of biological state or condition"),
            ("sensitivity", "True positive rate, ability to identify positive cases"),
            ("specificity", "True negative rate, ability to identify negative cases"),
            ("p-value", "Probability of results if null hypothesis is true"),
            ("confidence interval", "Range likely to contain true population value"),
        ],
        "acronyms": {
            "RCT": "Randomized Controlled Trial",
            "FDA": "Food and Drug Administration",
            "EHR": "Electronic Health Record",
            "AI/ML": "Artificial Intelligence/Machine Learning",
            "PPV": "Positive Predictive Value",
            "NPV": "Negative Predictive Value",
            "AUC-ROC": "Area Under ROC Curve",
        },
        "equations": [
            {"name": "Sensitivity", "latex": r"\text{Sensitivity} = \frac{TP}{TP + FN}", "meaning": "Proportion of actual positives correctly identified"},
            {"name": "Specificity", "latex": r"\text{Specificity} = \frac{TN}{TN + FP}", "meaning": "Proportion of actual negatives correctly identified"},
        ]
    },
}


class DomainSpecializerAgent(BaseAgent):
    """
    Agent for domain-specific understanding and explanation.
    
    Features:
    1. Detect paper domain automatically
    2. Provide domain-specific terminology explanations
    3. Generate field-appropriate analogies
    4. Handle domain notation and equations
    5. Generate training data for fine-tuning
    """
    
    def __init__(self, vocab_dir: str = "data/domain_vocab"):
        super().__init__()
        self.vocab_dir = Path(vocab_dir)
        self.vocab_dir.mkdir(parents=True, exist_ok=True)
        self.vocabularies: Dict[DomainType, DomainVocabulary] = {}
        self._load_vocabularies()
    
    def _load_vocabularies(self):
        """Load domain vocabularies from predefined data."""
        for domain, data in DOMAIN_VOCABULARIES.items():
            terms = [
                DomainTerm(
                    term=t[0],
                    definition=t[1],
                    domain=domain
                )
                for t in data.get("terms", [])
            ]
            
            self.vocabularies[domain] = DomainVocabulary(
                domain=domain,
                terms=terms,
                acronyms=data.get("acronyms", {}),
                notation_guide={},
                common_equations=data.get("equations", [])
            )
    
    def detect_domain(self, paper: Paper) -> Tuple[DomainType, float]:
        """
        Detect the primary domain of a paper.
        
        Args:
            paper: Paper to analyze
            
        Returns:
            (domain, confidence) tuple
        """
        text = self._get_paper_text(paper).lower()
        
        # Domain indicators (keywords with weights)
        domain_indicators = {
            DomainType.DEEP_LEARNING: [
                ("transformer", 3), ("attention", 2), ("neural network", 2),
                ("deep learning", 3), ("cnn", 2), ("rnn", 2), ("lstm", 2),
                ("backpropagation", 2), ("gradient", 1), ("epoch", 1)
            ],
            DomainType.NLP: [
                ("language model", 3), ("nlp", 3), ("bert", 3), ("gpt", 3),
                ("tokenization", 2), ("text", 1), ("translation", 2),
                ("sentiment", 2), ("named entity", 2)
            ],
            DomainType.COMPUTER_VISION: [
                ("image", 2), ("object detection", 3), ("segmentation", 3),
                ("visual", 2), ("pixel", 2), ("resnet", 3), ("yolo", 3),
                ("vit", 3), ("convolution", 2)
            ],
            DomainType.BIOINFORMATICS: [
                ("gene", 3), ("protein", 3), ("dna", 3), ("rna", 3),
                ("sequencing", 3), ("alphafold", 3), ("crispr", 3),
                ("phylogenetic", 3), ("bioinformatics", 3)
            ],
            DomainType.PHYSICS: [
                ("quantum", 2), ("wave function", 3), ("hamiltonian", 3),
                ("schrödinger", 3), ("photon", 2), ("relativity", 3),
                ("entanglement", 3)
            ],
            DomainType.QUANTUM_COMPUTING: [
                ("qubit", 3), ("quantum circuit", 3), ("quantum gate", 3),
                ("quantum computer", 3), ("decoherence", 3), ("nisq", 3)
            ],
            DomainType.MEDICINE: [
                ("clinical trial", 3), ("patient", 2), ("treatment", 2),
                ("diagnosis", 2), ("disease", 2), ("placebo", 3),
                ("randomized", 2), ("biomarker", 3)
            ],
            DomainType.MACHINE_LEARNING: [
                ("machine learning", 3), ("classifier", 2), ("regression", 2),
                ("feature", 1), ("model", 1), ("training", 1), ("prediction", 1)
            ],
        }
        
        scores = {}
        for domain, indicators in domain_indicators.items():
            score = 0
            for keyword, weight in indicators:
                count = text.count(keyword)
                score += count * weight
            scores[domain] = score
        
        # Find best domain
        best_domain = max(scores, key=scores.get)
        total_score = sum(scores.values())
        confidence = scores[best_domain] / max(total_score, 1)
        
        # Default to general if no clear domain
        if scores[best_domain] < 5:
            return DomainType.GENERAL, 0.3
        
        return best_domain, min(confidence * 2, 0.95)
    
    def _get_paper_text(self, paper: Paper) -> str:
        """Get paper text for analysis."""
        parts = []
        if hasattr(paper, 'title') and paper.title:
            parts.append(paper.title)
        if hasattr(paper, 'abstract') and paper.abstract:
            parts.append(paper.abstract)
        if hasattr(paper, 'full_text') and paper.full_text:
            parts.append(paper.full_text[:10000])
        return " ".join(parts)
    
    def get_vocabulary(self, domain: DomainType) -> DomainVocabulary:
        """Get vocabulary for a domain."""
        return self.vocabularies.get(domain, self.vocabularies.get(DomainType.MACHINE_LEARNING))
    
    def explain_with_domain_context(
        self,
        paper: Paper,
        target_audience: str = "student"
    ) -> DomainExplanation:
        """
        Explain paper concepts using domain-specific knowledge.
        
        Args:
            paper: Paper to explain
            target_audience: beginner, student, researcher, expert
            
        Returns:
            DomainExplanation with specialized explanations
        """
        # Detect domain
        domain, confidence = self.detect_domain(paper)
        vocab = self.get_vocabulary(domain)
        
        text = self._get_paper_text(paper)
        
        # Find terms to explain
        terms_found = {}
        for term in vocab.terms:
            if term.term.lower() in text.lower():
                terms_found[term.term] = term.definition
        
        # Find acronyms to expand
        for acronym, expansion in vocab.acronyms.items():
            if acronym in text:
                terms_found[acronym] = expansion
        
        # Find equations to explain
        equations_explained = {}
        for eq in vocab.common_equations:
            if any(keyword in text.lower() for keyword in eq["name"].lower().split()):
                equations_explained[eq["latex"]] = eq["meaning"]
        
        # Generate analogies based on domain
        analogies = self._generate_domain_analogies(domain, text, target_audience)
        
        # Identify prerequisites
        prerequisites = self._identify_prerequisites(domain, terms_found.keys())
        
        # Generate simplified explanation
        simplified = self._simplify_for_audience(text[:2000], terms_found, target_audience)
        
        return DomainExplanation(
            original_text=text[:1000],
            domain=domain,
            simplified_text=simplified,
            terms_explained=terms_found,
            equations_explained=equations_explained,
            analogies=analogies,
            prerequisites=prerequisites,
            confidence=confidence
        )
    
    def _generate_domain_analogies(
        self,
        domain: DomainType,
        text: str,
        audience: str
    ) -> List[str]:
        """Generate domain-appropriate analogies."""
        analogies = []
        
        # Domain-specific analogy templates
        analogy_templates = {
            DomainType.DEEP_LEARNING: [
                "Think of a neural network like a factory assembly line - each layer processes and refines the input.",
                "Backpropagation is like getting feedback and adjusting your work backward from the final result.",
                "Dropout is like training with random team members missing - makes everyone more versatile.",
            ],
            DomainType.NLP: [
                "Word embeddings are like coordinates plotting words in meaning-space - similar words are neighbors.",
                "Attention mechanism is like a spotlight that highlights the most relevant parts of text.",
                "A language model is like autocomplete but much smarter - predicting entire paragraphs.",
            ],
            DomainType.COMPUTER_VISION: [
                "Convolution filters are like different camera lenses each detecting specific patterns.",
                "Pooling is like stepping back from a painting to see the big picture instead of pixels.",
                "Object detection boxes are like drawing rectangles around objects in a 'Where's Waldo' book.",
            ],
            DomainType.BIOINFORMATICS: [
                "DNA sequencing is like reading a very long book made of only 4 letters: A, T, G, C.",
                "Protein folding is like origami - the sequence of folds determines the final shape.",
                "Gene expression is like following a recipe - the gene is the recipe, the protein is the dish.",
            ],
            DomainType.QUANTUM_COMPUTING: [
                "A qubit is like a coin spinning in the air - it's both heads and tails until you catch it.",
                "Quantum entanglement is like magic dice that always match, no matter how far apart.",
                "Quantum gates are like logic gates but they can operate on multiple states at once.",
            ],
        }
        
        if domain in analogy_templates:
            analogies = analogy_templates[domain][:2]
        
        return analogies
    
    def _identify_prerequisites(
        self,
        domain: DomainType,
        found_terms: set
    ) -> List[str]:
        """Identify prerequisite knowledge."""
        prerequisites = {
            DomainType.DEEP_LEARNING: [
                "Linear algebra (matrices, vectors)",
                "Basic calculus (derivatives, chain rule)",
                "Probability and statistics",
                "Machine learning fundamentals"
            ],
            DomainType.NLP: [
                "Deep learning basics",
                "Text processing fundamentals",
                "Basic linguistics concepts"
            ],
            DomainType.COMPUTER_VISION: [
                "Deep learning basics",
                "Image processing fundamentals",
                "Linear algebra"
            ],
            DomainType.BIOINFORMATICS: [
                "Basic molecular biology",
                "Statistics",
                "Programming fundamentals"
            ],
            DomainType.QUANTUM_COMPUTING: [
                "Linear algebra",
                "Quantum mechanics basics",
                "Complex numbers"
            ],
        }
        
        return prerequisites.get(domain, ["General research methodology"])
    
    def _simplify_for_audience(
        self,
        text: str,
        terms: Dict[str, str],
        audience: str
    ) -> str:
        """Create audience-appropriate simplified version."""
        # For now, return a structured summary
        summary = f"**Simplified for {audience}**\n\n"
        
        if terms:
            summary += "**Key concepts used:**\n"
            for term, definition in list(terms.items())[:5]:
                summary += f"- **{term}**: {definition}\n"
        
        # Add first paragraph as context
        first_para = text.split('\n')[0][:300]
        summary += f"\n**Overview:** {first_para}..."
        
        return summary
    
    def generate_training_examples(
        self,
        paper: Paper,
        num_examples: int = 5
    ) -> List[TrainingExample]:
        """
        Generate training examples from a paper for fine-tuning.
        
        Args:
            paper: Paper to generate examples from
            num_examples: Number of examples to generate
            
        Returns:
            List of TrainingExample objects
        """
        domain, _ = self.detect_domain(paper)
        text = self._get_paper_text(paper)
        vocab = self.get_vocabulary(domain)
        
        examples = []
        
        # 1. Term explanation examples
        for term in vocab.terms[:2]:
            if term.term.lower() in text.lower():
                examples.append(TrainingExample(
                    domain=domain,
                    input_text=f"Explain the term '{term.term}' in the context of this paper.",
                    target_output=term.definition,
                    task_type="terminology",
                    difficulty="intermediate"
                ))
        
        # 2. Abstract simplification
        if hasattr(paper, 'abstract') and paper.abstract:
            examples.append(TrainingExample(
                domain=domain,
                input_text=f"Simplify this abstract for a general audience: {paper.abstract[:500]}",
                target_output=f"This paper explores {paper.abstract[:200]}... in simpler terms.",
                task_type="summary",
                difficulty="intermediate"
            ))
        
        # 3. QA examples (mock)
        examples.append(TrainingExample(
            domain=domain,
            input_text=f"What is the main contribution of this paper?",
            target_output="The main contribution is the novel approach described in the methodology section.",
            task_type="qa",
            difficulty="intermediate"
        ))
        
        return examples[:num_examples]
    
    def export_training_data(
        self,
        examples: List[TrainingExample],
        output_path: str
    ) -> str:
        """
        Export training examples in fine-tuning format.
        
        Args:
            examples: List of training examples
            output_path: Path to save JSONL file
            
        Returns:
            Path to saved file
        """
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w') as f:
            for example in examples:
                f.write(json.dumps(example.to_training_format()) + '\n')
        
        logger.info(f"Exported {len(examples)} training examples to {output_file}")
        return str(output_file)
    
    def get_domain_prompt(self, domain: DomainType, task: str = "explain") -> str:
        """
        Get specialized system prompt for a domain.
        
        Args:
            domain: Target domain
            task: explain, summarize, qa, compare
            
        Returns:
            System prompt string
        """
        base_prompts = {
            "explain": f"You are an expert in {domain.value.replace('_', ' ')}. Explain concepts clearly using domain-appropriate terminology. When encountering technical terms, provide brief definitions. Use analogies to make complex ideas accessible.",
            "summarize": f"You are an expert in {domain.value.replace('_', ' ')}. Summarize research papers concisely, highlighting key contributions, methodology, and results. Use standard terminology for the field.",
            "qa": f"You are an expert in {domain.value.replace('_', ' ')}. Answer questions about research papers accurately. Cite specific sections when relevant. If uncertain, acknowledge limitations.",
            "compare": f"You are an expert in {domain.value.replace('_', ' ')}. Compare multiple papers objectively, focusing on methodology differences, performance comparisons, and complementary contributions.",
        }
        
        prompt = base_prompts.get(task, base_prompts["explain"])
        
        # Add domain-specific context
        vocab = self.get_vocabulary(domain)
        if vocab.acronyms:
            acronym_list = ", ".join([f"{k}={v}" for k, v in list(vocab.acronyms.items())[:5]])
            prompt += f"\n\nCommon acronyms in this field: {acronym_list}"
        
        return prompt
    
    def process(
        self,
        paper: Paper,
        action: str = "explain"
    ) -> AgentResponse:
        """
        Process domain specialization request.
        
        Args:
            paper: Paper to process
            action: explain, detect, vocabulary, training_data
            
        Returns:
            AgentResponse with domain-specific data
        """
        try:
            if action == "detect":
                domain, confidence = self.detect_domain(paper)
                return AgentResponse(
                    success=True,
                    result={
                        "domain": domain.value,
                        "confidence": confidence,
                        "vocabulary_available": domain in self.vocabularies
                    }
                )
            
            elif action == "vocabulary":
                domain, _ = self.detect_domain(paper)
                vocab = self.get_vocabulary(domain)
                return AgentResponse(
                    success=True,
                    result=vocab.to_dict()
                )
            
            elif action == "explain":
                explanation = self.explain_with_domain_context(paper)
                return AgentResponse(
                    success=True,
                    result=explanation.to_dict()
                )
            
            elif action == "training_data":
                examples = self.generate_training_examples(paper)
                return AgentResponse(
                    success=True,
                    result={
                        "examples": [e.to_dict() for e in examples],
                        "count": len(examples)
                    }
                )
            
            else:
                return AgentResponse(
                    success=False,
                    error=f"Unknown action: {action}"
                )
                
        except Exception as e:
            logger.error(f"Domain specialization error: {e}")
            return AgentResponse(
                success=False,
                error=str(e)
            )
