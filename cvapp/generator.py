"""
CV Generator module using Groq AI
Provides AI-powered CV improvement suggestions
"""
from .ai_groq import generate_text

def generate_cv_feedback(cv_components, score):
    """
    Generate comprehensive AI feedback on a CV based on its components and score.
    
    Args:
        cv_components (dict): Parsed CV components including skills, experience, education, etc.
        score (float): The calculated CV score (0-100)
        
    Returns:
        str: Detailed AI-generated feedback on the CV quality and suggestions for improvement
    """
    # Build context about the score level
    if score >= 80:
        quality_level = "very strong"
        emphasis = "Your CV demonstrates excellent content and structure."
    elif score >= 60:
        quality_level = "good"
        emphasis = "Your CV shows solid fundamentals and good content organization."
    elif score >= 40:
        quality_level = "fair"
        emphasis = "Your CV has potential but needs targeted improvements."
    else:
        quality_level = "needs significant improvement"
        emphasis = "Your CV would benefit from substantial enhancements."
    
    prompt = f"""You are an expert career coach and CV specialist. Analyze the following CV and provide comprehensive, actionable feedback.

CV Score: {score:.1f}/100 ({quality_level})

CV CONTENT:
Name: {cv_components.get('name', 'N/A')}
Email: {cv_components.get('email', 'N/A')}

Skills:
{cv_components.get('skills', 'No skills provided')[:500]}

Experience:
{cv_components.get('experience', 'No experience provided')[:500]}

Education:
{cv_components.get('education', 'No education provided')[:500]}

Languages: {cv_components.get('languages', 'Not provided')}
Interests: {cv_components.get('interests', 'Not provided')}

---

Please provide constructive feedback in the following format:

OVERALL ASSESSMENT
{emphasis} Analyze the CV's overall quality and professionalism.

STRENGTHS
List 2-3 specific strengths of this CV (what's working well).

AREAS FOR IMPROVEMENT
Identify 2-3 key areas that need enhancement.

SPECIFIC RECOMMENDATIONS
Provide 3-4 actionable suggestions to improve each major section:
- Summary/objective section: [suggestions]
- Skills section: [suggestions]
- Experience section: [suggestions]
- Education section: [suggestions]
- General improvements: [suggestions]

KEY ACTION ITEMS
List the top 3 priority changes to make the biggest impact on CV quality.

Keep the feedback professional, specific, and motivating. Focus on practical improvements that can be implemented immediately."""

    try:
        feedback = generate_text(prompt, temperature=0.2, max_tokens=1500)
        return feedback if feedback else "Unable to generate AI feedback at this time."
    except Exception as e:
        return f"AI feedback unavailable: {str(e)}"

def generate_cv_improvements(cv_data):
    """
    Generate personalized CV improvement suggestions using LLM
    
    Args:
        cv_data (dict): CV information containing skills, experience, education, etc.
        
    Returns:
        str: AI-generated improvement suggestions
    """
    prompt = f"""
    As an expert career counselor, analyze this CV and provide specific, actionable improvement suggestions.
    
    CV Information:
    - Name: {cv_data.get('name', 'N/A')}
    - Skills: {cv_data.get('skills', 'N/A')}
    - Experience: {cv_data.get('experience', 'N/A')}
    - Education: {cv_data.get('education', 'N/A')}
    
    Please provide:
    1. Strengths of this CV
    2. Areas for improvement
    3. Specific suggestions to enhance each section
    4. Keywords to include for better ATS compatibility
    5. Overall recommendations
    
    Keep the response professional and concise.
    """
    
    response = generate_text(prompt)
    
    if response:
        return response
    else:
        return "Unable to generate suggestions at this time. Please ensure Groq API is configured."

def generate_cv_tips():
    """
    Generate general CV writing tips using LLM
    
    Returns:
        str: General CV tips and best practices
    """
    prompt = """
    Provide comprehensive tips for writing an effective CV/resume.
    Cover the following areas:
    1. Structure and formatting
    2. Content optimization
    3. Keywords for ATS
    4. Common mistakes to avoid
    5. Tailoring for specific jobs
    
    Make it practical and actionable.
    """
    
    response = generate_text(prompt)
    
    if response:
        return response
    else:
        return "Unable to generate tips at this time. Please ensure Groq API is configured."