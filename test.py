import os
from dotenv import load_dotenv
from groq import Groq

# Load the .env file
load_dotenv()
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    print("❌ GROQ_API_KEY not found in .env")
else:
    client = Groq(api_key=api_key)

    try:
        response = client.chat.completions.create(
            model="llama3-8b-8192",
            messages=[{"role": "user", "content": "Say hello!"}]
        )
        print("✅ API key is valid. Response:")
        print(response.choices[0].message.content)
    except Exception as e:
        print(f"❌ API call failed: {e}")
