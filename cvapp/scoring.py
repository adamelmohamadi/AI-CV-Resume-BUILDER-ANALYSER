"""
AI-based CV scoring module
Evaluates CV quality based on skills, experience, education, and keywords
"""
import re
from collections import Counter


# Technical skills database
TECHNICAL_SKILLS = {
    'python': 15, 'django': 12, 'javascript': 12, 'react': 12,
    'java': 12, 'c++': 12, 'sql': 12, 'postgresql': 10,
    'mysql': 10, 'mongodb': 10, 'aws': 13, 'docker': 13,
    'kubernetes': 14, 'git': 10, 'linux': 10, 'machine learning': 15,
    'ai': 15, 'tensorflow': 14, 'pytorch': 14, 'nlp': 14,
    'computer vision': 14, 'data science': 14, 'analytics': 12,
    'rest api': 11, 'graphql': 11, 'microservices': 12,
    'devops': 13, 'ci/cd': 12, 'agile': 10, 'scrum': 10
}

# Soft skills
SOFT_SKILLS = {
    'leadership': 10, 'communication': 8, 'teamwork': 8,
    'problem solving': 10, 'project management': 10,
    'negotiation': 8, 'collaboration': 8, 'critical thinking': 10
}

# Education keywords
EDUCATION_KEYWORDS = {
    'phd': 30, 'ph.d': 30, 'doctorate': 30, 'dr.': 25,
    'master': 20, 'msc': 20, 'mba': 20, 'm.sc': 20, 'm.a': 15,
    'bachelor': 15, 'bs': 15, 'ba': 15, 'bsc': 15, 'b.s': 15, 'b.a': 15, 'b.sc': 15,
    'diploma': 12, 'certificate': 10, 'certification': 10, 'certified': 10,
    'school': 8, 'college': 8, 'university': 10, 'institute': 10,
    'degree': 12, 'education': 5, 'academic': 5, 'graduated': 10, 'graduation': 10
}

# Experience multipliers
EXPERIENCE_KEYWORDS = {
    '10+': 25, '5-10': 20, '5 years': 18, '3 years': 12,
    'year': 5, 'senior': 12, 'lead': 12, 'principal': 15,
    'architect': 12, 'founder': 15, 'cto': 15, 'ceo': 12
}


def calculate_cv_score(skills, experience, education, name, email):
    """
    Calculate a comprehensive CV score (0-100) based on content analysis

    Args:
        skills: Skills text from CV
        experience: Experience text from CV
        education: Education text from CV
        name: Candidate name
        email: Candidate email

    Returns:
        tuple: (score, detailed_feedback_dict)
    """
    score = 0
    max_score = 0
    feedback_details = {}

    # 1. SKILLS EVALUATION (max 35 points)
    skills_score, skills_max, skills_feedback = evaluate_skills(skills)
    score += skills_score
    max_score += skills_max
    feedback_details['skills'] = {
        'score': skills_score,
        'max_score': skills_max,
        'feedback': skills_feedback
    }

    # 2. EXPERIENCE EVALUATION (max 30 points)
    experience_score, experience_max, experience_feedback = evaluate_experience(experience)
    score += experience_score
    max_score += experience_max
    feedback_details['experience'] = {
        'score': experience_score,
        'max_score': experience_max,
        'feedback': experience_feedback
    }

    # 3. EDUCATION EVALUATION (max 25 points)
    education_score, education_max, education_feedback = evaluate_education(education)
    score += education_score
    max_score += education_max
    feedback_details['education'] = {
        'score': education_score,
        'max_score': education_max,
        'feedback': education_feedback
    }

    # 4. PRESENTATION QUALITY (max 10 points)
    presentation_score, presentation_feedback = evaluate_presentation(name, email, skills, experience, education)
    score += presentation_score
    max_score += 10
    feedback_details['presentation'] = {
        'score': presentation_score,
        'max_score': 10,
        'feedback': presentation_feedback
    }

    # Normalize to 0-100 scale
    if max_score > 0:
        normalized_score = (score / max_score) * 100
    else:
        normalized_score = 0

    # Cap at 100
    final_score = min(normalized_score, 100.0)

    return final_score, feedback_details


def evaluate_skills(skills_text):
    """Score based on technical and soft skills presence"""
    score = 0
    max_score = 35
    text_lower = skills_text.lower()
    found_skills = []
    feedback_parts = []

    # Count technical skills
    technical_found = []
    for skill, points in TECHNICAL_SKILLS.items():
        if skill in text_lower:
            technical_found.append((skill, points))

    # Count soft skills
    soft_found = []
    for skill, points in SOFT_SKILLS.items():
        if skill in text_lower:
            soft_found.append((skill, points))

    found_skills = technical_found + soft_found

    # Score: unique skills with diminishing returns
    if found_skills:
        found_skills.sort(key=lambda x: x[1], reverse=True)
        # Top 3 skills get their full points, others get 50%
        score = sum(points for _, points in found_skills[:3])
        if len(found_skills) > 3:
            score += sum(points * 0.5 for _, points in found_skills[3:])
        score = min(score, max_score)  # Cap at max_score

        # Generate feedback
        top_skills = [skill for skill, _ in found_skills[:3]]
        feedback_parts.append(f"Found {len(found_skills)} relevant skills including {', '.join(top_skills[:2])}")
        if len(found_skills) > 3:
            feedback_parts.append(f"Additional skills recognized with reduced weight")
    else:
        feedback_parts.append("No technical or soft skills identified")

    feedback = ". ".join(feedback_parts)
    return score, max_score, feedback


def evaluate_experience(experience_text):
    """Score based on years of experience and seniority keywords"""
    score = 0
    max_score = 30
    text_lower = experience_text.lower()
    feedback_parts = []

    # Look for experience markers
    experience_points = []
    found_keywords = []
    for exp_keyword, points in EXPERIENCE_KEYWORDS.items():
        if exp_keyword in text_lower:
            experience_points.append(points)
            found_keywords.append(exp_keyword)

    if experience_points:
        # Take the highest experience indicator found
        score = max(experience_points)
        score = min(score, max_score)
        highest_keyword = found_keywords[experience_points.index(max(experience_points))]
        feedback_parts.append(f"Experience level detected: {highest_keyword}")
    else:
        # Detect numeric experience values like "8 years", "10+ years", or written numbers
        years_match = re.search(r'\b(\d{1,2})\+?\s*years?\b', text_lower)
        spelled_match = re.search(r'\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\s+years?\b', text_lower)
        if years_match:
            years = int(years_match.group(1))
            if years >= 10:
                score = 25
            elif years >= 5:
                score = 20
            elif years >= 3:
                score = 12
            else:
                score = 7
            feedback_parts.append(f"Experience duration detected: {years} years")
        elif spelled_match:
            word_to_number = {
                'one': 1, 'two': 2, 'three': 3, 'four': 4,
                'five': 5, 'six': 6, 'seven': 7, 'eight': 8,
                'nine': 9, 'ten': 10, 'eleven': 11, 'twelve': 12
            }
            years = word_to_number.get(spelled_match.group(1), 0)
            if years >= 10:
                score = 25
            elif years >= 5:
                score = 20
            elif years >= 3:
                score = 12
            else:
                score = 7
            feedback_parts.append(f"Experience duration detected: {years} years")
        else:
            # If no clear experience markers, check for word count as proxy
            word_count = len(experience_text.split())
            if word_count > 50:
                score = 15
                feedback_parts.append("Experience section has substantial content")
            elif word_count > 20:
                score = 10
                feedback_parts.append("Experience section has moderate detail")
            else:
                score = 5
                feedback_parts.append("Experience section needs more detail")

    feedback = ". ".join(feedback_parts)
    return min(score, max_score), max_score, feedback


def evaluate_education(education_text):
    """Score based on education level and relevance"""
    score = 0
    max_score = 25
    text_lower = education_text.lower()
    feedback_parts = []

    # Look for education qualifications
    found_qualifications = []
    for edu_keyword, points in EDUCATION_KEYWORDS.items():
        if edu_keyword in text_lower:
            found_qualifications.append((edu_keyword, points))

    # Recognize common degree abbreviations and additional qualifications
    for abbreviation, points in {
        'bsc': 15, 'msc': 20, 'mba': 20, 'phd': 30, 'ph.d': 30, 'doctorate': 30,
        'engineering': 15, 'b.s.': 15, 'm.s.': 20, 'b.a.': 15, 'm.a.': 15,
        'b.tech': 15, 'm.tech': 20, 'llm': 20, 'ca': 12, 'cpa': 12,
        'associate': 10, 'honors': 8, 'hons': 8
    }.items():
        if abbreviation in text_lower and not any(abbr == abbreviation for abbr, _ in found_qualifications):
            found_qualifications.append((abbreviation, points))

    if found_qualifications:
        # Take the highest qualification found
        highest_qual = max(found_qualifications, key=lambda x: x[1])
        score = highest_qual[1]
        feedback_parts.append(f"Highest qualification: {highest_qual[0]}")
    else:
        feedback_parts.append("No specific education qualifications detected")

    # Bonus points for relevant fields
    relevant_fields = ['computer science', 'engineering', 'mathematics', 'physics',
                      'data science', 'artificial intelligence', 'information technology']
    relevant_found = []
    for field in relevant_fields:
        if field in text_lower:
            relevant_found.append(field)
            score += 5
            break

    if relevant_found:
        feedback_parts.append(f"Relevant field detected: {relevant_found[0]}")

    feedback = ". ".join(feedback_parts)
    return min(score, max_score), max_score, feedback


def evaluate_presentation(name, email, skills, experience, education):
    """Score based on CV completeness and presentation quality"""
    score = 0
    feedback_parts = []

    # Name quality (2 points)
    if name and len(name.strip()) > 2:
        score += 2
        feedback_parts.append("Name provided")
    else:
        feedback_parts.append("Name missing or too short")

    # Email validity (1 point)
    if email and '@' in email:
        score += 1
        feedback_parts.append("Valid email format")
    else:
        feedback_parts.append("Email missing or invalid")

    # Content completeness (4 points)
    content_score = 0
    if skills and len(skills.strip()) > 20:
        content_score += 1
        feedback_parts.append("Skills section has sufficient content")
    else:
        feedback_parts.append("Skills section needs more detail")

    if experience and len(experience.strip()) > 20:
        content_score += 1
        feedback_parts.append("Experience section has sufficient content")
    else:
        feedback_parts.append("Experience section needs more detail")

    if education and len(education.strip()) > 10:
        content_score += 1
        feedback_parts.append("Education section has sufficient content")
    else:
        feedback_parts.append("Education section needs more detail")

    # Bonus for detailed content
    total_chars = len(skills) + len(experience) + len(education)
    if total_chars > 300:
        content_score += 1
        feedback_parts.append("Overall content is comprehensive")

    score += content_score

    feedback = ". ".join(feedback_parts)
    return min(score, 10), feedback


