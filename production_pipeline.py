import torch
import time
import os
import gc
import re
import json
import subprocess
import glob
from PIL import Image
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from transformers.cache_utils import DynamicCache
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np

# --- 1. THE MONKEY PATCH ---
if not hasattr(DynamicCache, "seen_tokens"):
    DynamicCache.seen_tokens = property(lambda self: self.get_seq_length())

os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

# --- Configuration ---
MODEL_NAME = "openbmb/MiniCPM-o-4_5"
EMBED_MODEL = "all-MiniLM-L6-v2"
PDF_DIR = "data/downloads/"
OUTPUT_ROOT = "data/processed_papers/"
os.makedirs(OUTPUT_ROOT, exist_ok=True)

PDFS = [
    "1706.03762v7.pdf", 
    "2509.11552v3.pdf", 
    "2602.02474v1.pdf"
]

BODY_PROMPT = """Analyze this research paper page.
1. **Transcription**: Transcribe all text accurately, preserving headings and layout.
2. **Equations**: Convert all mathematical formulas into LaTeX format.
3. **Graphics**: Describe any diagrams, tables, or plots in detail.
4. **Citations**: Preserve all citations (e.g., [1], [Zhong et al.]) in the text.
Output in clean Markdown.
"""

def cleanup():
    gc.collect()
    torch.cuda.empty_cache()
    if torch.cuda.is_available():
        torch.cuda.ipc_collect()
    time.sleep(2)

def load_vlm():
    print(f"🚀 Initializing {MODEL_NAME} (VLM)...")
    bnb_config = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.float16,
        bnb_4bit_quant_type="nf4",
        bnb_4bit_use_double_quant=True,
        llm_int8_skip_modules=["resampler", "vpm", "tts"]
    )
    model = AutoModelForCausalLM.from_pretrained(
        MODEL_NAME,
        trust_remote_code=True,
        torch_dtype=torch.float16,
        quantization_config=bnb_config,
        device_map="auto",
        low_cpu_mem_usage=True
    )
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME, trust_remote_code=True)
    model.eval()
    return model, tokenizer

def extract_all_pages(pdf_path, paper_dir):
    print(f"📄 Extracting pages for {os.path.basename(pdf_path)}...")
    img_dir = os.path.join(paper_dir, "images")
    os.makedirs(img_dir, exist_ok=True)
    
    cmd = ['pdftoppm', '-png', '-r', '350', pdf_path, os.path.join(img_dir, "page")]
    subprocess.run(cmd, check=True)
    return sorted(glob.glob(os.path.join(img_dir, "*.png")))

def parse_pdf(pdf_name, model, tokenizer):
    paper_id = pdf_name.replace(".pdf", "")
    paper_dir = os.path.join(OUTPUT_ROOT, paper_id)
    os.makedirs(paper_dir, exist_ok=True)
    
    pdf_path = os.path.join(PDF_DIR, pdf_name)
    
    img_dir = os.path.join(paper_dir, "images")
    if not os.path.exists(os.path.join(img_dir, "page-1.png")):
        pages = extract_all_pages(pdf_path, paper_dir)
    else:
        pages = sorted(glob.glob(os.path.join(img_dir, "*.png")))
    
    full_markdown = ""
    md_path = os.path.join(paper_dir, "full_text.md")
    
    if os.path.exists(md_path):
        print(f"✅ Full Markdown for {paper_id} already exists. Skipping VLM.")
        with open(md_path, "r") as f:
            return f.read(), paper_dir

    print(f"⚡ VLM Parsing {len(pages)} pages for {paper_id}...")
    for i, img_path in enumerate(pages):
        print(f"   -> Processing Page {i+1}...")
        image = Image.open(img_path).convert("RGB")
        msgs = [{'role': 'user', 'content': [image, BODY_PROMPT]}]
        
        with torch.inference_mode():
            res = model.chat(image=None, msgs=msgs, tokenizer=tokenizer, 
                             max_new_tokens=4096, sampling=True, temperature=0.2)
        if isinstance(res, tuple): res = res[0]
        
        full_markdown += f"\n\n<!-- PAGE {i+1} -->\n" + res
        
    with open(md_path, "w") as f:
        f.write(full_markdown)
    
    return full_markdown, paper_dir

def hichunk_logic(text):
    print("🧠 Applying HiChunk logic...")
    sections = re.split(r'\n(#{1,3}\s+.*)', text)
    chunks = []
    
    current_section = "Title/Abstract"
    for part in sections:
        if part.strip().startswith("#"):
            current_section = part.strip()
        else:
            paragraphs = [p.strip() for p in part.split("\n\n") if len(p.strip()) > 50]
            for i, p in enumerate(paragraphs):
                chunks.append({
                    "metadata": {"section": current_section, "chunk_id": i},
                    "content": f"{current_section}\n\n{p}"
                })
    return chunks

def embed_and_index(paper_id, chunks):
    print(f"🔏 Embedding {len(chunks)} chunks for {paper_id}...")
    embed_model = SentenceTransformer(EMBED_MODEL)
    texts = [c['content'] for c in chunks]
    embeddings = embed_model.encode(texts)
    
    dimension = embeddings.shape[1]
    index = faiss.IndexFlatL2(dimension)
    index.add(embeddings.astype('float32'))
    
    index_path = os.path.join(OUTPUT_ROOT, paper_id, "index.faiss")
    faiss.write_index(index, index_path)
    
    with open(os.path.join(OUTPUT_ROOT, paper_id, "chunks.json"), "w") as f:
        json.dump(chunks, f, indent=4)
    
    print(f"✅ Indexing complete for {paper_id}")

if __name__ == "__main__":
    vlm_model, vlm_tokenizer = load_vlm()
    
    for pdf in PDFS:
        try:
            markdown_text, paper_dir = parse_pdf(pdf, vlm_model, vlm_tokenizer)
            chunks = hichunk_logic(markdown_text)
            embed_and_index(pdf.replace(".pdf", ""), chunks)
            cleanup()
        except Exception as e:
            print(f"❌ Error processing {pdf}: {e}")
            cleanup()
