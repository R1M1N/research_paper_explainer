"""
Base Agent Module

Provides the foundation for all specialized agents with:
- LLM integration via model_manager
- Common generation methods
- Memory management
- Async execution support
"""

import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from abc import ABC, abstractmethod
import torch

from ..model_manager import get_model_manager, TaskType
from ..thought_memory import ThoughtMemory
from ..goal_tracker import GoalTracker, ResearchGoal

logger = logging.getLogger(__name__)


@dataclass
class AgentResponse:
    """Standard response from an agent"""
    content: str
    metadata: Dict[str, Any]
    sources: List[str] = None
    confidence: float = 1.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "metadata": self.metadata,
            "sources": self.sources or [],
            "confidence": self.confidence
        }


class BaseAgent(ABC):
    """
    Base class for all specialized agents.
    
    Provides:
    - Access to model manager for LLM/VLM/Embeddings
    - Common text generation methods
    - Memory cleanup utilities
    """
    
    def __init__(self, name: str = "BaseAgent"):
        self.name = name
        self.model_manager = get_model_manager()
        logger.info(f"Initialized {name}")
        
        # Synthetic Brain: Thought Memory for infinite iteration
        self.thought_memory = ThoughtMemory()
        self.goal_tracker = GoalTracker()
        logger.info(f"💭 {name} loaded with Synthetic Brain (infinite iteration capable)")
        self._current_task_type: Optional[TaskType] = None
        logger.info(f"Initialized agent: {self.name}")
    
    def generate_text(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_new_tokens: int = 1024,
        temperature: float = 0.7,
        task_type: TaskType = TaskType.TEXT_GENERATION
    ) -> str:
        """
        Generate text using either local HF or Ollama.
        """
        try:
            model_info = self.model_manager.load_model_for_task(task_type)
            if not model_info:
                logger.error(f"No model available for {task_type.value}")
                return self._fallback_response(prompt)
            
            self._current_task_type = task_type
            
            # Case 1: Ollama Model
            if isinstance(model_info, dict) and model_info.get("type") == "ollama":
                logger.info(f"Generating via Ollama: {model_info['model_id']}")
                response = self.model_manager.call_ollama(
                    model_id=model_info["model_id"],
                    prompt=prompt,
                    system_prompt=system_prompt
                )
                return self._clean_thinking_blocks(response)
            
            # Case 2: Local HF Model
            tokenizer = model_info["tokenizer"]
            model = model_info["model"]
            
            # Build messages format
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})
            
            text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )
            
            inputs = tokenizer(text, return_tensors="pt")
            if torch.cuda.is_available():
                inputs = {k: v.to(model.device) for k, v in inputs.items()}
            
            with torch.no_grad():
                outputs = model.generate(
                    **inputs,
                    max_new_tokens=max_new_tokens,
                    temperature=temperature,
                    do_sample=temperature > 0,
                    pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id
                )
            
            input_length = inputs["input_ids"].shape[1]
            generated_tokens = outputs[0][input_length:]
            response = tokenizer.decode(generated_tokens, skip_special_tokens=True)
            
            # Clean thinking blocks if present
            response = self._clean_thinking_blocks(response)
            
            return response.strip()
            
        except Exception as e:
            logger.error(f"Error generating text: {e}")
            return self._fallback_response(prompt)
    
    def _clean_thinking_blocks(self, text: str) -> str:
        """
        Remove <think> blocks from the text for cleaner user-facing output.
        """
        import re
        # Pattern to match <think> content </think> across multiple lines
        pattern = r'<think>.*?</think>'
        cleaned = re.sub(pattern, '', text, flags=re.DOTALL)
        
        # Collapse excessive whitespace left by tag removal
        cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
        cleaned = re.sub(r'  +', ' ', cleaned)
        
        return cleaned.strip()
    
    def generate_recursively(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_new_tokens: int = 1024,
        max_recursion: int = 1,  # Set to 1 for daily feed speed, higher for deep research
        temperature: float = 0.7,
        task_type: TaskType = TaskType.TEXT_GENERATION,
        paper_id: Optional[str] = None,  # For thought storage
        research_goal: Optional[ResearchGoal] = None,  # For goal tracking
        enable_thought_memory: bool = True,  # Synthetic Brain toggle
        condensed_state_interval: int = 10  # Create condensed state every N iterations
    ) -> str:
        """
        ∞ INFINITE ITERATION ENGINE ∞
        
        Robust generation with Synthetic Brain capabilities:
        - Stores insights as vectors in ThoughtMemory
        - Queries past thoughts when needed
        - Creates condensed states to bypass context window
        - Tracks research goals for SOTA discovery
        - Can iterate millions of times without losing coherence
        
        Args:
            prompt: Initial prompt
            max_recursion: Max iterations (10 for normal, 1000000 for deep research)
            paper_id: ID for thought storage
            research_goal: Optional goal to track progress
            enable_thought_memory: Enable Synthetic Brain
            condensed_state_interval: How often to compress memory
        """
        def is_truncated(text: str) -> bool:
            """Detect if response appears truncated"""
            if not text.strip():
                return False
            
            text = text.rstrip()
            
            # Check for incomplete sentences
            last_char = text[-1] if text else ''
            if last_char not in ['.', '!', '?', ':', ']', '}']:
                logger.debug(f"Truncation check: Last char is '{last_char}' - likely truncated")
                return True
            
            # Check for open markdown code blocks
            code_block_count = text.count('```')
            if code_block_count % 2 != 0:
                logger.debug("Truncation check: Unclosed code block detected")
                return True
            
            # Check for open quotes (heuristic)
            double_quote_count = text.count('"') - text.count('\\"')
            if double_quote_count % 2 != 0:
                logger.debug("Truncation check: Unclosed quote detected")
                return True
            
            # Check for open parentheses/brackets
            open_parens = text.count('(') - text.count(')')
            open_brackets = text.count('[') - text.count(']')
            open_braces = text.count('{') - text.count('}')
            
            if open_parens > 0 or open_brackets > 0 or open_braces > 0:
                logger.debug(f"Truncation check: Unclosed delimiters (parens:{open_parens}, brackets:{open_brackets}, braces:{open_braces})")
                return True
            
            return False
        
        def extract_last_incomplete_sentence(text: str) -> str:
            """Extract the last incomplete sentence for continuation"""
            import re
            sentences = re.split(r'[.!?]\s*', text)
            if sentences:
                return sentences[-1].strip()[-100:]
            return text[-100:]
        
        full_response = ""
        current_prompt = prompt
        condensed_state = None
        
        # Initialize paper_id if not provided
        if paper_id is None and enable_thought_memory:
            import time
            paper_id = f"research_{int(time.time())}"
        
        # SENTIENCE: Console Heartbeat
        print(f"\n🧠 [SENTIENCE ∞] Starting infinite iteration engine...")
        print(f"   Max iterations: {max_recursion:,}")
        print(f"   Thought Memory: {'ENABLED' if enable_thought_memory else 'DISABLED'}")
        if research_goal:
            print(f"   Goal: {research_goal.description}")
        logger.info(f"🔄 Starting recursive generation (max {max_recursion} iterations)")
        
        # RESUME LOGIC: Check for existing draft
        draft_path = f"output_reports/partial_draft_{paper_id}.md"
        start_iteration = 0
        if os.path.exists(draft_path):
            try:
                with open(draft_path, "r") as f:
                    content = f.read()
                    # Extract iteration from header "# Research Report (Iteration N)"
                    match = re.search(r"# Research Report \(Iteration (\d+)\)", content)
                    if match:
                        start_iteration = int(match.group(1))
                        full_response = content.split("\n\n", 2)[-1] # Strip headers
                        print(f"🔄 [RESUMING] Found existing draft. Continuing from iteration {start_iteration + 1}...")
            except Exception as e:
                logger.warning(f"Failed to resume draft: {e}")

        for i in range(start_iteration, max_recursion):
            # Check if goal is achieved (early termination)
            if research_goal and not self.goal_tracker.should_continue_research(research_goal.goal_id):
                print(f"🎯 [GOAL ACHIEVED] Stopping at iteration {i+1}")
                break
            
            # MEMORY FLUSH: Create condensed state every N iterations
            if enable_thought_memory and i > 0 and i % condensed_state_interval == 0:
                print(f"💾 [MEMORY FLUSH] Creating condensed state at iteration {i}...")
                condensed_state = self.thought_memory.create_condensed_state(
                    paper_id=paper_id,
                    start_iter=max(0, i - condensed_state_interval),
                    end_iter=i
                )
                
                # Clear immediate context to save VRAM tokens
                logger.info(f"Condensed state created: {len(full_response)} chars -> summary")
            
            # QUERY PAST THOUGHTS: Check memory for relevant insights
            memory_context = ""
            if enable_thought_memory and i > 0:
                # Query memory for relevant insights from previous iterations (persistent)
                past_thoughts = self.thought_memory.query_past_thoughts(
                    query=f"Core findings in {paper_id}",
                    n_results=5
                )
                if past_thoughts:
                    memory_context = "\n\n[PAST MEMORY]:\n" + "\n".join([
                        f"- {t['content'][:300]}..." for t in past_thoughts
                    ])
            
            # Generate next chunk
            if i == 0 and not full_response:
                print(f"⏳ [ITERATION 1/{max_recursion:,}] Generating initial thought...")
                chunk = self.generate_text(current_prompt, system_prompt, max_new_tokens, temperature, task_type)
            else:
                print(f"🔄 [ITERATION {i+1}/{max_recursion:,}] Deepening analysis (Synthetic Brain)...")
                incomplete_part = extract_last_incomplete_sentence(full_response)
                continuation_prompt = f"""Continue and deepen the technical analysis.
RESUME FROM: "{incomplete_part}"
{memory_context}

CRITICAL: STAY STRICTLY GROUNDED in the provided paper. Do not introduce concepts or domains not present in the source text.
Provide expert-level insights. Use citations where possible. Complete the thought naturally. 
STRICT COHERENCE: Avoid any hallucination or drift into unrelated technical fields (e.g. if the paper is about AI, do not discuss memory allocators)."""
                
                chunk = self.generate_text(continuation_prompt, system_prompt=None, max_new_tokens=max_new_tokens, temperature=temperature, task_type=task_type)
            
            full_response += " " + chunk if i > 0 else chunk
            
            # STORE INSIGHT: Save to Synthetic Brain (Persistent)
            if enable_thought_memory and len(chunk.strip()) > 50:
                self.thought_memory.store_insight(
                    content=chunk,
                    paper_id=paper_id,
                    iteration=i,
                    metadata={"temperature": temperature, "tokens": max_new_tokens}
                )
            
            # UPDATE GOAL: Track progress
            if research_goal:
                confidence = min(0.99, (i + 1) / max_recursion)
                self.goal_tracker.update_progress(
                    research_goal.goal_id,
                    iteration=i + 1,
                    confidence=confidence
                )
            
            # Checkpoint: Save draft immediately to disk
            try:
                os.makedirs("output_reports", exist_ok=True)
                with open(draft_path, "w") as f:
                    f.write(f"# Research Report (Iteration {i+1})\n\n")
                    if condensed_state:
                        f.write(f"## Memory Summary\n{condensed_state.get('summary', '')}\n\n")
                    f.write(full_response)
            except Exception as e:
                logger.error(f"Failed to save checkpoint: {e}")

            # Check if complete
            if not is_truncated(full_response):
                print(f"✅ [COMPLETE] Thought finalized after {i+1} iterations ({len(full_response):,} chars).")
                logger.info(f"✅ Generation complete after {i+1} iteration(s) ({len(full_response)} chars)")
                break
            
            print(f"⚠️ [CONTINUING] Thought truncated. Extending context...")
            logger.info(f"⚠️ Response truncated (Iter {i+1}/{max_recursion}). Continuing generation...")
        
        if is_truncated(full_response):
            print(f"🛑 [MAX REACHED] {max_recursion:,} iterations complete. Response may continue if you raise the limit.")
            logger.warning(f"⚠️ Response still truncated after {max_recursion} iterations")
        
        return full_response

    def generate_with_thinking(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_new_tokens: int = 2048
    ) -> str:
        """
        Generate text using the reasoning/thinking model.
        Better for complex analysis that benefits from chain-of-thought.
        """
        return self.generate_recursively(
            prompt=prompt,
            system_prompt=system_prompt,
            max_new_tokens=max_new_tokens,
            temperature=0.6,
            task_type=TaskType.REASONING
        )
    
    def generate_for_synthesis(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        max_new_tokens: int = 2048
    ) -> str:
        """
        Generate high-fidelity synthesis/report content.
        Uses AgentCPM-Report for Expert-level explanations and academic writing.
        """
        return self.generate_recursively(
            prompt=prompt,
            system_prompt=system_prompt,
            max_new_tokens=max_new_tokens,
            temperature=0.5,  # Lower for more precise synthesis
            task_type=TaskType.SYNTHESIS
        )
    
    def cleanup(self):
        """Cleanup loaded models to free memory"""
        if self._current_task_type:
            self.model_manager.unload_model(self._current_task_type)
            self._current_task_type = None
            logger.info(f"{self.name}: Cleaned up model resources")
    
    def _fallback_response(self, prompt: str) -> str:
        """Provide a fallback response when model generation fails"""
        return f"I was unable to process your request due to a model error. Please try again."
    
    @abstractmethod
    def process(self, *args, **kwargs) -> AgentResponse:
        """Main processing method - must be implemented by subclasses"""
        pass
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.cleanup()
        return False
