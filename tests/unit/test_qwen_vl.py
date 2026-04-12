import asyncio
import io
import ollama
from PIL import Image

async def test_qwen_vl_thinking():
    print("🧪 Testing qwen3-vl:8b-thinking in isolation...")
    model_id = "qwen3-vl:8b-thinking"
    
    # Check if model exists
    try:
        ollama.show(model_id)
        print(f"✅ Model {model_id} found.")
    except Exception:
        print(f"❌ Model {model_id} not found. Please pull it first.")
        return

    # Create a dummy image
    img = Image.new('RGB', (1280, 800), color=(73, 109, 137))
    buffered = io.BytesIO()
    img.save(buffered, format="PNG")
    img_bytes = buffered.getvalue()

    system_prompt = "You are a helpful assistant that can see images. Describe what you see and suggest an action for a web browser."
    prompt = "Task: Go to google.com and search for NVIDIA. What should I click first?"

    print(f"🛰️ Sending request to {model_id}...")
    try:
        response = ollama.chat(
            model=model_id,
            messages=[
                {'role': 'system', 'content': system_prompt},
                {'role': 'user', 'content': prompt, 'images': [img_bytes]},
            ],
            options={'temperature': 0.1}
        )
        print("\n--- QWEN-VL OUTPUT ---")
        print(response['message']['content'])
        print("--------------------\n")
        print("✅ Qwen-VL responded successfully.")
    except Exception as e:
        print(f"\n❌ QWEN-VL CRASHED: {e}")

if __name__ == "__main__":
    asyncio.run(test_qwen_vl_thinking())
