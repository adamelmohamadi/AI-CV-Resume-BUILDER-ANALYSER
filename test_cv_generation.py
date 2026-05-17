import os
import sys
import django

# Set up Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cv_project.settings")
django.setup()

from cvapp.views import generate_professional_cv, _build_professional_prompt, parse_cv_response_optimized
from cvapp.ai_groq.groq_client import generate_text

def test():
    cv_data = {
        'name': 'John Doe',
        'email': 'john@example.com',
        'phone': '123-456-7890',
        'experience': 'Worked at Google for 5 years as a Senior Software Engineer. Led a team of 10. Decreased latency by 20%.',
        'skills': 'Python, Django, React, AWS, Docker',
        'education': 'BSc Computer Science, MIT'
    }
    
    print("--- Testing Prompt Generation ---")
    prompt = _build_professional_prompt(cv_data)
    print(prompt)
    
    print("\n--- Calling Groq API ---")
    try:
        response = generate_text(prompt)
        print(f"RAW Groq坐下 RESPONSE:\n{response}\n")
    except Exception as e:
        print(f"API Error: {e}")
        return
        
    print("\n--- Testing Parsing ---")
    try:
        parsed = parse_cv_response_optimized(response, cv_data)
        print(f"PARSED RESULT:\n{parsed}")
        if parsed.get('raw_content') == response and "dedicated professional" in parsed.get('summary', ''):
            print("WARNING: Parsed result hit the fallback!")
    except Exception as e:
        print(f"Parsing Error: {e}")

if __name__ == "__main__":
    test()
