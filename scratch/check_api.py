import os
import requests
from dotenv import load_dotenv

# Load env
env_path = 'cv-analyzer.env'
load_dotenv(dotenv_path=env_path)

api_key = os.getenv("GROQ_API_KEY")
print(f"API Key present: {bool(api_key)}")

if api_key:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": "llama-3.1-8b-instant",
        "messages": [{"role": "user", "content": "Say hello!"}],
        "max_tokens": 10
    }
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        print(f"Status Code: {response.status_code}")
        if response.status_code == 200:
            print("API Response: Success!")
            print(response.json()['choices'][0]['message']['content'])
        else:
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"Connection Error: {e}")
