import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from cvapp.ai_groq import generate_text

def test_groq_basic():
    """Test basic Groq connectivity"""
    try:
        # Test simple generation
        response = generate_text("Say 'Hello World' and nothing else.")
        if response and "Hello World" in response:
            print("[SUCCESS] Groq API is accessible")
            print(f"Response: '{response.strip()}'")
            return True
        else:
            print(f"[FAILURE] Groq API returned unexpected response: {response}")
            return False
    except Exception as e:
        print(f"[ERROR] Cannot connect to Groq: {e}")
        return False

def test_cv_generation():
    """Test CV generation with sample data"""
    print("\nTesting CV generation...")

    cv_data = {
        'name': 'John Doe',
        'email': 'john@example.com',
        'phone': '123-456-7890',
        'skills': 'Python, Django, JavaScript',
        'experience': '2 years as web developer',
        'education': 'Bachelor in Computer Science'
    }

    prompt = f"""
    You are a professional CV writer. Create a professional CV from the following information.

    PERSONAL INFORMATION:
    Name: {cv_data['name']}
    Email: {cv_data['email']}
    Phone: {cv_data.get('phone', '')}

    SKILLS: {cv_data['skills']}
    EXPERIENCE: {cv_data['experience']}
    EDUCATION: {cv_data['education']}

    FORMAT YOUR RESPONSE EXACTLY LIKE THIS:

    PROFESSIONAL SUMMARY:
    [Write 2-3 sentences about the person's professional background and key strengths]

    SKILLS:
    [List and organize the skills into categories like Technical Skills, Soft Skills, etc.]

    PROFESSIONAL EXPERIENCE:
    [Format work experience with job titles, companies, dates, and bullet points of achievements]

    EDUCATION:
    [List educational background with degrees, institutions, and dates]

    Make it professional, use action verbs, and quantify achievements where possible.
    """

    try:
        response = generate_text(prompt)
        
        if response:
            content = response.strip()
            print("[SUCCESS] CV generation successful!")
            print(f"Response length: {len(content)} characters")
            print(f"First 200 chars: {content[:200]}...")

            # Test extraction
            def extract_section(content, section_name):
                """Extract a section from the LLM response"""
                if not content or content == "None":
                    return ""

                try:
                    # Convert to uppercase for case-insensitive matching
                    content_upper = content.upper()
                    section_upper = section_name.upper()

                    # Find the start of the section
                    start_idx = content_upper.find(section_upper)
                    if start_idx == -1:
                        return ""

                    # Find the start of the next section
                    next_sections = ['PROFESSIONAL SUMMARY', 'SKILLS', 'PROFESSIONAL EXPERIENCE', 'EDUCATION']
                    next_indices = []
                    for next_section in next_sections:
                        if next_section.upper() != section_upper:
                            idx = content_upper.find(next_section.upper(), start_idx + len(section_upper))
                            if idx != -1:
                                next_indices.append(idx)

                    # Get the end index (start of next section or end of content)
                    end_idx = min(next_indices) if next_indices else len(content)

                    # Extract the section content
                    section_content = content[start_idx:end_idx].strip()

                    # Remove the section header line
                    lines = section_content.split('\n')
                    if lines and section_upper in lines[0].upper():
                        lines = lines[1:]

                    # Clean up the content
                    result = '\n'.join(line for line in lines if line.strip())
                    return result.strip()

                except Exception as e:
                    print(f"Error extracting section {section_name}: {e}")
                    return ""

            summary = extract_section(content, 'PROFESSIONAL SUMMARY')
            skills = extract_section(content, 'SKILLS')
            experience = extract_section(content, 'PROFESSIONAL EXPERIENCE')
            education = extract_section(content, 'EDUCATION')

            print(f"\nExtracted sections:")
            print(f"Summary: {len(summary)} chars")
            print(f"Skills: {len(skills)} chars")
            print(f"Experience: {len(experience)} chars")
            print(f"Education: {len(education)} chars")

            return True
        else:
            print("[FAILURE] CV generation failed - no response")
            return False
    except Exception as e:
        print(f"[ERROR] CV generation error: {e}")
        return False

if __name__ == "__main__":
    print("Testing Groq connectivity...")
    if test_groq_basic():
        print("\nTesting CV generation...")
        test_cv_generation()
    else:
        print("Groq is not accessible. Please check your API key and internet connection.")