import asyncio
import ollama

async def test_glm_flash():
    print("🧪 Testing glm-4.7-flash:latest in isolation...")
    model_id = "glm-4.7-flash:latest"
    
    try:
        ollama.show(model_id)
        print(f"✅ Model {model_id} found.")
    except Exception:
        print(f"❌ Model {model_id} not found.")
        return

    prompt = "Explain strictly in 2 sentences why the latest NVIDIA NIM models are revolutionary for the research paper explainer project."

    print(f"🛰️ Sending request to {model_id}...")
    try:
        response = ollama.chat(
            model=model_id,
            messages=[{'role': 'user', 'content': prompt}],
            options={'temperature': 0.1}
        )
        print("\n--- GLM-FLASH OUTPUT ---")
        print(response['message']['content'])
        print("--------------------\n")
        print("✅ GLM-Flash responded successfully.")
    except Exception as e:
        print(f"\n❌ GLM-FLASH CRASHED: {e}")

if __name__ == "__main__":
    asyncio.run(test_glm_flash())
