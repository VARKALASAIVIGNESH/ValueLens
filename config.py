import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Groq API configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

if not GROQ_API_KEY:
    print("⚠️  Warning: GROQ_API_KEY not found in environment variables")
    print("   To use AI features, please set your GROQ_API_KEY:")
    print("   1. Get your API key from: https://console.groq.com/")
    print("   2. Create a .env file in the project root")
    print("   3. Add: GROQ_API_KEY=your_actual_api_key_here")
    print("   4. Restart the application")
else:
    print("✅ GROQ_API_KEY found and loaded successfully")
