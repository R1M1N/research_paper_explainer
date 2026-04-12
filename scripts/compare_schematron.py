import os
import time
import json
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig

# Sample messy HTML from a research paper
SAMPLE_INPUT = """
<div class="header">
    <h1 class="title">Deep Residual Learning for Image Recognition</h1>
    <div class="authors">
        <span class="author">Kaiming He</span>, 
        <span class="author">Xiangyu Zhang</span>, 
        <span class="author">Shaoqing Ren</span>, 
        <span class="author">Jian Sun</span>
    </div>
    <div class="metadata">
        <span>Published in: IEEE Conference on Computer Vision and Pattern Recognition (CVPR) 2016</span>
        <span>DOI: 10.1109/CVPR.2016.90</span>
    </div>
</div>
<div class="abstract">
    <h2>Abstract</h2>
    <p>Deeper neural networks are more difficult to train. We present a residual learning framework to ease the training of networks that are substantially deeper than those used previously. We explicitly reformulate the layers as learning residual functions with reference to the layer inputs, instead of learning unreferenced functions. We provide comprehensive empirical evidence showing that these residual networks are easier to optimize, and can gain accuracy from considerably increased depth.</p>
</div>
<div class="keywords">
    <strong>Keywords:</strong> Image recognition, deep learning, residual learning, neural networks
</div>
"""

PROMPT_TEMPLATE = """Extract the following fields from the HTML text provided below and return them in valid JSON format:
Fields: Title, Authors (list), Abstract, Year, DOI, Keywords (list).

HTML TEXT:
{input_text}

JSON OUTPUT:
"""

def load_model(model_id):
    print(f"\n📦 Loading model: {model_id}...")
    start_time = time.time()
    
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
    )
    
    tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        device_map="auto",
        quantization_config=bnb_config,
        trust_remote_code=True,
        torch_dtype=torch.float16
    )
    
    load_time = time.time() - start_time
    print(f"✅ Loaded in {load_time:.2f}s")
    return model, tokenizer

def run_inference(model, tokenizer, input_text):
    prompt = PROMPT_TEMPLATE.format(input_text=input_text)
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    
    print("🚀 Generating...")
    start_time = time.time()
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=512,
            temperature=0.1,
            do_sample=True
        )
    generate_time = time.time() - start_time
    
    response = tokenizer.decode(outputs[0][inputs['input_ids'].shape[1]:], skip_special_tokens=True)
    return response, generate_time

def main():
    models = [
        "inference-net/Schematron-3B",
        "inference-net/Schematron-8B"
    ]
    
    results = {}
    
    for model_id in models:
        try:
            model, tokenizer = load_model(model_id)
            response, gen_time = run_inference(model, tokenizer, SAMPLE_INPUT)
            
            # Clean up JSON if there's trailing junk
            json_text = response.strip()
            if "```json" in json_text:
                json_text = json_text.split("```json")[-1].split("```")[0].strip()
            
            results[model_id] = {
                "response": json_text,
                "time": gen_time,
                "vram": f"{torch.cuda.max_memory_allocated() / 1e9:.2f} GB"
            }
            
            print(f"\n--- {model_id} Result ---")
            print(json_text)
            print(f"Time: {gen_time:.2f}s")
            
            # Unload to free memory for the next model
            del model
            del tokenizer
            torch.cuda.empty_cache()
            time.sleep(2)
            
        except Exception as e:
            print(f"❌ Error with {model_id}: {e}")

    print("\n" + "="*50)
    print("🏆 COMPARISON SUMMARY")
    print("="*50)
    for model_id, data in results.items():
        print(f"\nModel: {model_id}")
        print(f"Latency: {data['time']:.2f}s")
        print(f"VRAM Peak: {data['vram']}")
        try:
            # Check if valid JSON
            json.loads(data['response'])
            print("Status: ✅ Valid JSON")
        except:
            print("Status: ❌ Invalid JSON")

if __name__ == "__main__":
    main()
