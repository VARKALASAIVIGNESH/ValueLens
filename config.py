import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Groq API configuration
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

# Gemini API configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# MongoDB configuration
MONGODB_URI = os.getenv("MONGODB_URI")

# Check API keys
if GROQ_API_KEY:
    print("✅ GROQ_API_KEY found and loaded successfully")
else:
    print("⚠️ Warning: GROQ_API_KEY not found")

if GEMINI_API_KEY:
    print("✅ GEMINI_API_KEY found and loaded successfully")
else:
    print("⚠️ Warning: GEMINI_API_KEY not found")
