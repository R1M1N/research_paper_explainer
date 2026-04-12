import asyncio
import ollama

async def test_qwen_coder():
    print("🧪 Testing qwen3-coder:30b in isolation...")
    model_id = "qwen3-coder:30b"
    
    try:
        ollama.show(model_id)
        print(f"✅ Model {model_id} found.")
    except Exception:
        print(f"❌ Model {model_id} not found.")
        return

    prompt = "Write a high-performance Python search function for ArXiv that handles rate limits and returns title, authors, and summary."

    print(f"🛰️ Sending request to {model_id}...")
    try:
        response = ollama.chat(
            model=model_id,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.1}
        )
        print("\n--- QWEN-CODER OUTPUT ---")
        print(response['message']['content'])
        print("--------------------\n")
        print("✅ Qwen-Coder responded successfully.")
    except Exception as e:
        print(f"\n❌ QWEN-CODER CRASHED: {e}")

if __name__ == "__main__":
    asyncio.run(test_qwen_coder())
