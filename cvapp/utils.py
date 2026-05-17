"""
Utility functions for CV processing
"""
import pdfplumber
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, HRFlowable
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor
from io import BytesIO
from django.template.loader import render_to_string
import re
import time

# Performance monitoring
performance_log = []

def log_performance(operation, start_time, end_time=None):
    """Log performance metrics for operations"""
    if end_time is None:
        end_time = time.time()
    duration = end_time - start_time
    performance_log.append({
        'operation': operation,
        'duration': duration,
        'timestamp': time.time()
    })
    return duration

def extract_text_from_pdf(pdf_file):
    """
    Extract text content from PDF file

    Args:
        pdf_file: Django UploadedFile object

    Returns:
        str: Extracted text content
    """
    text = ""
    try:
        with pdfplumber.open(pdf_file) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception as e:
        raise ValueError(f"Error extracting text from PDF: {str(e)}")

    if not text.strip():
        raise ValueError("No text could be extracted from the PDF")

    return text.strip()

# Style and Color Presets
CV_STYLES = {
    'professional': {
        'name_size': 32,
        'section_size': 14,
        'content_size': 10,
        'font_name': 'Helvetica-Bold',
        'body_font': 'Helvetica',
        'alignment': 0, # Left
        'bullet': '.',
        'spacing_after_name': 12,
        'spacing_before_section': 18,
    },
    'modern': {
        'name_size': 36,
        'section_size': 16,
        'content_size': 11,
        'font_name': 'Times-Bold',
        'body_font': 'Times-Roman',
        'alignment': 1, # Center
        'bullet': '.',
        'spacing_after_name': 20,
        'spacing_before_section': 24,
    },
    'creative': {
        'name_size': 34,
        'section_size': 15,
        'content_size': 10,
        'font_name': 'Courier-Bold',
        'body_font': 'Courier',
        'alignment': 0, # Left
        'bullet': '.',
        'spacing_after_name': 15,
        'spacing_before_section': 20,
    }
}

CV_COLORS = {
    'blue': {
        'primary': '#0f172a',
        'secondary': '#334155',
        'dark': '#020617',
        'gray': '#64748b',
        'light_bg': '#f8fafc'
    },
    'black': {
        'primary': '#18181b',
        'secondary': '#3f3f46',
        'dark': '#09090b',
        'gray': '#71717a',
        'light_bg': '#fafafa'
    },
    'green': {
        'primary': '#064e3b',
        'secondary': '#0f766e',
        'dark': '#022c22',
        'gray': '#4b5563',
        'light_bg': '#f0fdfa'
    },
    'purple': {
        'primary': '#4c1d95',
        'secondary': '#6d28d9',
        'dark': '#2e1065',
        'gray': '#6b7280',
        'light_bg': '#faf5ff'
    },
    'red': {
        'primary': '#9d0208',
        'secondary': '#d00000',
        'dark': '#370617',
        'gray': '#4a4a4a',
        'light_bg': '#fff5f5'
    },
    'orange': {
        'primary': '#e85d04',
        'secondary': '#f48c06',
        'dark': '#370617',
        'gray': '#4a4a4a',
        'light_bg': '#fffaf0'
    },
    'gold': {
        'primary': '#b8860b',
        'secondary': '#daa520',
        'dark': '#000000',
        'gray': '#4a4a4a',
        'light_bg': '#fffdf5'
    },
    'gray': {
        'primary': '#343a40',
        'secondary': '#6c757d',
        'dark': '#000000',
        'gray': '#6c757d',
        'light_bg': '#f8f9fa'
    },
    'yellow': {
        'primary': '#f9d71c',
        'secondary': '#f0c419',
        'dark': '#333333',
        'gray': '#4a4a4a',
        'light_bg': '#fffff0'
    },
    'darkblue': {
        'primary': '#002366',
        'secondary': '#003399',
        'dark': '#000000',
        'gray': '#4a4a4a',
        'light_bg': '#f0f4ff'
    },
    'darkgreen': {
        'primary': '#0b2512',
        'secondary': '#1b4332',
        'dark': '#000000',
        'gray': '#4a4a4a',
        'light_bg': '#f0f5f0'
    },
    'brown': {
        'primary': '#5d4037',
        'secondary': '#8d6e63',
        'dark': '#3e2723',
        'gray': '#4a4a4a',
        'light_bg': '#fdf5e6'
    },
    'gold': {
        'primary': '#854d0e',
        'secondary': '#a16207',
        'dark': '#422006',
        'gray': '#71717a',
        'light_bg': '#fffbeb'
    },
    'pink': {
        'primary': '#9d174d',
        'secondary': '#be185d',
        'dark': '#500724',
        'gray': '#71717a',
        'light_bg': '#fff1f2'
    }
}




def generate_cv_pdf(cv_data):
    buffer = BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )

    styles = getSampleStyleSheet()
    
    # Get styling from cv_data or use defaults
    styling = cv_data.get('styling', {})
    style_key = styling.get('style', 'professional').lower()
    color_key = styling.get('colors', 'blue').lower()
    
    # Fuzzy match for keys
    selected_style = CV_STYLES.get('professional')
    for k in CV_STYLES:
        if k in style_key:
            selected_style = CV_STYLES[k]
            break
            
    selected_colors = CV_COLORS.get('blue')
    for k in CV_COLORS:
        if k in color_key:
            selected_colors = CV_COLORS[k]
            break

    primary = HexColor(selected_colors['primary'])
    dark = HexColor(selected_colors['dark'])
    gray = HexColor(selected_colors['gray'])
    light_bg_color = HexColor(selected_colors['light_bg'])

    # Styles
    name_style = ParagraphStyle(
        "Name",
        parent=styles["Heading1"],
        fontSize=selected_style['name_size'],
        textColor=primary,
        alignment=selected_style['alignment'],
        spaceAfter=selected_style['spacing_after_name']
    )

    contact_style = ParagraphStyle(
        "Contact",
        parent=styles["Normal"],
        fontSize=9,
        textColor=gray,
        alignment=selected_style['alignment'],
        leading=12
    )

    section_title = ParagraphStyle(
        "SectionTitle",
        parent=styles["Heading2"],
        fontName=selected_style['font_name'],
        fontSize=selected_style['section_size'],
        textColor=primary,
        spaceBefore=selected_style['spacing_before_section'],
        spaceAfter=6
    )

    content_style = ParagraphStyle(
        "Content",
        parent=styles["Normal"],
        fontName=selected_style['body_font'],
        fontSize=selected_style['content_size'],
        leading=13,
        textColor=dark,
        spaceAfter=6
    )

    story = []

    # ===== HEADER =====
    # Title Block
    story.append(Paragraph(f"<b>{cv_data.get('name', '')}</b>", name_style))

    contact_lines = []
    if cv_data.get("email"):
        contact_lines.append(cv_data["email"])
    if cv_data.get("phone"):
        contact_lines.append(cv_data["phone"])

    if contact_lines:
        story.append(Paragraph(" | ".join(contact_lines), contact_style))

    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=2, color=primary, spaceAfter=15))

    # Helper to intelligently add sections without forcing bullets
    def render_smart_content(title, content):
        if not content: return
        story.append(Paragraph(title, section_title))
        
        # Split by double newlines to find paragraphs
        paragraphs = content.split('\n\n')
        for para in paragraphs:
            para = para.strip()
            if not para: continue
            
            # If the block contains list items, split by single newline and process
            if '\n-' in para or '\n.' in para or para.startswith('-') or para.startswith('.') or para.startswith('•'):
                lines = para.split('\n')
                for line in lines:
                    line = line.strip()
                    if not line: continue
                    if line.startswith(('-', '*', '•', '▸', '◈', '.')):
                        # Strip existing bullet and use the style-specific one (the dot)
                        clean_line = line.lstrip('-*•▸◈.').strip()
                        line = f"{selected_style['bullet']} {clean_line}"
                    story.append(Paragraph(line, content_style))
                    story.append(Spacer(1, 4)) # Extra separation between bullets
            else:
                # Regular paragraph - let ReportLab handle text wrapping
                story.append(Paragraph(para.replace('\n', ' '), content_style))
                
        story.append(Spacer(1, 12))

    # ===== SECTIONS =====
    if cv_data.get("summary"):
        render_smart_content("PROFESSIONAL SUMMARY", cv_data["summary"])

    if cv_data.get("skills"):
        render_smart_content("SKILLS & EXPERTISE", cv_data["skills"])

    if cv_data.get("experience"):
        render_smart_content("PROFESSIONAL EXPERIENCE", cv_data["experience"])

    if cv_data.get("education"):
        render_smart_content("EDUCATION", cv_data["education"])

    if cv_data.get("certificates"):
        render_smart_content("CERTIFICATIONS", cv_data["certificates"])

    if cv_data.get("languages"):
        render_smart_content("LANGUAGES", cv_data["languages"])

    if cv_data.get("interests"):
        render_smart_content("INTERESTS", cv_data["interests"])

    # Canvas background function for premium look
    def draw_background(canvas, doc):
        canvas.saveState()
        # Draw soft background
        canvas.setFillColor(light_bg_color)
        canvas.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        # Draw accent bar at the top
        canvas.setFillColor(primary)
        canvas.rect(0, A4[1] - 8, A4[0], 8, fill=1, stroke=0)
        # Draw small accent bar at the bottom
        canvas.setFillColor(primary)
        canvas.rect(0, 0, A4[0], 4, fill=1, stroke=0)
        canvas.restoreState()

    # Build PDF
    doc.build(story, onFirstPage=draw_background, onLaterPages=draw_background)
    buffer.seek(0)
    return buffer.getvalue()


def extract_text_from_pdf_optimized(pdf_file):
    """
    Optimized PDF text extraction with early termination for large files

    Args:
        pdf_file: Django UploadedFile object

    Returns:
        str: Extracted text content (limited to first 10 pages for speed)
    """
    start_time = time.time()
    text = ""
    try:
        with pdfplumber.open(pdf_file) as pdf:
            # Limit to first 10 pages for performance
            max_pages = min(10, len(pdf.pages))
            for i in range(max_pages):
                page_text = pdf.pages[i].extract_text()
                if page_text:
                    text += page_text + "\n"
                    # Early exit if we have enough text (2000+ chars)
                    if len(text) > 2000:
                        break
    except Exception as e:
        raise ValueError(f"Error extracting text from PDF: {str(e)}")

    if not text.strip():
        raise ValueError("No text could be extracted from the PDF")

    log_performance('pdf_extraction', start_time)
    return text.strip()


def clean_extracted_text_optimized(text):
    """
    Optimized text cleaning with compiled regex patterns

    Args:
        text (str): Raw extracted text

    Returns:
        str: Cleaned text
    """
    import re

    # Pre-compile regex patterns for better performance
    newline_pattern = re.compile(r'\n+')
    space_pattern = re.compile(r' +')

    # Remove extra whitespace
    text = newline_pattern.sub('\n', text)
    text = space_pattern.sub(' ', text)

    # Remove page numbers and headers/footers (basic cleaning)
    lines = text.split('\n')
    cleaned_lines = []

    for line in lines:
        line = line.strip()
        # Skip very short lines that might be page numbers or artifacts
        if len(line) > 3 and not line.isdigit():
            cleaned_lines.append(line)

    return '\n'.join(cleaned_lines)


def parse_cv_text_optimized(text):
    """
    Optimized CV text parsing with better pattern matching

    Args:
        text (str): Cleaned CV text

    Returns:
        dict: Parsed CV components
    """
    start_time = time.time()

    # Pre-compile regex for email detection
    email_pattern = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b')

    components = {
        'name': '',
        'email': '',
        'skills': '',
        'experience': '',
        'education': '',
        'certificates': '',
        'languages': '',
        'interests': ''
    }

    lines = text.split('\n')
    current_section = None
    sections_content = {'skills': [], 'experience': [], 'education': [], 'certificates': [], 'languages': [], 'interests': []}

    # Debug: Track what sections are detected
    detected_sections = []

    for line in lines:
        line = line.strip()
        if not line:
            continue

        line_lower = line.lower()

        # Email detection (fast regex)
        if not components['email'] and email_pattern.search(line):
            components['email'] = email_pattern.search(line).group()
            continue

        # Name detection (first suitable line)
        if not components['name'] and len(line.split()) <= 4 and len(line) > 5:
            # Check if it looks like a name (no numbers, reasonable length)
            if not any(char.isdigit() for char in line) and not '@' in line:
                components['name'] = line
                continue

        # Section detection with keyword matching
        if any(keyword in line_lower for keyword in ['experience', 'work', 'employment', 'professional experience']):
            current_section = 'experience'
            detected_sections.append(f"experience: {line}")
            continue
        elif any(keyword in line_lower for keyword in ['certificates', 'certifications', 'certification', 'training', 'courses', 'qualifications']):
            current_section = 'certificates'
            detected_sections.append(f"certificates: {line}")
            continue
        elif any(keyword in line_lower for keyword in ['skills', 'technologies', 'competencies', 'technical skills']):
            current_section = 'skills'
            detected_sections.append(f"skills: {line}")
            continue
        elif any(keyword in line_lower for keyword in ['languages', 'linguistic', 'language skills', 'language proficiency']):
            current_section = 'languages'
            detected_sections.append(f"languages: {line}")
            continue
        elif any(keyword in line_lower for keyword in ['interests', 'hobbies', 'personal interests', 'activities', 'extracurricular']):
            current_section = 'interests'
            detected_sections.append(f"interests: {line}")
            continue

        # Fallback: lines that look like education entries should still be captured
        if current_section is None and any(keyword in line_lower for keyword in [
                'bachelor', 'master', 'phd', 'ph.d', 'mba', 'bs', 'ba', 'msc', 'bsc',
                'diploma', 'certificate', 'graduat', 'university', 'college', 'school',
                'institute', 'faculty', 'degree', 'course']):
            current_section = 'education'

        # Add content to current section
        if current_section and line:
            sections_content[current_section].append(line)

    # Join sections efficiently
    for section, content_lines in sections_content.items():
        if content_lines:
            components[section] = '\n'.join(content_lines)

    # Post-processing: If education is empty, try to find education content anywhere in the text
    if not components.get('education', '').strip():
        education_lines = []
        lines = text.split('\n')
        for line in lines:
            line_lower = line.lower().strip()
            # Look for lines that contain education-related keywords
            if any(keyword in line_lower for keyword in [
                    'bachelor', 'master', 'phd', 'ph.d', 'doctorate', 'mba', 'msc', 'bsc', 'bs', 'ba',
                    'diploma', 'certificate', 'degree', 'university', 'college', 'school', 'institute',
                    'faculty', 'academic', 'graduated', 'graduation', 'qualification']):
                education_lines.append(line)
                # Also capture the next few lines that might be related
                current_idx = lines.index(line)
                for i in range(1, min(4, len(lines) - current_idx)):  # Next 3 lines
                    next_line = lines[current_idx + i].strip()
                    if next_line and len(next_line) > 3 and not any(keyword in next_line.lower() for keyword in ['experience', 'skills', 'work', 'employment']):
                        education_lines.append(next_line)
                    else:
                        break

        if education_lines:
            components['education'] = '\n'.join(education_lines)

    # Post-processing: If languages is empty, try to find language content anywhere in the text
    if not components.get('languages', '').strip():
        language_lines = []
        lines = text.split('\n')
        for line in lines:
            line_lower = line.lower().strip()
            # Look for lines that contain language-related keywords
            if any(keyword in line_lower for keyword in [
                    'english', 'french', 'spanish', 'german', 'italian', 'portuguese', 'chinese', 
                    'japanese', 'korean', 'arabic', 'russian', 'hindi', 'bengali', 'urdu',
                    'native', 'fluent', 'proficient', 'intermediate', 'basic', 'conversational',
                    'mother tongue', 'first language', 'bilingual', 'multilingual']):
                language_lines.append(line)
                # Also capture the next few lines that might be related
                current_idx = lines.index(line)
                for i in range(1, min(3, len(lines) - current_idx)):  # Next 2 lines
                    next_line = lines[current_idx + i].strip()
                    if next_line and len(next_line) > 2 and not any(keyword in next_line.lower() for keyword in ['experience', 'skills', 'education', 'work', 'employment']):
                        language_lines.append(next_line)
                    else:
                        break

        if language_lines:
            components['languages'] = '\n'.join(language_lines)

    # Post-processing: If interests is empty, try to find interest content anywhere in the text
    if not components.get('interests', '').strip():
        interest_lines = []
        lines = text.split('\n')
        for line in lines:
            line_lower = line.lower().strip()
            # Look for lines that contain interest-related keywords
            if any(keyword in line_lower for keyword in [
                    'reading', 'writing', 'music', 'sports', 'travel', 'cooking', 'painting',
                    'photography', 'gaming', 'hiking', 'swimming', 'dancing', 'singing',
                    'volunteering', 'chess', 'piano', 'guitar', 'art', 'movies', 'films',
                    'theater', 'drama', 'coding', 'programming', 'open source', 'blogging']):
                interest_lines.append(line)
                # Also capture the next few lines that might be related
                current_idx = lines.index(line)
                for i in range(1, min(3, len(lines) - current_idx)):  # Next 2 lines
                    next_line = lines[current_idx + i].strip()
                    if next_line and len(next_line) > 2 and not any(keyword in next_line.lower() for keyword in ['experience', 'skills', 'education', 'languages', 'work', 'employment']):
                        interest_lines.append(next_line)
                    else:
                        break

        if interest_lines:
            components['interests'] = '\n'.join(interest_lines)

    log_performance('cv_parsing', start_time)
    return components