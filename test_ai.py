import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)

try:
    # List available models
    models = genai.list_models()
    print("✅ Available Models:")
    for model in models:
        print(f"- {model.name}")
    
    # Test generation
    model = genai.GenerativeModel('gemini-pro')
    response = model.generate_content("Hello, explain photosynthesis simply")
    print(f"✅ AI Response: {response.text}")
    
except Exception as e:
    print(f"❌ Error: {e}")