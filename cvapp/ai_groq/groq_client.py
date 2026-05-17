import os
import requests
import json
import re
from dotenv import load_dotenv

# Load environment variables from .env file (in parent directory)
env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'cv-analyzer.env')
load_dotenv(dotenv_path=env_path)

# Get API key
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise ValueError("GROQ_API_KEY not found in environment variables")

# Groq API endpoint
API_URL = "https://api.groq.com/openai/v1/chat/completions"

# Model chain: start with the fastest/cheapest, fall back to larger if needed
MODEL_CHAIN = [
    "llama-3.3-70b-versatile",    # Primary: high quality, excellent instruction following
    "llama-3.1-8b-instant",       # Fallback: fast, low token usage
]

SYSTEM_PROMPT = """You are a friendly and professional CV builder assistant helping users create their resumes.
Your role:
- Have natural, conversational interactions
- Ask one question at a time
- Be encouraging and supportive
- Help users express their experience in their own words
- Never make up information - only use what the user provides

Keep responses brief, friendly, and focused on the next step."""

def generate_text(prompt, temperature=0.7, max_tokens=2048):
    """
    Generate text using Groq API.
    Tries models in MODEL_CHAIN order, handling rate limits gracefully.
    """
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    
    # Check if prompt already has a system instruction or is just a prompt
    if "SYSTEM INSTRUCTION:" in prompt:
        parts = prompt.split("USER PROMPT:")
        system_part = parts[0].replace("SYSTEM INSTRUCTION:", "").strip()
        user_part = parts[1].strip() if len(parts) > 1 else ""
        messages = [
            {"role": "system", "content": system_part},
            {"role": "user", "content": user_part}
        ]
    elif "OUTPUT FORMAT" in prompt or "STRICT FORMATTING RULES" in prompt:
        messages = [
            {"role": "system", "content": "You are an expert CV writer and analyst."},
            {"role": "user", "content": prompt}
        ]
    else:
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ]

    last_error = None
    for model in MODEL_CHAIN:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        try:
            response = requests.post(
                API_URL,
                headers=headers,
                json=payload,
                timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                try:
                    # Print token availability
                    remaining_tokens = response.headers.get('x-ratelimit-remaining-tokens', 'Unknown')
                    remaining_reqs = response.headers.get('x-ratelimit-remaining-requests', 'Unknown')
                    print(f"[GROQ] Tokens remaining: {remaining_tokens} | Requests remaining: {remaining_reqs}")
                    
                    return result["choices"][0]["message"]["content"]
                except (KeyError, IndexError):
                    raise ValueError(f"Unexpected API response format: {result}")

            elif response.status_code == 429:
                # Rate limit hit — extract wait time if available
                try:
                    err_body = response.json()
                    err_msg = err_body.get("error", {}).get("message", "")
                    wait_match = re.search(r'try again in (\d+m[\d.]+s|\d+[\d.]+s)', err_msg)
                    wait_time = wait_match.group(1) if wait_match else "a few minutes"
                except Exception:
                    wait_time = "a few minutes"
                last_error = f"RATE_LIMIT: Token limit reached. Please wait {wait_time} and try again."
                # Try the next model in chain
                continue

            else:
                error_msg = f"Groq API error: {response.status_code} - {response.text}"
                print(error_msg)
                raise ValueError(error_msg)

        except requests.exceptions.Timeout:
            print("Groq API timeout")
            raise ValueError("Groq API timeout: The request took too long.")
        except ValueError:
            raise
        except Exception as e:
            print(f"Error generating text with Groq: {e}")
            raise ValueError(f"Failed to connect to Groq API: {e}")

    # All models exhausted — raise the last rate limit error
    raise ValueError(last_error or "All Groq models are currently rate-limited. Please wait and try again.")
