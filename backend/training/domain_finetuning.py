"""
Domain Fine-Tuning Infrastructure

Provides:
1. Training data collection and management
2. Data format conversion for various fine-tuning frameworks
3. Model configuration templates
4. Evaluation utilities
"""

import json
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from enum import Enum

logger = logging.getLogger(__name__)


class FineTuningFramework(Enum):
    """Supported fine-tuning frameworks."""
    UNSLOTH = "unsloth"
    HUGGINGFACE = "huggingface"
    LLAMA_FACTORY = "llama_factory"
    AXOLOTL = "axolotl"
    OPENAI = "openai"


@dataclass
class TrainingConfig:
    """Configuration for fine-tuning."""
    base_model: str = "unsloth/Qwen3-4B"
    max_seq_length: int = 4096
    lora_r: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    batch_size: int = 4
    gradient_accumulation: int = 4
    learning_rate: float = 2e-4
    num_epochs: int = 3
    warmup_ratio: float = 0.05
    weight_decay: float = 0.01
    output_dir: str = "models/domain_finetuned"
    
    def to_dict(self) -> Dict:
        return {
            "base_model": self.base_model,
            "max_seq_length": self.max_seq_length,
            "lora_r": self.lora_r,
            "lora_alpha": self.lora_alpha,
            "lora_dropout": self.lora_dropout,
            "batch_size": self.batch_size,
            "gradient_accumulation": self.gradient_accumulation,
            "learning_rate": self.learning_rate,
            "num_epochs": self.num_epochs,
            "warmup_ratio": self.warmup_ratio,
            "weight_decay": self.weight_decay,
            "output_dir": self.output_dir
        }


class DomainTrainingManager:
    """
    Manages training data collection and fine-tuning preparation.
    
    Features:
    - Collect and store training examples
    - Convert to various fine-tuning formats
    - Generate training configurations
    - Track dataset statistics
    """
    
    def __init__(self, data_dir: str = "data/finetuning"):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (self.data_dir / "raw").mkdir(exist_ok=True)
        (self.data_dir / "processed").mkdir(exist_ok=True)
        (self.data_dir / "configs").mkdir(exist_ok=True)
    
    def add_example(
        self,
        domain: str,
        input_text: str,
        output_text: str,
        task_type: str = "explanation",
        metadata: Dict = None
    ) -> str:
        """
        Add a training example to the dataset.
        
        Args:
            domain: Domain category
            input_text: User input/question
            output_text: Expected model output
            task_type: Type of task (explanation, qa, summary, etc.)
            metadata: Additional metadata
            
        Returns:
            Example ID
        """
        example_id = f"{domain}_{task_type}_{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
        
        example = {
            "id": example_id,
            "domain": domain,
            "task_type": task_type,
            "input": input_text,
            "output": output_text,
            "metadata": metadata or {},
            "created_at": datetime.now().isoformat()
        }
        
        # Append to domain-specific file
        domain_file = self.data_dir / "raw" / f"{domain}_examples.jsonl"
        with open(domain_file, 'a') as f:
            f.write(json.dumps(example) + '\n')
        
        logger.info(f"Added example {example_id}")
        return example_id
    
    def get_dataset_stats(self) -> Dict:
        """Get statistics about collected training data."""
        stats = {
            "total_examples": 0,
            "by_domain": {},
            "by_task_type": {},
            "files": []
        }
        
        raw_dir = self.data_dir / "raw"
        for file_path in raw_dir.glob("*.jsonl"):
            count = 0
            domain = file_path.stem.replace("_examples", "")
            
            with open(file_path) as f:
                for line in f:
                    count += 1
                    try:
                        example = json.loads(line)
                        task_type = example.get("task_type", "unknown")
                        stats["by_task_type"][task_type] = stats["by_task_type"].get(task_type, 0) + 1
                    except json.JSONDecodeError:
                        pass
            
            stats["by_domain"][domain] = count
            stats["total_examples"] += count
            stats["files"].append(str(file_path))
        
        return stats
    
    def export_for_framework(
        self,
        framework: FineTuningFramework,
        output_path: str = None,
        domains: List[str] = None
    ) -> str:
        """
        Export training data in format for specific framework.
        
        Args:
            framework: Target framework
            output_path: Output file path
            domains: Filter by domains (None = all)
            
        Returns:
            Path to exported file
        """
        if output_path is None:
            output_path = self.data_dir / "processed" / f"train_{framework.value}.jsonl"
        else:
            output_path = Path(output_path)
        
        examples = []
        
        # Load all examples
        raw_dir = self.data_dir / "raw"
        for file_path in raw_dir.glob("*.jsonl"):
            domain = file_path.stem.replace("_examples", "")
            
            if domains and domain not in domains:
                continue
            
            with open(file_path) as f:
                for line in f:
                    try:
                        examples.append(json.loads(line))
                    except json.JSONDecodeError:
                        pass
        
        # Convert to framework format
        converted = []
        for ex in examples:
            formatted = self._format_for_framework(ex, framework)
            if formatted:
                converted.append(formatted)
        
        # Write output
        with open(output_path, 'w') as f:
            for item in converted:
                f.write(json.dumps(item) + '\n')
        
        logger.info(f"Exported {len(converted)} examples to {output_path}")
        return str(output_path)
    
    def _format_for_framework(
        self,
        example: Dict,
        framework: FineTuningFramework
    ) -> Optional[Dict]:
        """Convert example to framework-specific format."""
        domain = example.get("domain", "general")
        input_text = example.get("input", "")
        output_text = example.get("output", "")
        
        if not input_text or not output_text:
            return None
        
        system_prompt = f"You are an expert in {domain.replace('_', ' ')}. Provide accurate, helpful explanations."
        
        if framework == FineTuningFramework.UNSLOTH:
            # Unsloth/SFTTrainer format
            return {
                "conversations": [
                    {"from": "system", "value": system_prompt},
                    {"from": "human", "value": input_text},
                    {"from": "gpt", "value": output_text}
                ]
            }
        
        elif framework == FineTuningFramework.HUGGINGFACE:
            # HuggingFace messages format
            return {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": input_text},
                    {"role": "assistant", "content": output_text}
                ]
            }
        
        elif framework == FineTuningFramework.OPENAI:
            # OpenAI fine-tuning format
            return {
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": input_text},
                    {"role": "assistant", "content": output_text}
                ]
            }
        
        elif framework == FineTuningFramework.AXOLOTL:
            # Axolotl ShareGPT format
            return {
                "conversations": [
                    {"from": "system", "value": system_prompt},
                    {"from": "human", "value": input_text},
                    {"from": "gpt", "value": output_text}
                ]
            }
        
        elif framework == FineTuningFramework.LLAMA_FACTORY:
            # LLaMA Factory format
            return {
                "instruction": input_text,
                "input": "",
                "output": output_text,
                "system": system_prompt
            }
        
        return None
    
    def generate_training_config(
        self,
        framework: FineTuningFramework,
        config: TrainingConfig = None
    ) -> Dict:
        """
        Generate training configuration for a framework.
        
        Args:
            framework: Target framework
            config: Training configuration
            
        Returns:
            Configuration dictionary
        """
        if config is None:
            config = TrainingConfig()
        
        base_config = config.to_dict()
        
        if framework == FineTuningFramework.UNSLOTH:
            return {
                "model_name": config.base_model,
                "max_seq_length": config.max_seq_length,
                "load_in_4bit": True,
                "lora_config": {
                    "r": config.lora_r,
                    "lora_alpha": config.lora_alpha,
                    "lora_dropout": config.lora_dropout,
                    "target_modules": ["q_proj", "k_proj", "v_proj", "o_proj",
                                       "gate_proj", "up_proj", "down_proj"]
                },
                "training_args": {
                    "per_device_train_batch_size": config.batch_size,
                    "gradient_accumulation_steps": config.gradient_accumulation,
                    "learning_rate": config.learning_rate,
                    "num_train_epochs": config.num_epochs,
                    "warmup_ratio": config.warmup_ratio,
                    "weight_decay": config.weight_decay,
                    "output_dir": config.output_dir,
                    "fp16": True,
                    "logging_steps": 10,
                    "save_strategy": "epoch"
                }
            }
        
        elif framework == FineTuningFramework.HUGGINGFACE:
            return {
                "model_name_or_path": config.base_model,
                "max_length": config.max_seq_length,
                "lora_r": config.lora_r,
                "lora_alpha": config.lora_alpha,
                "lora_dropout": config.lora_dropout,
                "per_device_train_batch_size": config.batch_size,
                "gradient_accumulation_steps": config.gradient_accumulation,
                "learning_rate": config.learning_rate,
                "num_train_epochs": config.num_epochs,
                "warmup_ratio": config.warmup_ratio,
                "output_dir": config.output_dir,
                "bf16": True
            }
        
        elif framework == FineTuningFramework.AXOLOTL:
            return {
                "base_model": config.base_model,
                "sequence_len": config.max_seq_length,
                "adapter": "lora",
                "lora_r": config.lora_r,
                "lora_alpha": config.lora_alpha,
                "lora_dropout": config.lora_dropout,
                "gradient_accumulation_steps": config.gradient_accumulation,
                "micro_batch_size": config.batch_size,
                "learning_rate": config.learning_rate,
                "num_epochs": config.num_epochs,
                "output_dir": config.output_dir,
                "bf16": True,
                "flash_attention": True
            }
        
        return base_config
    
    def save_config(
        self,
        framework: FineTuningFramework,
        config: TrainingConfig = None
    ) -> str:
        """Save training configuration to file."""
        config_dict = self.generate_training_config(framework, config)
        
        config_path = self.data_dir / "configs" / f"{framework.value}_config.json"
        with open(config_path, 'w') as f:
            json.dump(config_dict, f, indent=2)
        
        return str(config_path)


def generate_unsloth_training_script(config_path: str, data_path: str) -> str:
    """
    Generate a complete Unsloth fine-tuning script.
    
    Args:
        config_path: Path to config JSON
        data_path: Path to training data JSONL
        
    Returns:
        Python script as string
    """
    script = '''#!/usr/bin/env python3
"""
Domain-Specialized Model Fine-Tuning Script (Unsloth)

Generated for Research Paper Explainer
"""

import json
from unsloth import FastLanguageModel
from datasets import load_dataset
from trl import SFTTrainer
from transformers import TrainingArguments

# Load configuration
with open("{config_path}") as f:
    config = json.load(f)

# Load model with 4-bit quantization
model, tokenizer = FastLanguageModel.from_pretrained(
    model_name=config["model_name"],
    max_seq_length=config["max_seq_length"],
    load_in_4bit=config["load_in_4bit"],
    dtype=None,  # Auto-detect
)

# Add LoRA adapters
model = FastLanguageModel.get_peft_model(
    model,
    r=config["lora_config"]["r"],
    lora_alpha=config["lora_config"]["lora_alpha"],
    lora_dropout=config["lora_config"]["lora_dropout"],
    target_modules=config["lora_config"]["target_modules"],
    use_gradient_checkpointing="unsloth",
    random_state=42,
)

# Load training data
dataset = load_dataset("json", data_files="{data_path}", split="train")

# Format function
def format_example(example):
    text = tokenizer.apply_chat_template(
        example["conversations"],
        tokenize=False,
        add_generation_prompt=False
    )
    return {{"text": text}}

dataset = dataset.map(format_example)

# Training arguments
training_args = TrainingArguments(
    **config["training_args"]
)

# Trainer
trainer = SFTTrainer(
    model=model,
    tokenizer=tokenizer,
    train_dataset=dataset,
    dataset_text_field="text",
    max_seq_length=config["max_seq_length"],
    args=training_args,
)

# Train
trainer.train()

# Save
model.save_pretrained_merged(
    config["training_args"]["output_dir"],
    tokenizer,
    save_method="merged_16bit",
)

print(f"Model saved to {{config['training_args']['output_dir']}}")
'''.format(config_path=config_path, data_path=data_path)
    
    return script
