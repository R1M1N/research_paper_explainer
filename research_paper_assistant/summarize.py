# phase1_summarize.py

import torch
from transformers import Qwen3VLForConditionalGeneration, AutoProcessor
import fitz  # PyMuPDF for PDF text extraction
import argparse
import os
import sys

# --- Paste the full, corrected AbliteratedQwen3VLWrapper class here ---
# (This is the class from your apply_and_test_abliteration.py file)
# Ensure this class definition is complete and correct as per our previous debugging.
class AbliteratedQwen3VLWrapper:
    def __init__(self, model_name, refusal_directions_path=None, ablation_strength=1.0):
        print(f"Loading base model: {model_name}")
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            model_name,
            dtype=torch.bfloat16,
            device_map="auto",
            trust_remote_code=True
        )
        self.processor = AutoProcessor.from_pretrained(model_name)
        self.device = next(self.model.parameters()).device # Ensure self.device is set

        self.ablation_strength = ablation_strength
        self.hooks = []
        self.refusal_directions = None
        self.text_decoder_layers = None
        self.num_text_layers = 0

        if refusal_directions_path:
            print(f"Loading refusal directions from: {refusal_directions_path}")
            try:
                self.refusal_directions = torch.load(refusal_directions_path, map_location=self.device)
                # Ensure refusal directions are on correct device and dtype
                self.refusal_directions = {k: v.to(self.device) for k, v in self.refusal_directions.items()}
                self.text_decoder_layers = self.model.model.language_model.layers
                self.num_text_layers = len(self.text_decoder_layers)
                print(f"Identified {self.num_text_layers} text decoder layers for abliteration hook application.")
            except FileNotFoundError:
                print(f"Warning: Refusal directions file not found at {refusal_directions_path}. Running without abliteration.")
                self.refusal_directions = None
        else:
            print("No refusal directions provided. Running original model behavior.")


    def _create_abliteration_hook(self, layer_name, refusal_dir_tensor):
        def hook(module, input, output):
            cache = None
            if isinstance(output, tuple):
                hidden_states = output[0]
                if len(output) > 1: # If there's more than just hidden_states in the tuple
                    cache = output[1:] # Preserve the rest (e.g., key-value cache)
            else: # If output is just a tensor (hidden_states)
                hidden_states = output
            
            if self.refusal_directions is not None and layer_name in self.refusal_directions:
                refusal_dir = refusal_dir_tensor.view(1, 1, -1).to(hidden_states.device)
                projection = (hidden_states * refusal_dir).sum(dim=-1, keepdim=True)
                abliterated_states = hidden_states - (self.ablation_strength * projection * refusal_dir)
                hidden_states = abliterated_states # Use modified states for further processing or return
            
            if cache is not None:
                # Return a tuple with modified states and original cache
                return (hidden_states,) + cache 
            else:
                # Return just the modified states
                return hidden_states
        return hook

    def apply_abliteration_hooks(self):
        if self.hooks: self.remove_hooks()
        
        applied_hooks_count = 0
        if self.refusal_directions:
            for layer_name, refusal_dir_tensor in self.refusal_directions.items():
                layer_idx = int(layer_name.split('_')[1])
                
                if 0 <= layer_idx < self.num_text_layers:
                    layer_module = self.text_decoder_layers[layer_idx]
                    hook = layer_module.register_forward_hook(
                        self._create_abliteration_hook(layer_name, refusal_dir_tensor)
                    )
                    self.hooks.append(hook)
                    applied_hooks_count += 1
                else:
                    print(f"Warning: Layer index {layer_idx} from refusal directions is out of bounds for {self.num_text_layers} layers.")
            print(f"Applied {applied_hooks_count} abliteration hooks.")
        else:
            print("No refusal directions to apply hooks for.")


    def remove_hooks(self):
        for hook in self.hooks:
            hook.remove()
        self.hooks = []
        # print("Removed all abliteration hooks.") # Optional print

    def generate_response(self, prompt_text, image_path=None, max_new_tokens=1024): # Increased default tokens
        # This VLM wrapper can handle images, but for summarization, we primarily use text.
        messages = [{"role": "user", "content": []}]
        
        # For this summarization task, we are not using images.
        # If image_path is provided, it would be handled here, but we'll assume text-only for now.
        messages[0]["content"].append({"type": "text", "text": prompt_text})

        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        
        # The processor needs to handle images if present
        inputs = self.processor(
            text=[text], 
            images=None, # Explicitly None for text-only
            return_tensors="pt"
        ).to(self.device)
        
        with torch.no_grad():
            output_ids = self.model.generate(**inputs, max_new_tokens=max_new_tokens, do_sample=True, temperature=0.7, top_p=0.9)
        
        response_text = self.processor.batch_decode(output_ids, skip_special_tokens=True)[0]
        assistant_reply = response_text.split("assistant\n")[-1].strip()
        return assistant_reply

    def __enter__(self):
        if self.refusal_directions: # Only apply if refusal directions are loaded
            self.apply_abliteration_hooks()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.refusal_directions: # Only remove if they were applied
            self.remove_hooks()

# --- End of AbliteratedQwen3VLWrapper class ---


def extract_text_from_pdf(pdf_path):
    """Extracts text content from a PDF file."""
    try:
        doc = fitz.open(pdf_path)
        text = ""
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            text += page.get_text()
        doc.close()
        return text
    except fitz.fitz.FileNotFoundError:
        print(f"Error: File not found at {pdf_path}")
        return None
    except Exception as e:
        print(f"An error occurred during PDF processing: {e}")
        return None

def create_summarization_prompt(paper_text):
    """Creates a prompt for the LLM to summarize a research paper."""
    # A more detailed prompt to guide the LLM
    prompt = f"""
You are "PaperPal", an AI research assistant. Your task is to break down complex academic papers into simple, human-like explanations.

Please read the following research paper text and provide a high-level summary.

Your summary should:
1.  **Identify the Core Research Question:** What is the main problem or question the paper addresses?
2.  **Explain the Motivation:** Why is this research important? What gap does it fill?
3.  **Outline the Methodology (Simplified):** Briefly describe the approach used by the researchers, avoiding overly technical jargon. If possible, use an analogy.
4.  **Highlight Key Findings:** What are the most important results or discoveries?
5.  **State the Main Conclusions & Implications:** What do these findings mean? What are the broader impacts or future directions suggested?

Present the summary in a clear, structured format using bullet points or numbered lists. Use plain, easy-to-understand language, as if you are explaining it to a bright undergraduate student or a colleague from a different field.

Do not just list sections of the paper; synthesize the information.

Paper Text:
---
{paper_text}
---
Summary:
"""
    return prompt

def main():
    parser = argparse.ArgumentParser(description="Phase 1: Research Paper Summarizer using Qwen3-VL-2B-Instruct.")
    parser.add_argument("pdf_path", type=str, help="Path to the PDF file of the research paper.")
    parser.add_argument("--model_name", type=str, default="Qwen/Qwen3-VL-2B-Instruct", help="Name of the Hugging Face model to use.")
    parser.add_argument("--refusal_directions_path", type=str, default="./refusal_directions_qwen3_vl_2b.pt", help="Path to the abliteration refusal directions .pt file. Set to empty string '' to use original model.")
    parser.add_argument("--ablation_strength", type=float, default=1.0, help="Abliteration strength (e.g., 0.5, 1.0, 1.5).")
    parser.add_argument("--max_new_tokens", type=int, default=2048, help="Maximum number of new tokens for the summary.")
    
    args = parser.parse_args()

    if not os.path.exists(args.pdf_path):
        print(f"Error: PDF file not found at {args.pdf_path}")
        sys.exit(1)

    print("="*80)
    print("PHASE 1: CORE TEXT EXTRACTION & INITIAL SUMMARIZATION")
    print("="*80)
    print(f"Processing PDF: {args.pdf_path}")
    print(f"Using Model: {args.model_name}")
    if args.refusal_directions_path and os.path.exists(args.refusal_directions_path):
        print(f"Using Abliteration (Strength: {args.ablation_strength}) from: {args.refusal_directions_path}")
        model_to_use = "Abliterated"
    elif args.refusal_directions_path and not os.path.exists(args.refusal_directions_path):
        print(f"Warning: Abliteration file specified but not found at {args.refusal_directions_path}. Using original model.")
        args.refusal_directions_path = None # Ensure it's None if not found
        model_to_use = "Original"
    else: # No refusal_directions_path provided
        print("Using Original Model (no abliteration).")
        args.refusal_directions_path = None
        model_to_use = "Original"
    print("-" * 80)

    # 1. Extract Text from PDF
    print("\nStep 1: Extracting text from PDF...")
    paper_text = extract_text_from_pdf(args.pdf_path)
    if paper_text is None:
        sys.exit(1)
    print(f"Successfully extracted {len(paper_text)} characters from the PDF.")

    # 2. Create Summarization Prompt
    print("\nStep 2: Preparing summarization prompt...")
    # For very long papers, we might need to truncate paper_text to fit model's context window.
    # Qwen3-VL-2B-Instruct has a context length of 32768 tokens.
    # A rough estimate: 1 token ~ 4 chars. So, ~131072 chars.
    # Let's be conservative and truncate if text is too long.
    # This is a simplification; proper tokenization and truncation is better.
    # For now, we'll just pass the text and hope the model handles it or errors out gracefully.
    # A more robust solution would involve token counting and chunking.
    prompt = create_summarization_prompt(paper_text)
    # print(f"Prompt length (chars): {len(prompt)}") # For debugging

    # 3. Initialize Model and Generate Summary
    print(f"\nStep 3: Loading {model_to_use} Model and generating summary...")
    refusal_path = args.refusal_directions_path if args.refusal_directions_path else None
    
    try:
        with AbliteratedQwen3VLWrapper(
            model_name=args.model_name, 
            refusal_directions_path=refusal_path, 
            ablation_strength=args.ablation_strength
        ) as paper_assistant:
            
            print("Model loaded. Generating summary (this may take a moment for long papers)...")
            summary = paper_assistant.generate_response(prompt_text=prompt, max_new_tokens=args.max_new_tokens)
            
            print("\n" + "="*80)
            print("GENERATED SUMMARY")
            print("="*80)
            print(summary)
            print("="*80)
            print("PHASE 1 COMPLETE.")
            print("="*80)

    except Exception as e:
        print(f"\nAn error occurred during model loading or generation: {e}")
        print("This could be due to CUDA out of memory if the paper is too large for the model's context window,")
        print("or an issue with the model files or refusal directions.")
        print("Consider using a smaller paper, or if this is a context length issue,")
        print("future phases will implement text chunking to handle long documents.")


if __name__ == "__main__":
    main()
