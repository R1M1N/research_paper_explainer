"""
Paper Reproduction Assistant Agent

Help researchers reproduce paper results by:
- Extracting code snippets and implementation details
- Identifying datasets used and where to find them
- Listing hyperparameters and training configurations
- Generating step-by-step reproduction checklists
"""

import logging
import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import ModelManager, TaskType

logger = logging.getLogger(__name__)


@dataclass
class CodeSnippet:
    """A code snippet from the paper"""
    code: str
    language: str
    context: str  # What this code does
    location: str  # Where in paper it was found
    is_pseudocode: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "language": self.language,
            "context": self.context,
            "location": self.location,
            "is_pseudocode": self.is_pseudocode
        }


@dataclass
class DatasetInfo:
    """Information about a dataset used in the paper"""
    name: str
    description: str
    url: str
    size: str
    license: str
    how_used: str  # How it's used in the paper
    preprocessing: str  # Any preprocessing mentioned
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "url": self.url,
            "size": self.size,
            "license": self.license,
            "how_used": self.how_used,
            "preprocessing": self.preprocessing
        }


@dataclass
class Hyperparameter:
    """A hyperparameter from the paper"""
    name: str
    value: str
    category: str  # "model", "training", "data", "optimization"
    is_default: bool
    notes: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "value": self.value,
            "category": self.category,
            "is_default": self.is_default,
            "notes": self.notes
        }


@dataclass
class TrainingConfig:
    """Training configuration from the paper"""
    hardware: str
    framework: str
    training_time: str
    batch_size: str
    optimizer: str
    learning_rate: str
    epochs: str
    other_details: Dict[str, str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "hardware": self.hardware,
            "framework": self.framework,
            "training_time": self.training_time,
            "batch_size": self.batch_size,
            "optimizer": self.optimizer,
            "learning_rate": self.learning_rate,
            "epochs": self.epochs,
            "other_details": self.other_details
        }


@dataclass
class ChecklistItem:
    """An item in the reproduction checklist"""
    step: int
    category: str  # "setup", "data", "model", "training", "evaluation"
    task: str
    details: str
    dependencies: List[int]  # Steps this depends on
    estimated_time: str
    completed: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "step": self.step,
            "category": self.category,
            "task": self.task,
            "details": self.details,
            "dependencies": self.dependencies,
            "estimated_time": self.estimated_time,
            "completed": self.completed
        }


@dataclass
class ReproductionGuide:
    """Complete reproduction guide for a paper"""
    paper_id: str
    paper_title: str
    code_snippets: List[CodeSnippet]
    datasets: List[DatasetInfo]
    hyperparameters: List[Hyperparameter]
    training_config: TrainingConfig
    checklist: List[ChecklistItem]
    official_code_url: str
    estimated_total_time: str
    difficulty_level: str  # "easy", "medium", "hard"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "code_snippets": [c.to_dict() for c in self.code_snippets],
            "datasets": [d.to_dict() for d in self.datasets],
            "hyperparameters": [h.to_dict() for h in self.hyperparameters],
            "training_config": self.training_config.to_dict(),
            "checklist": [c.to_dict() for c in self.checklist],
            "official_code_url": self.official_code_url,
            "estimated_total_time": self.estimated_total_time,
            "difficulty_level": self.difficulty_level
        }
    
    def to_markdown(self) -> str:
        """Generate markdown reproduction guide"""
        lines = [
            f"# Reproduction Guide: {self.paper_title}",
            "",
            f"**Difficulty:** {self.difficulty_level}",
            f"**Estimated Time:** {self.estimated_total_time}",
            f"**Official Code:** {self.official_code_url or 'Not available'}",
            "",
            "---",
            "",
            "## 1. Datasets",
            ""
        ]
        
        for ds in self.datasets:
            lines.append(f"### {ds.name}")
            lines.append(f"- **URL:** {ds.url}")
            lines.append(f"- **Size:** {ds.size}")
            lines.append(f"- **Usage:** {ds.how_used}")
            lines.append("")
        
        lines.extend([
            "## 2. Training Configuration",
            "",
            f"| Parameter | Value |",
            f"|-----------|-------|",
            f"| Hardware | {self.training_config.hardware} |",
            f"| Framework | {self.training_config.framework} |",
            f"| Batch Size | {self.training_config.batch_size} |",
            f"| Optimizer | {self.training_config.optimizer} |",
            f"| Learning Rate | {self.training_config.learning_rate} |",
            f"| Epochs | {self.training_config.epochs} |",
            f"| Training Time | {self.training_config.training_time} |",
            ""
        ])
        
        lines.extend([
            "## 3. Hyperparameters",
            "",
            "| Name | Value | Category |",
            "|------|-------|----------|"
        ])
        for hp in self.hyperparameters:
            lines.append(f"| {hp.name} | {hp.value} | {hp.category} |")
        
        lines.extend([
            "",
            "## 4. Reproduction Checklist",
            ""
        ])
        for item in self.checklist:
            checkbox = "[ ]" if not item.completed else "[x]"
            lines.append(f"{checkbox} **Step {item.step}** [{item.category}]: {item.task}")
            lines.append(f"   - {item.details}")
            lines.append(f"   - ⏱️ {item.estimated_time}")
            lines.append("")
        
        return "\n".join(lines)


class ReproductionAssistantAgent(BaseAgent):
    """
    Agent for helping reproduce paper results.
    
    Features:
    - Extract code snippets and pseudocode
    - Identify datasets with URLs
    - List hyperparameters and configs
    - Generate reproduction checklists
    """
    
    # Known dataset URLs
    DATASET_URLS = {
        "imagenet": "https://www.image-net.org/",
        "coco": "https://cocodataset.org/",
        "cifar-10": "https://www.cs.toronto.edu/~kriz/cifar.html",
        "cifar-100": "https://www.cs.toronto.edu/~kriz/cifar.html",
        "mnist": "http://yann.lecun.com/exdb/mnist/",
        "glue": "https://gluebenchmark.com/",
        "superglue": "https://super.gluebenchmark.com/",
        "squad": "https://rajpurkar.github.io/SQuAD-explorer/",
        "wikitext": "https://blog.salesforce.com/wiki/wikitext-long-term-dependency-language-modeling-dataset",
        "c4": "https://www.tensorflow.org/datasets/catalog/c4",
        "the pile": "https://pile.eleuther.ai/",
        "common crawl": "https://commoncrawl.org/",
        "mmlu": "https://github.com/hendrycks/test",
        "humaneval": "https://github.com/openai/human-eval",
        "gsm8k": "https://github.com/openai/grade-school-math"
    }
    
    def __init__(self):
        super().__init__(name="ReproductionAssistantAgent")
        self.model_manager = ModelManager()
    
    def generate_reproduction_guide(self, paper: Paper) -> ReproductionGuide:
        """
        Generate a complete reproduction guide for a paper.
        
        Args:
            paper: Paper to generate guide for
            
        Returns:
            ReproductionGuide with all extracted info
        """
        logger.info(f"Generating reproduction guide for: {paper.title}")
        
        text = self._get_paper_text(paper)
        
        # Extract all components
        code_snippets = self.extract_code_snippets(text)
        datasets = self.extract_datasets(text)
        hyperparameters = self.extract_hyperparameters(text)
        training_config = self.extract_training_config(text)
        official_url = self.find_official_code(text, paper)
        checklist = self.generate_checklist(paper, datasets, training_config)
        
        # Estimate difficulty
        difficulty = self._estimate_difficulty(
            len(code_snippets), len(datasets), training_config
        )
        
        # Estimate total time
        total_time = self._estimate_total_time(checklist)
        
        return ReproductionGuide(
            paper_id=paper.id,
            paper_title=paper.title,
            code_snippets=code_snippets,
            datasets=datasets,
            hyperparameters=hyperparameters,
            training_config=training_config,
            checklist=checklist,
            official_code_url=official_url,
            estimated_total_time=total_time,
            difficulty_level=difficulty
        )
    
    def _get_paper_text(self, paper: Paper) -> str:
        """Get paper text for analysis"""
        if hasattr(paper, 'text') and paper.text:
            return paper.text
        return paper.abstract or paper.title
    
    def extract_code_snippets(self, text: str) -> List[CodeSnippet]:
        """Extract code snippets and pseudocode from paper"""
        snippets = []
        
        # Look for algorithm blocks (Algorithm 1, etc.)
        algo_pattern = r'Algorithm\s*\d+[:\s]*([^}]+)'
        
        # Look for code-like patterns
        code_patterns = [
            (r'```(\w*)\n(.*?)```', False),  # Markdown code blocks
            (r'def\s+\w+\([^)]*\):\s*(?:\n\s+.+)+', False),  # Python functions
            (r'class\s+\w+[:\(].*?(?:\n\s+.+)+', False),  # Python classes
            (r'for\s+.+\s+in\s+.+:\s*(?:\n\s+.+)+', False),  # For loops
            (r'Algorithm\s*\d+.*?(?:end|return)', True),  # Pseudocode
        ]
        
        for pattern, is_pseudo in code_patterns:
            matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
            for match in matches[:3]:  # Limit to 3 per pattern
                code = match[1] if isinstance(match, tuple) and len(match) > 1 else match
                lang = match[0] if isinstance(match, tuple) and match[0] else "python"
                
                if len(code.strip()) > 20:
                    snippets.append(CodeSnippet(
                        code=code.strip()[:500],
                        language=lang if not is_pseudo else "pseudocode",
                        context="Extracted from paper",
                        location="Main text",
                        is_pseudocode=is_pseudo
                    ))
        
        # If no code found, look for implementation hints
        if not snippets:
            impl_pattern = r'(?:implementation|code|algorithm)[:\s]+([^.]+\.)'
            matches = re.findall(impl_pattern, text, re.IGNORECASE)
            for match in matches[:2]:
                snippets.append(CodeSnippet(
                    code=match.strip(),
                    language="text",
                    context="Implementation description",
                    location="Paper text",
                    is_pseudocode=True
                ))
        
        return snippets
    
    def extract_datasets(self, text: str) -> List[DatasetInfo]:
        """Extract dataset information from paper"""
        datasets = []
        text_lower = text.lower()
        
        # Check for known datasets
        for name, url in self.DATASET_URLS.items():
            if name.lower() in text_lower:
                # Look for usage context
                usage = self._find_dataset_usage(text, name)
                preprocessing = self._find_preprocessing(text, name)
                
                datasets.append(DatasetInfo(
                    name=name.upper() if len(name) < 6 else name.title(),
                    description=f"Standard {name} benchmark",
                    url=url,
                    size="See official website",
                    license="Varies",
                    how_used=usage,
                    preprocessing=preprocessing
                ))
        
        # Look for custom datasets
        dataset_pattern = r'dataset[s]?\s+(?:named?|called?)?\s*["\']?(\w+)["\']?'
        custom_matches = re.findall(dataset_pattern, text, re.IGNORECASE)
        
        for match in custom_matches[:3]:
            if match.lower() not in [d.name.lower() for d in datasets]:
                datasets.append(DatasetInfo(
                    name=match,
                    description="Custom dataset from paper",
                    url="See paper for details",
                    size="Unknown",
                    license="See paper",
                    how_used="Training/evaluation",
                    preprocessing="See paper for details"
                ))
        
        return datasets
    
    def _find_dataset_usage(self, text: str, dataset_name: str) -> str:
        """Find how a dataset is used"""
        patterns = [
            rf'{dataset_name}.*?(?:for|as)\s+(\w+ing)',
            rf'(?:train|eval|test).*?{dataset_name}',
            rf'{dataset_name}.*?(?:train|eval|test)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)[:100]
        
        return "Training and/or evaluation"
    
    def _find_preprocessing(self, text: str, dataset_name: str) -> str:
        """Find preprocessing steps for a dataset"""
        patterns = [
            rf'{dataset_name}.*?preprocess.*?([^.]+\.)',
            rf'preprocess.*?{dataset_name}.*?([^.]+\.)',
            rf'{dataset_name}.*?(?:tokeniz|normaliz|augment).*?([^.]+\.)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(0)[:150]
        
        return "Standard preprocessing"
    
    def extract_hyperparameters(self, text: str) -> List[Hyperparameter]:
        """Extract hyperparameters from paper"""
        hyperparams = []
        
        # Common hyperparameter patterns
        patterns = {
            "learning_rate": [
                r'learning\s*rate\s*(?:of|=|:)?\s*([0-9e.\-]+)',
                r'lr\s*(?:=|:)\s*([0-9e.\-]+)'
            ],
            "batch_size": [
                r'batch\s*size\s*(?:of|=|:)?\s*(\d+)',
                r'batches?\s+of\s+(\d+)'
            ],
            "hidden_size": [
                r'hidden\s*(?:size|dim)\s*(?:of|=|:)?\s*(\d+)',
                r'd_model\s*(?:=|:)\s*(\d+)'
            ],
            "num_layers": [
                r'(\d+)\s*(?:layer|block)s?',
                r'num_layers\s*(?:=|:)\s*(\d+)'
            ],
            "dropout": [
                r'dropout\s*(?:rate|probability)?\s*(?:of|=|:)?\s*([0-9.]+)'
            ],
            "weight_decay": [
                r'weight\s*decay\s*(?:of|=|:)?\s*([0-9e.\-]+)'
            ],
            "warmup_steps": [
                r'warmup\s*(?:steps?|iterations?)?\s*(?:of|=|:)?\s*(\d+)'
            ],
            "max_seq_length": [
                r'max(?:imum)?\s*(?:sequence\s*)?length\s*(?:of|=|:)?\s*(\d+)'
            ],
            "attention_heads": [
                r'(\d+)\s*(?:attention\s*)?heads?',
                r'num_heads\s*(?:=|:)\s*(\d+)'
            ]
        }
        
        for param_name, param_patterns in patterns.items():
            for pattern in param_patterns:
                match = re.search(pattern, text, re.IGNORECASE)
                if match:
                    value = match.group(1)
                    category = "model" if param_name in ["hidden_size", "num_layers", "attention_heads"] else "training"
                    
                    hyperparams.append(Hyperparameter(
                        name=param_name.replace("_", " ").title(),
                        value=value,
                        category=category,
                        is_default=False,
                        notes=f"Extracted from paper text"
                    ))
                    break
        
        return hyperparams
    
    def extract_training_config(self, text: str) -> TrainingConfig:
        """Extract training configuration from paper"""
        
        # Hardware detection
        hardware = "Unknown"
        hw_patterns = [
            r'(\d+)\s*(?:x\s*)?(?:A100|V100|A6000|RTX\s*\d+|GPU)',
            r'TPU[sv]?\d*',
            r'(\d+)\s*GPU',
        ]
        for pattern in hw_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                hardware = match.group(0)
                break
        
        # Framework detection
        framework = "Unknown"
        frameworks = ["PyTorch", "TensorFlow", "JAX", "Keras", "Hugging Face"]
        for fw in frameworks:
            if fw.lower() in text.lower():
                framework = fw
                break
        
        # Training time
        training_time = "Not specified"
        time_pattern = r'train(?:ed|ing)?\s*(?:for|in|over)?\s*(\d+\s*(?:hours?|days?|weeks?))'
        time_match = re.search(time_pattern, text, re.IGNORECASE)
        if time_match:
            training_time = time_match.group(1)
        
        # Extract other config
        batch_size = self._extract_value(text, r'batch\s*size\s*(?:of|=|:)?\s*(\d+)')
        optimizer = self._extract_value(text, r'(?:Adam|AdamW|SGD|RMSprop|Adagrad)')
        learning_rate = self._extract_value(text, r'learning\s*rate\s*(?:of|=|:)?\s*([0-9e.\-]+)')
        epochs = self._extract_value(text, r'(?:for|over)?\s*(\d+)\s*epoch')
        
        return TrainingConfig(
            hardware=hardware,
            framework=framework,
            training_time=training_time,
            batch_size=batch_size or "Not specified",
            optimizer=optimizer or "Adam (assumed)",
            learning_rate=learning_rate or "Not specified",
            epochs=epochs or "Not specified",
            other_details={}
        )
    
    def _extract_value(self, text: str, pattern: str) -> Optional[str]:
        """Extract a value using regex pattern"""
        match = re.search(pattern, text, re.IGNORECASE)
        return match.group(1 if match.lastindex else 0) if match else None
    
    def find_official_code(self, text: str, paper: Paper) -> str:
        """Find official code repository URL"""
        # GitHub/GitLab patterns
        url_pattern = r'(?:https?://)?(?:github|gitlab)\.com/[\w\-]+/[\w\-]+'
        
        matches = re.findall(url_pattern, text, re.IGNORECASE)
        if matches:
            url = matches[0]
            if not url.startswith('http'):
                url = 'https://' + url
            return url
        
        # Check for code availability statements
        code_patterns = [
            r'code\s+(?:is\s+)?available\s+at\s+(\S+)',
            r'implementation\s+at\s+(\S+)',
            r'github\.com/\S+'
        ]
        
        for pattern in code_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1) if match.lastindex else match.group(0)
        
        return ""
    
    def generate_checklist(
        self,
        paper: Paper,
        datasets: List[DatasetInfo],
        config: TrainingConfig
    ) -> List[ChecklistItem]:
        """Generate reproduction checklist"""
        checklist = []
        step = 1
        
        # Setup steps
        checklist.append(ChecklistItem(
            step=step,
            category="setup",
            task="Set up development environment",
            details=f"Install {config.framework}, CUDA, and dependencies",
            dependencies=[],
            estimated_time="30 minutes"
        ))
        step += 1
        
        checklist.append(ChecklistItem(
            step=step,
            category="setup",
            task="Clone official code repository",
            details="Download and set up the official implementation if available",
            dependencies=[1],
            estimated_time="15 minutes"
        ))
        step += 1
        
        # Data steps
        for ds in datasets[:3]:  # Limit to 3 datasets
            checklist.append(ChecklistItem(
                step=step,
                category="data",
                task=f"Download {ds.name} dataset",
                details=f"Get from: {ds.url}",
                dependencies=[1],
                estimated_time="1-4 hours"
            ))
            step += 1
        
        checklist.append(ChecklistItem(
            step=step,
            category="data",
            task="Preprocess datasets",
            details="Apply preprocessing steps as described in paper",
            dependencies=list(range(3, step)),
            estimated_time="1-2 hours"
        ))
        step += 1
        
        # Model steps
        checklist.append(ChecklistItem(
            step=step,
            category="model",
            task="Implement model architecture",
            details="Build the model following paper description",
            dependencies=[2],
            estimated_time="4-8 hours"
        ))
        step += 1
        
        checklist.append(ChecklistItem(
            step=step,
            category="model",
            task="Load pretrained weights (if applicable)",
            details="Download and load any pretrained components",
            dependencies=[step - 1],
            estimated_time="30 minutes"
        ))
        step += 1
        
        # Training steps
        checklist.append(ChecklistItem(
            step=step,
            category="training",
            task="Set up training loop",
            details=f"Configure optimizer ({config.optimizer}), lr={config.learning_rate}",
            dependencies=[step - 1, step - 3],
            estimated_time="2-4 hours"
        ))
        step += 1
        
        checklist.append(ChecklistItem(
            step=step,
            category="training",
            task="Run training",
            details=f"Train for {config.epochs} epochs. Hardware: {config.hardware}",
            dependencies=[step - 1],
            estimated_time=config.training_time if config.training_time != "Not specified" else "Several hours to days"
        ))
        step += 1
        
        # Evaluation steps
        checklist.append(ChecklistItem(
            step=step,
            category="evaluation",
            task="Run evaluation",
            details="Evaluate on test sets and compare with paper results",
            dependencies=[step - 1],
            estimated_time="1-2 hours"
        ))
        step += 1
        
        checklist.append(ChecklistItem(
            step=step,
            category="evaluation",
            task="Compare results with paper",
            details="Verify reproduction matches reported results (within margin)",
            dependencies=[step - 1],
            estimated_time="1 hour"
        ))
        
        return checklist
    
    def _estimate_difficulty(
        self,
        num_code_snippets: int,
        num_datasets: int,
        config: TrainingConfig
    ) -> str:
        """Estimate reproduction difficulty"""
        score = 0
        
        # More datasets = harder
        score += min(num_datasets, 3)
        
        # Less code = harder (less guidance)
        if num_code_snippets == 0:
            score += 2
        
        # Unknown framework = harder
        if config.framework == "Unknown":
            score += 1
        
        # Large hardware requirements = harder
        if "A100" in config.hardware or "TPU" in config.hardware:
            score += 2
        
        if score <= 2:
            return "easy"
        elif score <= 4:
            return "medium"
        else:
            return "hard"
    
    def _estimate_total_time(self, checklist: List[ChecklistItem]) -> str:
        """Estimate total reproduction time"""
        # This is approximate
        has_days = any("day" in item.estimated_time.lower() for item in checklist)
        has_hours = any("hour" in item.estimated_time.lower() for item in checklist)
        
        if has_days:
            return "Several days to a week"
        elif has_hours:
            return "1-2 days"
        else:
            return "A few hours"
    
    def process(self, paper: Paper) -> AgentResponse:
        """Process paper for reproduction guide"""
        logger.info(f"Generating reproduction guide for: {paper.title}")
        
        try:
            guide = self.generate_reproduction_guide(paper)
            
            return AgentResponse(
                content=guide.to_markdown(),
                metadata=guide.to_dict(),
                sources=[paper.title],
                confidence=0.75
            )
            
        except Exception as e:
            logger.error(f"Reproduction guide generation failed: {e}")
            return AgentResponse(
                content=f"Failed to generate guide: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )
