"""
Production AI Handler - Groq Primary for Scale
Groq has 10x the free quota - better for production
"""
import os
from dotenv import load_dotenv

load_dotenv()

# API Keys
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# Initialize clients
groq_client = None
gemini_client = None

# Try to initialize Groq FIRST (primary for production)
try:
    from groq import Groq
    if GROQ_API_KEY:
        groq_client = Groq(api_key=GROQ_API_KEY)
        print("✅ Groq Llama 3.3 70B initialized (Primary AI - Production)")
except ImportError:
    print("⚠️ groq package not installed")
except Exception as e:
    print(f"⚠️ Groq initialization failed: {e}")

# Gemini as backup (lower quota)
try:
    import google.generativeai as genai
    if GEMINI_API_KEY:
        genai.configure(api_key=GEMINI_API_KEY)
        gemini_client = genai.GenerativeModel('models/gemini-2.5-flash')
        print("✅ Gemini 2.5 Flash initialized (Backup AI)")
except ImportError:
    print("⚠️ google-generativeai not installed")
except Exception as e:
    print(f"⚠️ Gemini initialization failed: {e}")


def get_ai_response(prompt, temperature=0.3, max_tokens=500):
    """
    Production-ready with Groq as primary (10x better quota)
    """
    
    # Try Groq first (better free quota for production)
    if groq_client:
        try:
            response = groq_client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=[{"role": "user", "content": prompt}],
                temperature=temperature,
                max_tokens=max_tokens
            )
            ai_text = response.choices[0].message.content.strip()
            print(f"🤖 Response from: Groq Llama 3.3 70B")
            return ai_text
        except Exception as e:
            print(f"⚠️ Groq failed: {e}, falling back to Gemini...")
    
    # Fallback to Gemini
    if gemini_client:
        try:
            response = gemini_client.generate_content(
                prompt,
                generation_config=genai.GenerationConfig(
                    temperature=temperature,
                    max_output_tokens=max_tokens,
                )
            )
            print("🤖 Response from: Gemini 2.5 Flash")
            return response.text
        except Exception as e:
            error_msg = f"AI service temporarily unavailable: {str(e)}"
            print(f"⚠️ Gemini also failed: {e}")
            return error_msg
    
    return "AI service not configured. Please check API keys."


def get_ai_model_info():
    """Get information about current AI configuration"""
    info = {
        "primary": "Groq Llama 3.3 70B" if groq_client else "Not configured",
        "backup": "Gemini 2.5 Flash" if gemini_client else "Not configured",
        "status": "✅ Ready" if (groq_client or gemini_client) else "❌ Not configured"
    }
    return info
