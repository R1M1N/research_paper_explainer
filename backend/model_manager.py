"""
Intelligent Model Manager for Research Paper Analysis
Automatically selects and manages models based on system resources and task requirements
"""

import os
import torch
import gc
import logging
from typing import Dict, Optional, List, Any, Tuple
from dataclasses import dataclass
from enum import Enum
import psutil
import requests

logger = logging.getLogger(__name__)

class TaskType(Enum):
    """Types of tasks that can be performed"""
    OCR = "ocr"
    VISION_UNDERSTANDING = "vision_understanding" # Image analysis
    TEXT_GENERATION = "text_generation"
    EMBEDDINGS = "embeddings"          # Text/Image embeddings
    REASONING = "reasoning"
    SYNTHESIS = "synthesis"            # Full paper synthesis
    RERANKING = "reranking"            # Search result reranking
    AGENTIC_BROWSING = "agentic_browsing" # Web navigation (UI-TARS)
    CODING = "coding"                  # Terminal/Python execution (OpenThinker)
    HTML_PARSING = "html_parsing"      # High-fidelity HTML to Markdown/JSON


class ModelSource(Enum):
    """Source of the model (Local HF, Ollama, etc.)"""
    HUGGINGFACE = "hf"
    OLLAMA = "ollama"

@dataclass
class SystemResources:
    """System resource information"""
    gpu_name: str
    gpu_total_vram_gb: float
    gpu_free_vram_gb: float
    cpu_ram_total_gb: float
    cpu_ram_free_gb: float
    has_cuda: bool
    
    @classmethod
    def detect(cls) -> 'SystemResources':
        """Detect current system resources"""
        has_cuda = torch.cuda.is_available()
        
        if has_cuda:
            gpu_props = torch.cuda.get_device_properties(0)
            gpu_name = gpu_props.name
            gpu_total_vram_gb = gpu_props.total_memory / (1024**3)
            gpu_free_vram_gb = (gpu_props.total_memory - torch.cuda.memory_allocated(0)) / (1024**3)
        else:
            gpu_name = "No GPU"
            gpu_total_vram_gb = 0.0
            gpu_free_vram_gb = 0.0
        
        mem = psutil.virtual_memory()
        cpu_ram_total_gb = mem.total / (1024**3)
        cpu_ram_free_gb = mem.available / (1024**3)
        
        return cls(
            gpu_name=gpu_name,
            gpu_total_vram_gb=gpu_total_vram_gb,
            gpu_free_vram_gb=gpu_free_vram_gb,
            cpu_ram_total_gb=cpu_ram_total_gb,
            cpu_ram_free_gb=cpu_ram_free_gb,
            has_cuda=has_cuda
        )

@dataclass
class ModelConfig:
    """Configuration for a specific model"""
    name: str
    model_id: str
    task_type: TaskType
    source: ModelSource
    min_vram_gb: float
    min_ram_gb: float
    supports_quantization: bool
    priority: int  # Lower is higher priority
    
class IntelligentModelManager:
    """
    Intelligent model manager that:
    1. Detects system resources
    2. Selects appropriate models based on available resources
    3. Handles model loading/unloading with memory cleanup
    4. Supports quantization for memory efficiency
    """
    
    # Prioritizing user's local working cache and Ollama models
    AVAILABLE_MODELS = [
        # Vision-Language Models (Omni/VLM)
        ModelConfig(
            name="MiniCPM-o-4.5",
            model_id="openbmb/MiniCPM-o-4_5",
            task_type=TaskType.VISION_UNDERSTANDING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=1
        ),
        ModelConfig(
            name="Qwen2.5-VL-7B",
            model_id="qwen2.5-vl:7b-instruct",
            task_type=TaskType.VISION_UNDERSTANDING,
            source=ModelSource.OLLAMA,
            min_vram_gb=6.0,
            min_ram_gb=8.0,
            supports_quantization=True,
            priority=2
        ),
        
        # Reasoning Models (Ollama & HF)
        # Zenith-Planner-Primary: AgentCPM-Explore
        ModelConfig(
            name="AgentCPM-Explore",
            model_id="openbmb/AgentCPM-Explore", 
            task_type=TaskType.REASONING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=12.0,
            supports_quantization=True,
            priority=1
        ),
        # Zenith-Planner-Alt1: Intern-S1-mini
        ModelConfig(
            name="Intern-S1-mini",
            model_id="internlm/Intern-S1-mini",
            task_type=TaskType.REASONING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=6.0,
            min_ram_gb=12.0,
            supports_quantization=True,
            priority=2
        ),
        # Zenith-Planner-Alt2: Nemotron-8B
        ModelConfig(
            name="Nemotron-8B-Thinking",
            model_id="nvidia/Nemotron-Cascade-8B-Thinking",
            task_type=TaskType.REASONING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=6.0,
            min_ram_gb=12.0,
            supports_quantization=True,
            priority=3
        ),
        # Zenith-Planner-Alt3-XL: Nemotron-14B-Thinking
        ModelConfig(
            name="Nemotron-14B-Thinking",
            model_id="nvidia/Nemotron-Cascade-14B-Thinking", 
            task_type=TaskType.REASONING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=10.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=4
        ),
        # SECONDARY REASONER: DeepSeek-R1-Distill-Qwen-14B
        ModelConfig(
            name="DeepSeek-R1-14B",
            model_id="deepseek-ai/DeepSeek-R1-Distill-Qwen-14B", 
            task_type=TaskType.REASONING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=10.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=5
        ),
        
        # Text Generation Models (Ollama & HF)
        ModelConfig(
            name="GLM-4.7-Flash",
            model_id="glm-4.7-flash:latest",
            task_type=TaskType.TEXT_GENERATION,
            source=ModelSource.OLLAMA,
            min_vram_gb=16.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=1
        ),
        ModelConfig(
            name="AgentCPM-Report",
            model_id="openbmb/AgentCPM-Report",
            task_type=TaskType.TEXT_GENERATION,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=2
        ),
        
        # Synthesis Models (Expert-level report generation)
        # DEEP RESEARCH / SYNTHESIS (MiroThinker) - The "Big Brain"
        ModelConfig(
            name="MiroThinker-30B",
            model_id="miromind-ai/MiroThinker-v1.5-30B",
            task_type=TaskType.SYNTHESIS,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=18.0, # Requires 24GB+ or heavy offloading (Not safe for 12GB)
            min_ram_gb=32.0,
            supports_quantization=True,
            priority=3 # Demoted: OOM on 12GB
        ),
        # Fallback Synthesis - Fara-7B (Fast & Capable)
        ModelConfig(
            name="Fara-7B",
            model_id="microsoft/Fara-7B",
            task_type=TaskType.SYNTHESIS,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=2 
        ),
        # Promoted to Priority 1: Fits in 12GB VRAM (5GB load)
        ModelConfig(
            name="AgentCPM-Report-Synthesis",
            model_id="openbmb/AgentCPM-Report", # Or Qwen2.5-7B if AgentCPM unavailable
            task_type=TaskType.SYNTHESIS,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=6.0,
            min_ram_gb=8.0,
            supports_quantization=True,
            priority=1
        ),
        
        # Embeddings Models (HF) - UPDATED FOR FINAL PIPELINE (2B version)
        ModelConfig(
            name="Qwen3-VL-Embedding-2B",
            model_id="Qwen/Qwen3-VL-Embedding-2B",
            task_type=TaskType.EMBEDDINGS,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=4.0,
            min_ram_gb=8.0,
            supports_quantization=False,
            priority=1
        ),
        # ... (keep other embeddings)

        # Reranking Models
        ModelConfig(
            name="Qwen3-VL-Reranker-2B",
            model_id="Qwen/Qwen3-VL-Reranker-2B",
            task_type=TaskType.RERANKING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=4.0, # 2B model fits easily
            min_ram_gb=8.0,
            supports_quantization=False,
            priority=1
        ),
        
        # Agentic Browsing
        ModelConfig(
            name="UI-TARS-7B",
            model_id="ByteDance-Seed/UI-TARS-1.5-7B",
            task_type=TaskType.AGENTIC_BROWSING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=16.0,
            supports_quantization=True,
            priority=1
        ),
        ModelConfig(
            name="Browser-Use-30B",
            model_id="model/browser-use/bu-30b-a3b-preview", # Local path or Hub ID
            task_type=TaskType.AGENTIC_BROWSING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=12.0, # Needs massive VRAM or full offload
            min_ram_gb=32.0,
            supports_quantization=True,
            priority=2
        ),
        
        # Coding / Terminal Automation (OpenThinker)
        ModelConfig(
            name="OpenThinker-Agent-v1",
            model_id="open-thoughts/OpenThinker-Agent-v1",
            task_type=TaskType.CODING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=6.0,
            min_ram_gb=12.0,
            supports_quantization=True,
            priority=1
        ),
        
        # High-Fidelity Parsing (ReaderLM & Schematron)
        ModelConfig(
            name="ReaderLM-v2",
            model_id="jinaai/ReaderLM-v2",
            task_type=TaskType.HTML_PARSING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=4.0,
            min_ram_gb=8.0,
            supports_quantization=False,
            priority=1
        ),
        ModelConfig(
            name="Schematron-8B",
            model_id="inference-net/Schematron-8B",
            task_type=TaskType.HTML_PARSING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=8.0,
            min_ram_gb=12.0,
            supports_quantization=True,
            priority=1
        ),
        ModelConfig(
            name="Schematron-3B",
            model_id="inference-net/Schematron-3B",
            task_type=TaskType.HTML_PARSING,
            source=ModelSource.HUGGINGFACE,
            min_vram_gb=4.0,
            min_ram_gb=8.0,
            supports_quantization=True,
            priority=2
        ),
    ]
    
    def __init__(self):
        self.resources = SystemResources.detect()
        self.loaded_models: Dict[str, Any] = {}
        self.selected_models: Dict[TaskType, ModelConfig] = {}
        
        logger.info(f"System Resources Detected:")
        logger.info(f"  GPU: {self.resources.gpu_name}")
        logger.info(f"  VRAM: {self.resources.gpu_free_vram_gb:.2f}GB / {self.resources.gpu_total_vram_gb:.2f}GB")
        logger.info(f"  RAM: {self.resources.cpu_ram_free_gb:.2f}GB / {self.resources.cpu_ram_total_gb:.2f}GB")
        
        self._select_models()
    
    def log_memory_usage(self, stage: str):
        """Log detailed memory usage at a specific stage"""
        if self.resources.has_cuda:
            import torch
            allocated_gb = torch.cuda.memory_allocated() / 1e9
            reserved_gb = torch.cuda.memory_reserved() / 1e9
            logger.info(f"[{stage}] VRAM: {allocated_gb:.2f}GB allocated | {reserved_gb:.2f}GB reserved")
        
        # Also log RAM
        import psutil
        ram_used_gb = (psutil.virtual_memory().total - psutil.virtual_memory().available) / 1e9
        logger.info(f"[{stage}] RAM: {ram_used_gb:.2f}GB / {psutil.virtual_memory().total / 1e9:.2f}GB")
    
    def _select_models(self):
        """Automatically select best models based on available resources"""
        for task_type in TaskType:
            # Get all models for this task, sorted by priority
            candidates = [
                m for m in self.AVAILABLE_MODELS 
                if m.task_type == task_type
            ]
            candidates.sort(key=lambda x: x.priority)
            
            # Select first model that fits
            for model in candidates:
                # Ollama models are external, assume they fit if requested
                if model.source == ModelSource.OLLAMA:
                    self.selected_models[task_type] = model
                    logger.info(f"Selected {model.name} (Ollama) for {task_type.value}")
                    break
                # HF models: Be optimistic since we unload before loading
                # Just check if the model COULD fit with full VRAM available
                elif model.min_vram_gb <= self.resources.gpu_total_vram_gb:
                    self.selected_models[task_type] = model
                    logger.info(f"Selected {model.name} (HF) for {task_type.value}")
                    break
            
            if task_type not in self.selected_models:
                logger.warning(f"No model selected for {task_type.value}")
    
    def _can_fit_model(self, model: ModelConfig) -> bool:
        """Check if model can fit in available memory"""
        if self.resources.has_cuda:
            return (
                self.resources.gpu_free_vram_gb >= model.min_vram_gb and
                self.resources.cpu_ram_free_gb >= model.min_ram_gb
            )
        else:
            # CPU-only: need more RAM
            return self.resources.cpu_ram_free_gb >= (model.min_ram_gb + model.min_vram_gb)
    
    def unload_model(self, task_type: TaskType):
        """Unload a specific model and clear memory"""
        keys_to_remove = [k for k in self.loaded_models.keys() if k.startswith(task_type.value)]
        for key in keys_to_remove:
            model_info = self.loaded_models.pop(key)
            # Cleanup HF model
            if isinstance(model_info, dict) and model_info.get("type") == "hf":
                if "model" in model_info:
                    del model_info["model"]
                if "tokenizer" in model_info:
                    del model_info["tokenizer"]
            elif hasattr(model_info, "model"): # SentenceTransformer or similar
                del model_info
            
        gc.collect()
        if self.resources.has_cuda:
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            
        logger.info(f"Unloaded model for {task_type.value} and cleaned memory")

    def unload_all_models(self):
        """Unload ALL loaded models to clear VRAM for a new task"""
        logger.info("Sequential Mode: Unloading all models to clear VRAM")
        tasks = list(TaskType)
        for task in tasks:
            keys_to_remove = [k for k in self.loaded_models.keys() if k.startswith(task.value)]
            for key in keys_to_remove:
                self.loaded_models.pop(key)
        
        # Aggressive GC
        gc.collect()
        if self.resources.has_cuda:
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
        
        self.log_memory_usage("After Unload All")
        logger.info("VRAM Cleared")

    def load_model_for_task(self, task_type: TaskType, use_quantization: bool = True) -> Optional[Any]:
        """Load the selected model or return Ollama metadata"""
        if task_type not in self.selected_models:
            return None
        
        model_config = self.selected_models[task_type]
        model_key = f"{task_type.value}_{model_config.name}"
        
        # If already loaded, just return it
        if model_key in self.loaded_models:
            return self.loaded_models[model_key]
        
        # SEQUENTIAL MODE: Unload everything else before loading a new heavy model
        # Only do this if we are not loading a paper embedding model (which is light)
        if task_type != TaskType.EMBEDDINGS:
            self.unload_all_models()
        
        if model_config.source == ModelSource.OLLAMA:
            info = {"type": "ollama", "model_id": model_config.model_id}
            self.loaded_models[model_key] = info
            return info
        
        # Load local HF model
        logger.info(f"Loading local HF model: {model_config.name}")
        try:
            if task_type == TaskType.EMBEDDINGS:
                from sentence_transformers import SentenceTransformer
                model = SentenceTransformer(model_config.model_id)
                self.loaded_models[model_key] = model
                return model
            
            # Standard Transformers loading
            from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig
            
            # Load HuggingFace model (Local)
            # Check system VRAM to determine quantization automatically
            # If < 24GB VRAM, force 4-bit for heavy models like AgentCPM-Report (16GB)
            import torch
            
            # Default config
            bnb_config = None
            
            # AUTOMATIC QUANTIZATION STRATEGY
            # If it's an 8B+ model, we MUST use NF4 to fit in 12GB VRAM.
            # If it's a 2B model, we force FP16 for better quality since it fits (4GB).
            is_large_model = "8B" in model_config.name or "30B" in model_config.name or "7B" in model_config.name
            is_small_model = "2B" in model_config.name or "1B" in model_config.name or "nano" in model_config.name
            
            if (use_quantization or self.resources.gpu_total_vram_gb < 20) and not is_small_model:
                logger.info(f"🔧 Enforcing 4-bit NF4 quantization for {model_config.model_id} (Large Model)")
                self.log_memory_usage("Before Loading Model")
                bnb_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_quant_type="nf4",
                    bnb_4bit_use_double_quant=True,
                    llm_int8_enable_fp32_cpu_offload=True 
                )
            else:
                logger.info(f"🚀 Loading {model_config.model_id} in FP16 (Optimization: Quality over VRAM for small models)")
                self.log_memory_usage("Before Loading Model")
            
            # Trust remote code is needed for models like Qwen/AgentCPM
            try:
                # Consolidated loading logic
                logger.info(f"Loading model {model_config.model_id} with device_map='auto'")
                
                # Load with comprehensive settings for stability
                # VRAM CAP: Ensure model weights don't choke the generation buffer
                # For 12GB, we cap weights at 8GB, leaving 4GB for KV cache/system.
                max_memory = {0: "8GiB", "cpu": "24GiB"}
                
                model = AutoModelForCausalLM.from_pretrained(
                    model_config.model_id,
                    device_map="auto", 
                    max_memory=max_memory,
                    offload_folder="./offload", 
                    trust_remote_code=True,
                    quantization_config=bnb_config,
                    torch_dtype=torch.float16,
                    attn_implementation="sdpa",
                    local_files_only=True,
                    low_cpu_mem_usage=True
                )
                
                tokenizer = AutoTokenizer.from_pretrained(
                    model_config.model_id, 
                    trust_remote_code=True,
                    local_files_only=True
                )
                
                self.loaded_models[model_key] = {
                    "model": model,
                    "tokenizer": tokenizer,
                    "type": "hf_local"
                }
                
                logger.info(f"✅ HF Model {model_config.model_id} loaded successfully (4-bit: {bnb_config is not None})")
                self.log_memory_usage(f"After Loading {model_config.name}")
                return self.loaded_models[model_key]
            except Exception as e:
                logger.error(f"Failed to load HF model {model_config.model_id}: {e}")
                return None
        except Exception as e:
            logger.error(f"Error loading {model_config.name}: {e}")
            return None

    def call_ollama(self, model_id: str, prompt: str, system_prompt: str = None, images: List[str] = None) -> str:
        """Helper to call Ollama API (supports vision)"""
        import requests
        url = "http://localhost:11434/api/generate"
        payload = {
            "model": model_id,
            "prompt": prompt,
            "system": system_prompt,
            "stream": False
        }
        if images:
            payload["images"] = images
            
        try:
            # SENTIENT MODE: No timeouts - wait indefinitely for quality output
            logger.debug("⏳ Ollama request with infinite timeout (sentience mode)")
            response = requests.post(url, json=payload, timeout=None)
            response.raise_for_status()
            return response.json().get("response", "")
        except Exception as e:
            logger.error(f"Ollama error: {e}")
            return f"Ollama Error: {str(e)}"
    
    def unload_model(self, task_type: TaskType):
        """Unload model and free memory"""
        model_config = self.selected_models.get(task_type)
        if not model_config:
            return
        
        model_key = f"{task_type.value}_{model_config.name}"
        
        if model_key in self.loaded_models:
            logger.info(f"Unloading model: {model_config.name}")
            del self.loaded_models[model_key]
            
            # Force garbage collection and CUDA cache cleanup
            gc.collect()
            if torch.cuda.is_available():
                torch.cuda.empty_cache()
                torch.cuda.synchronize()
            
            logger.info(f"Memory cleaned after unloading {model_config.name}")

    def unload_all_models(self):
        """Unload all currently loaded models to clear VRAM (Aggressive Cleanup)"""
        logger.info("Sequential Mode: Unloading all models to clear VRAM")
        
        # 1. Unload loaded HF models
        # Iterate over all possible tasks to catch any lingerers
        for task in TaskType:
            self.unload_model(task)
            
        # 2. Clear Ollama Models (Explicitly via API)
        try:
            # Purge common models we use
            targets = ["qwen3-vl:30b", "glm-4.7-flash:latest", "llama3.2-vision:latest"]
            for model_name in targets:
                try:
                    requests.post(
                        "http://localhost:11434/api/generate",
                        json={"model": model_name, "keep_alive": 0},
                        timeout=1
                    )
                except:
                    pass
        except Exception as e:
            logger.warning(f"Failed to purge Ollama models: {e}")

        # 3. Aggressive GC
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            torch.cuda.ipc_collect()
            torch.cuda.synchronize()
            
        mem = psutil.virtual_memory()
        logger.info(f"VRAM Cleared. RAM: {mem.used/1024**3:.1f}/{mem.total/1024**3:.1f}GB")

    
    def get_model_info(self, task_type: TaskType) -> Optional[Dict[str, str]]:
        """Get information about selected model for a task"""
        if task_type not in self.selected_models:
            return None
        
        model_config = self.selected_models[task_type]
        return {
            "name": model_config.name,
            "model_id": model_config.model_id,
            "task": task_type.value,
            "min_vram": f"{model_config.min_vram_gb}GB",
            "quantization": "Supported" if model_config.supports_quantization else "Not supported"
        }
    
    def get_all_selected_models(self) -> Dict[str, Dict[str, str]]:
        """Get information about all selected models"""
        return {
            task_type.value: self.get_model_info(task_type)
            for task_type in self.selected_models
        }


# Global instance
_model_manager = None

def get_model_manager() -> IntelligentModelManager:
    """Get the global model manager instance"""
    global _model_manager
    if _model_manager is None:
        _model_manager = IntelligentModelManager()
    return _model_manager

# Alias for backward compatibility
ModelManager = IntelligentModelManager
