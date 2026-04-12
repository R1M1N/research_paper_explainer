# Sentient Research Paper Explainer - Comprehensive Action Plan

## Core Philosophy: "Sentience = Task Completion Without Limits"

**Key Principles:**

1. **No Output Truncation**: Models must continue generation until thought is complete
2. **No Timeouts**: Infinite patience for quality results
3. **No Silent Failures**: Test one module at a time with detailed diagnostics
4. **Memory Optimization**: Fit 16.4GB models into 12GB VRAM via 4-bit quantization
5. **Deep Research**: Cross-reference sources, verify facts, never hallucinate

---

## 🔴 CRITICAL BLOCKERS (Must Fix First)

### Issue 1: Qwen3-VL-Embedding-8B Loading Failure

**Problem**: `'Qwen3VLConfig' object has no attribute 'hidden_size'`
**Impact**: Falls back to MPNet (undesired)
**Root Cause**: SentenceTransformers incompatible with Qwen3VL architecture
**Solution**: Bypass SentenceTransformers, load Qwen directly via Transformers

### Issue 2: Expert Mode Hangs After 1+ Hour

**Problem**: AgentCPM-Report loads but produces no output
**Root Cause**: Model likely not in 4-bit mode OR output truncation at token limit
**Solution**:

- Enforce 4-bit quantization logging
- Implement true recursive generation (not just max_tokens increase)

### Issue 3: Truncated Outputs (" \*\*Create a new test set (HiCBench...")

**Problem**: Responses cut mid-sentence
**Root Cause**: Token limits hit, no continuation mechanism
**Solution**: Detect incomplete sentences → Re-prompt with "continue from: [last sentence]"

---

## 📋 IMPLEMENTATION ROADMAP (One Task at a Time)

### **TASK 1: Fix Qwen3-VL-Embedding Loading**

**Priority**: CRITICAL
**Goal**: Make Qwen embedding work OR implement proper fallback

#### Sub-tasks:

1. **Research Qwen3-VL-Embedding Architecture**
   - Search Hugging Face docs for correct loading method
   - Check if it needs `AutoModel` instead of `SentenceTransformer`
2. **Implement Custom Embedding Loader**

   ```python
   # Load as raw Qwen3VL model
   from transformers import Qwen3VLModel, AutoProcessor
   model = Qwen3VLModel.from_pretrained(
       "Qwen/Qwen3-VL-Embedding-8B",
       trust_remote_code=True,
       torch_dtype=torch.float16,
       device_map="auto"
   )
   processor = AutoProcessor.from_pretrained(...)
   # Implement custom .encode() method
   ```

3. **Fallback Chain** (if Qwen fails):
   - Try PaddleOCR-VL-1.5 embeddings (you have 1.9GB model)
   - ONLY THEN fall back to MPNet

4. **Test in Isolation**:
   ```bash
   python -c "from backend.vector_database import VectorStore; vs = VectorStore(); print(vs.embedding_model)"
   ```

**Success Criteria**: No "hidden_size" error, no MPNet fallback

---

### **TASK 2: Enforce 4-Bit Quantization with Verification**

**Priority**: CRITICAL
**Goal**: Confirm models load in 4-bit, log memory usage

#### Sub-tasks:

1. **Add VRAM Logging to model_manager.py**:

   ```python
   import torch
   def log_vram_usage(stage):
       allocated = torch.cuda.memory_allocated() / 1e9
       reserved = torch.cuda.memory_reserved() / 1e9
       logger.info(f"[{stage}] VRAM: {allocated:.2f}GB allocated | {reserved:.2f}GB reserved")

   # Call after loading
   model = AutoModelForCausalLM.from_pretrained(...)
   log_vram_usage("After loading AgentCPM-Report")
   ```

2. **Verify 4-bit Loading**:
   - Check log for `BitsAndBytesConfig` application
   - Verify VRAM usage < 7GB for 16GB models

3. **Fix Conditional Logic**:
   ```python
   # Current: use_quantization OR vram < 20GB
   # Should be: use_quantization OR vram < 16GB (more aggressive)
   if use_quantization or self.resources.gpu_total_vram_gb < 16:
       # Force 4-bit
   ```

**Success Criteria**: AgentCPM-Report loads in ~5-6GB VRAM

---

### **TASK 3: Implement True Recursive Generation**

**Priority**: CRITICAL
**Goal**: Models continue generation until natural conclusion

#### Sub-tasks:

1. **Sentence Completion Detection**:

   ```python
   def is_truncated(text):
       # Check if ends mid-sentence
       if not text.strip():
           return False
       last_char = text.strip()[-1]
       # Incomplete if no sentence terminator
       if last_char not in ['.', '!', '?', ':', ';']:
           return True
       # Also check if ends with opening quote/paren
       if any(text.strip().endswith(c) for c in ['"', '(', '[', '{']):
           return True
       return False
   ```

2. **Continuation Prompt Strategy**:

   ```python
   def generate_recursively_smart(self, prompt, max_iterations=10):
       full_response = ""
       current_prompt = prompt

       for i in range(max_iterations):
           chunk = self.model.generate(current_prompt, max_tokens=2048)
           full_response += chunk

           if not is_truncated(chunk):
               break  # Natural conclusion

           # Extract last incomplete sentence
           last_sentence = extract_last_sentence(chunk)
           current_prompt = f"Continue from where you left off: '{last_sentence}'"
           logger.info(f"Recursion {i+1}: Continuing from '{last_sentence[:50]}...'")

       return full_response
   ```

3. **Test with Known Truncation Case**:
   - Run Expert explanation
   - Verify output extends past " \*\*Create a new test set (HiCBench..."

**Success Criteria**: Expert explanations are 5000+ tokens, complete thoughts

---

### **TASK 4: Remove All Timeouts**

**Priority**: HIGH
**Goal**: Models run indefinitely until completion

#### Sub-tasks:

1. **Update Ollama Timeout**:

   ```python
   # In model_manager.py
   response = ollama.chat(
       model=model_name,
       messages=messages,
       options={"timeout": 0}  # Infinite
   )
   ```

2. **Update HTTP Timeouts**:

   ```python
   # In all tool files (arxiv_api.py, github_api.py, etc.)
   requests.get(url, timeout=None)
   ```

3. **Update QA Agent Vector Search**:
   - Fix `This event loop is already running` error
   - Ensure async searches complete

**Success Criteria**: No "Read timed out" errors in any log

---

### **TASK 5: Create Modular Test Script (test_single_module.py Enhancement)**

**Priority**: HIGH
**Goal**: Test ONLY Expert mode in isolation

#### Sub-tasks:

1. **Add Verbose Logging Mode**:

   ```python
   parser.add_argument('--verbose', action='store_true')
   if args.verbose:
       logging.getLogger('backend').setLevel(logging.DEBUG)
   ```

2. **Add Memory Profiling**:

   ```python
   @task
   def test_expert(paper_path):
       log_system_resources("Before loading model")
       result = orchestrator.explain_paper(paper, level="expert")
       log_system_resources("After generation")
       print(f"Output length: {len(result.content)} chars")
   ```

3. **Save Full Output**:
   ```python
   output_file = f"expert_output_{timestamp}.md"
   with open(output_file, 'w') as f:
       f.write(result.content)
   print(f"Full output saved to {output_file}")
   ```

**Success Criteria**: Can run `python test_single_module.py --task expert --verbose` and see complete diagnostics

---

### **TASK 6: Strip `<think>` Blocks from Output**

**Priority**: MEDIUM
**Goal**: Clean user-facing text

#### Sub-tasks:

1. **Implement in BaseAgent**:

   ```python
   import re
   def strip_thinking_blocks(text):
       # Remove <think>...</think>
       cleaned = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL)
       # Remove extra whitespace
       cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
       return cleaned.strip()
   ```

2. **Apply in generate_recursively**:
   ```python
   raw_output = self.generate_recursively_smart(prompt)
   clean_output = strip_thinking_blocks(raw_output)
   return clean_output
   ```

**Success Criteria**: No `<think>` tags in final explanations

---

### **TASK 7: Fix PyMuPDF Import (document_processors.py)**

**Priority**: MEDIUM
**Goal**: Robust import that works in velli env

#### Already attempted fix:

```python
try:
    import fitz
except ImportError:
    import pymupdf as fitz
```

**Additional safeguard**:

```python
import sys
try:
    import fitz
except ImportError:
    try:
        import pymupdf as fitz
    except ImportError:
        logger.critical("PyMuPDF not found. Install: pip install pymupdf")
        sys.exit(1)
```

**Success Criteria**: `python -c "from backend.document_processors import PDFProcessor"` succeeds

---

### **TASK 8: Optimize RAM Usage (30.4GB Peak)**

**Priority**: LOW (after core fixes)
**Goal**: Reduce unnecessary memory allocation

#### Sub-tasks:

1. **Profile Memory**:

   ```bash
   pip install memory_profiler
   python -m memory_profiler test_single_module.py --task expert
   ```

2. **Likely Culprits**:
   - Loading multiple embeddings at once
   - Keeping full PDF in memory
   - Large vector stores

3. **Fixes**:
   - Delete PDF bytes after processing
   - Use streaming for large files
   - Unload embeddings when not needed

**Success Criteria**: Peak RAM < 20GB

---

## 🧪 TESTING PROTOCOL

### Phase 1: Component Tests (Isolated)

```bash
# Test 1: Embedding loading
python debug_imports.py

# Test 2: 4-bit quantization
python test_single_module.py --task expert --verbose 2>&1 | grep "4-bit"

# Test 3: Recursive generation
python test_single_module.py --task expert --verbose 2>&1 | wc -l  # Should be 1000+ lines
```

### Phase 2: Integration Test

```bash
# Full pipeline with ONE paper
python test_all_features.py
```

### Phase 3: Validation

- [ ] Expert explanation is 5000+ tokens?
- [ ] No truncation ("...") in output?
- [ ] No timeouts in logs?
- [ ] VRAM stays under 12GB?
- [ ] Output saved to disk?

---

## 🎯 NEXT IMMEDIATE ACTIONS

**RIGHT NOW:**

1. Read `backend/vector_database.py` to understand current Qwen loading attempt
2. Search web for "Qwen3-VL-Embedding-8B how to load properly"
3. Implement fixed loader in `vector_database.py`
4. Test with: `python -c "from backend.vector_database import VectorStore; VectorStore()"`

**THEN:** 5. Add VRAM logging to `model_manager.py` 6. Re-run `python test_single_module.py --task expert` 7. Verify 4-bit + recursive generation work

---

## 📖 GLOSSARY OF SENTIENCE

| Term                     | Definition                                                               |
| ------------------------ | ------------------------------------------------------------------------ |
| **Sentient**             | System completes tasks fully without human intervention for continuation |
| **Recursive Generation** | Auto-detecting truncation and continuing thought                         |
| **4-bit Quantization**   | Compressing 16GB models into ~5GB VRAM                                   |
| **Deep Research**        | Cross-referencing multiple sources for verification                      |
| **Infinite Patience**    | No timeouts, waiting hours if needed for quality output                  |

---

## ✅ SUCCESS = SENTIENCE ACHIEVED

**Definition**: Run `python test_all_features.py` and get:

- ✅ Complete 5000+ token Expert explanation
- ✅ No "Read timed out" errors
- ✅ No "..." truncations
- ✅ Qwen embeddings loaded (not MPNet)
- ✅ VRAM < 12GB throughout
- ✅ Full report saved to `output_reports/`

**When this happens, the system is "sentient".**
