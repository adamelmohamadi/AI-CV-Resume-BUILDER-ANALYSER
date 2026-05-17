from django.shortcuts import render, HttpResponse, redirect, get_object_or_404
from django.contrib.auth import login as auth_login
from django.http import JsonResponse
from django.utils import timezone
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from .forms import CVAnalysisForm
from .models import CV
from .scoring import calculate_cv_score
from .generator import generate_cv_tips, generate_cv_improvements, generate_cv_feedback as generator_cv_feedback
from .utils import generate_cv_pdf, extract_text_from_pdf_optimized, clean_extracted_text_optimized, parse_cv_text_optimized, CV_COLORS, CV_STYLES
from .ai_groq.groq_client import generate_text
import json

# ─── Natural language → style/color detection ─────────────────────────────────

STYLE_KEYWORDS = {
  'professional': [
    'professional', 'formal', 'classic', 'traditional', 'corporate',
    'conservative', 'standard', 'conventional', 'clean', 'neat', 'simple'
  ],
  'modern': [
    'modern', 'minimalist', 'minimal', 'sleek', 'bold', 'sharp', 'crisp',
    'contemporary', 'fresh', 'concise', 'streamlined', 'innovative'
  ],
  'creative': [
    'creative', 'unique', 'artistic', 'fun', 'colourful', 'colorful',
    'standout', 'stand out', 'dynamic', 'expressive', 'narrative', 'story'
  ],
}

COLOR_KEYWORDS = {
  'blue': ['blue', 'navy', 'corporate', 'ocean', 'dark blue', 'sky'],
  'black': ['black', 'mono', 'monochrome', 'minimal', 'dark', 'classic', 'blackk'],
  'green': ['green', 'nature', 'eco', 'fresh', 'teal', 'forest'],
  'purple': ['purple', 'violet', 'royal', 'elegant', 'stylish', 'lavender'],
  'red': ['red', 'crimson', 'ruby', 'blood', 'warm'],
  'orange': ['orange', 'sunny', 'amber', 'bright'],
  'gold': ['gold', 'golden', 'luxury', 'expensive', 'yellow'],
  'gray': ['gray', 'grey', 'silver', 'slate', 'neutral'],
  'yellow': ['yellow', 'lemon', 'bright yellow', 'sun'],
  'darkblue': ['dark blue', 'navy', 'deep blue', 'midnight'],
  'darkgreen': ['dark green', 'forest', 'deep green', 'emerald'],
  'brown': ['brown', 'chocolate', 'coffee', 'earth', 'sepia'],
  'pink': ['pink', 'rose', 'fuchsia', 'magenta', 'blush'],
}



def detect_style_from_text(text):
  """Map free-form user text to a CV style key."""
  text_lower = text.lower()
  scores = {style: 0 for style in STYLE_KEYWORDS}
  for style, keywords in STYLE_KEYWORDS.items():
    for kw in keywords:
      if kw in text_lower:
        scores[style] += 1
  best = max(scores, key=scores.get)
  return best if scores[best] > 0 else 'professional'

def detect_color_from_text(text):
  """Map free-form user text to a color key."""
  text_lower = text.lower()
  scores = {color: 0 for color in COLOR_KEYWORDS}
  for color, keywords in COLOR_KEYWORDS.items():
    for kw in keywords:
      if kw in text_lower:
        scores[color] += 1
  best = max(scores, key=scores.get)
  return best if scores[best] > 0 else 'blue'


def home(request):
  """Render home page"""
  return render(request, 'cvapp/home.html')

@login_required
def cv_generator(request):
  """Render CV tips and generator page with AI-generated content"""
  tips = generate_cv_tips()
  return render(request, 'cvapp/generator.html', {'tips': tips})

@login_required
def dashboard(request):
  """Render analytics dashboard for the current user"""
  user_cvs = CV.objects.filter(user=request.user)
  analyzed_cvs = user_cvs.exclude(score__isnull=True)
  analyzed_count = analyzed_cvs.count()
  created_cvs = user_cvs.filter(score__isnull=True)
  
  context = {
    'total_cvs': user_cvs.count(),
    'analyzed_cvs_count': analyzed_count,
    'created_cvs_count': created_cvs.count(),
    'average_score': 0,
    'highest_score': 0,
    'recent_cvs': user_cvs.order_by('-created_at'),
    'scores_above_80': analyzed_cvs.filter(score__gte=80).count(),
    'excellent_count': analyzed_cvs.filter(score__gte=80).count(),
    'good_count': analyzed_cvs.filter(score__gte=60, score__lt=80).count(),
    'fair_count': analyzed_cvs.filter(score__gte=40, score__lt=60).count(),
    'poor_count': analyzed_cvs.filter(score__lt=40).count(),
  }
  
  # Calculate averages and distribution for analyzed CVs only
  
  if analyzed_count > 0:
    context['average_score'] = sum(cv.score for cv in analyzed_cvs) / analyzed_count
    context['highest_score'] = max(cv.score for cv in analyzed_cvs)
    
    # Calculate percentages for distribution
    context['excellent_percent'] = (context['excellent_count'] / analyzed_count) * 100
    context['good_percent'] = (context['good_count'] / analyzed_count) * 100
    context['fair_percent'] = (context['fair_count'] / analyzed_count) * 100
    context['poor_percent'] = (context['poor_count'] / analyzed_count) * 100
    context['above_80_percent'] = (context['scores_above_80'] / analyzed_count) * 100
  else:
    context['excellent_percent'] = 0
    context['good_percent'] = 0
    context['fair_percent'] = 0
    context['poor_percent'] = 0
    context['above_80_percent'] = 0
  
  return render(request, 'cvapp/dashboard.html', context)

@login_required
def cv_builder_chatbot(request):
  """Enhanced CV Builder Chatbot with AI extraction, styling preferences, and preview"""
  # Handle reset
  if request.GET.get('reset') == 'true':
    if 'chatbot_state' in request.session:
      del request.session['chatbot_state']
    return redirect('cv_builder_chatbot')

  # Handle preview approval/rejection
  if request.method == 'POST' and 'preview_action' in request.POST:
    state = request.session.get('chatbot_state', {})
    action = request.POST.get('preview_action')
    
    if action == 'approve':
      # Use the already previewed CV data if available to prevent text changes
      generated_cv = state.get('preview_cv_cache')
      styling = state.get('styling', {})
      
      if not generated_cv:
        # Fallback if cache is missing
        cv_data = state.get('cv_data', {})
        try:
          generated_cv = generate_professional_cv(cv_data, styling)
        except Exception as e:
          print(f"CV Generation Error: {e}")
          fallback_text = build_fallback_cv_text(cv_data)
          generated_cv = {
            'name': cv_data.get('name', 'The Candidate'),
            'email': cv_data.get('email', ''),
            'phone': cv_data.get('phone', ''),
            'summary': fallback_text.split('PROFESSIONAL SUMMARY:\n')[1].split('\n\n')[0] if 'PROFESSIONAL SUMMARY:' in fallback_text else 'Professional candidate.',
            'skills': fallback_text.split('SKILLS:\n')[1].split('\n\n')[0] if 'SKILLS:' in fallback_text else cv_data.get('skills', ''),
            'experience': fallback_text.split('PROFESSIONAL EXPERIENCE:\n')[1].split('\n\n')[0] if 'PROFESSIONAL EXPERIENCE:' in fallback_text else cv_data.get('experience', ''),
            'education': fallback_text.split('EDUCATION:\n')[1].split('\n\n')[0] if 'EDUCATION:' in fallback_text else cv_data.get('education', ''),
            'certificates': fallback_text.split('CERTIFICATIONS:\n')[1].split('\n\n')[0] if 'CERTIFICATIONS:' in fallback_text else cv_data.get('certificates', ''),
            'languages': fallback_text.split('LANGUAGES:\n')[1].split('\n\n')[0] if 'LANGUAGES:' in fallback_text else cv_data.get('languages', ''),
            'interests': fallback_text.split('INTERESTS:\n')[1] if 'INTERESTS:' in fallback_text else cv_data.get('interests', ''),
            'raw_content': fallback_text,
            'styling': styling
          }

      # Store in session for PDF generation
      request.session['generated_cv'] = generated_cv

      # Save to database for the user
      CV.objects.create(
        user=request.user,
        name=generated_cv.get('name', 'Unknown'),
        email=generated_cv.get('email', ''),
        summary=generated_cv.get('summary', ''),
        skills=generated_cv.get('skills', ''),
        experience=generated_cv.get('experience', ''),
        education=generated_cv.get('education', ''),
        certificates=generated_cv.get('certificates', ''),
        languages=generated_cv.get('languages', ''),
        interests=generated_cv.get('interests', ''),
        phone=generated_cv.get('phone', ''),
        style=styling.get('style', 'professional'),
        color=styling.get('colors', 'blue'),
        score=None # AI generated CVs don't have a score until analyzed
      )

      # Clear chatbot state safely
      request.session.pop('chatbot_state', None)

      return render(request, 'cvapp/cv_preview.html', {
        'cv_data': generated_cv,
        'ai_used': True,
        'cv_colors': CV_COLORS,
        'cv_styles': CV_STYLES,
        'selected_styling': styling
      })
    
    elif action == 'revise':
      feedback = request.POST.get('revision_text', '')
      # Ensure state is healthy
      if 'cv_data' not in state: state['cv_data'] = {}
      if 'styling' not in state: state['styling'] = {}
      if 'messages' not in state: state['messages'] = []

      if feedback:
        # Detect if the user requested a style or color change in their feedback
        style_change_detected = False
        color_change_detected = False
        for style_key in STYLE_KEYWORDS:
          if any(kw in feedback.lower() for kw in STYLE_KEYWORDS[style_key]):
            state['styling']['style'] = style_key
            style_change_detected = True
            break

        for color_key in COLOR_KEYWORDS:
          if any(kw in feedback.lower() for kw in COLOR_KEYWORDS[color_key]):
            state['styling']['colors'] = color_key
            color_change_detected = True
            break

        content_change_keywords = [
          'summary', 'experience', 'skills', 'education', 'certifications',
          'languages', 'interests', 'rewrite', 'shorten', 'shorter', 'longer',
          'more concise', 'stronger', 'remove', 'add', 'replace', 'update',
          'improve', 'reword', 'expand', 'condense', 'paragraph'
        ]
        content_change_detected = any(kw in feedback.lower() for kw in content_change_keywords)

        state['messages'].append({
          'sender': 'user',
          'text': f"Make changes: {feedback}",
          'timestamp': str(timezone.now())
        })

        if (style_change_detected or color_change_detected) and not content_change_detected:
          state['messages'].append({
            'sender': 'bot',
            'text': "Got it! I updated your CV style while keeping the existing summary and content intact.",
            'timestamp': str(timezone.now())
          })
          state['preview_cv_cache'] = request.session.get('generated_cv', state.get('preview_cv_cache', {}))
          request.session['chatbot_state'] = state
          request.session.modified = True
          return redirect('cv_builder_chatbot')

        state['messages'].append({
          'sender': 'bot',
          'text': "Working on your changes... please wait a moment.",
          'timestamp': str(timezone.now())
        })
        # Set a flag to re-generate the CV with feedback
        state['pending_feedback'] = feedback
        request.session['chatbot_state'] = state
        return redirect('cv_builder_chatbot')
  if 'chatbot_state' not in request.session:
    # Use the logged-in user's first name if available for a personal greeting
    user_name = request.user.get_short_name() or request.user.username
    fallback_greeting = (
      f" Welcome, {user_name}! I'm your CV Builder Assistant. "
      "I'll guide you through building a professional CV step by step — it only takes a few minutes. "
      "Let's start with the basics: what is your **full name** as you'd like it to appear on your CV?"
    )
    try:
      initial_prompt = (
        f"You are a professional CV builder assistant. "
        f"The user's account name is '{user_name}'. "
        "Greet them warmly by name and ask for their full name as it should appear on their CV. "
        "Keep it to 2-3 sentences, friendly and professional."
      )
      initial_greeting = generate_text(initial_prompt)
      # Never show an empty message — always fall back to the pre-written one
      if not initial_greeting or len(initial_greeting.strip()) < 10:
        initial_greeting = fallback_greeting
    except Exception:
      initial_greeting = fallback_greeting

    request.session['chatbot_state'] = {
      'step': 0,
      'cv_data': {},
      'styling': {},
      'messages': [
        {
          'sender': 'bot',
          'text': initial_greeting,
          'timestamp': str(timezone.now())
        }
      ]
    }

  state = request.session['chatbot_state']

  if request.method == 'POST' and 'user_message' in request.POST:
    user_message = request.POST['user_message'].strip()
    if user_message:
      # Add user message to conversation
      state['messages'].append({
        'sender': 'user',
        'text': user_message,
        'timestamp': str(timezone.now())
      })

      # Process user input based on current step
      response = process_enhanced_chatbot_input(state, user_message)

      # Add bot response
      state['messages'].append({
        'sender': 'bot',
        'text': response,
        'timestamp': str(timezone.now())
      })

      # Save state
      request.session['chatbot_state'] = state
      request.session.modified = True

  # Generate preview CV if needed
  if state.get('step', 0) >= 8 and 'preview_ready' in state:
    cv_data = state.get('cv_data', {})
    styling = state.get('styling', {})
    
    # Check if we need to apply feedback
    pending_feedback = state.pop('pending_feedback', None)
    
    api_error = None
    try:
      if pending_feedback:
        # Use the existing generated CV data as the base
        base_cv_data = request.session.get('generated_cv', cv_data)
        preview_cv = generate_professional_cv(base_cv_data, styling, feedback=pending_feedback)
        state['preview_cv_cache'] = preview_cv # Update cache with refined version
        state['messages'].append({
          'sender': 'bot',
          'text': "I've updated your CV based on your feedback! Let me know if you need any other changes.",
          'timestamp': str(timezone.now())
        })
        request.session['chatbot_state'] = state
        request.session.modified = True
      else:
        # Use cache if available to prevent re-generation on every GET
        preview_cv = state.get('preview_cv_cache')
        if not preview_cv:
          preview_cv = generate_professional_cv(cv_data, styling)
          state['preview_cv_cache'] = preview_cv
          request.session['chatbot_state'] = state
          request.session.modified = True
        
      request.session['generated_cv'] = preview_cv
      
    except Exception as e:
      err_str = str(e)
      if 'RATE_LIMIT' in err_str:
        # Show clean rate-limit message to the user
        api_error = err_str.replace('RATE_LIMIT: ', '')
      else:
        api_error = "[Warning] Could not connect to the AI. Please try again in a moment."
      preview_cv = state.get('preview_cv_cache') or cv_data
      
    return render(request, 'cvapp/cv_builder_chatbot.html', {
      'messages': state.get('messages', []),
      'current_step': state.get('step', 0),
      'progress_percentage': 100,
      'preview_cv': preview_cv,
      'api_error': api_error,
      'cv_colors': CV_COLORS,
      'cv_styles': CV_STYLES,
      'selected_styling': state.get('styling', {})
    })

  return render(request, 'cvapp/cv_builder_chatbot.html', {
    'messages': state.get('messages', []),
    'progress_percentage': min((state.get('step', 0) + 1) * 11.11, 100),
    'cv_colors': CV_COLORS,
    'cv_styles': CV_STYLES,
    'selected_styling': state.get('styling', {})
  })

# placeholder — real decorator applied below after function is defined

def process_enhanced_chatbot_input(state, user_input):
  """Enhanced chatbot input processing with smarter guidance and styling"""
  step = state.get('step', 0)
  cv_data = state.get('cv_data', {})
  styling = state.get('styling', {})

  # Check if user is asking for clarification/help
  confusion_indicators = [
    'confused', 'don\'t understand', 'dont understand', 'what do you mean', 'huh',
    'what?', '?', 'explain', 'can you explain', 'not sure', 'unclear', 'help',
    'what is', 'how', 'skip', 'i\'m not sure', 'im not sure', 'i don\'t know', 'i dont know'
  ]

  user_lower = user_input.lower().strip()
  
  # ─── New AI-Driven Intent Detection ───────────────────────────────────────
  is_asking_for_help = False
  
  # Fast-path keywords (still useful for speed and reliability)
  confusion_indicators = [
    'confused', 'don\'t understand', 'dont understand', 'what do you mean', 'huh',
    'what?', '?', 'explain', 'can you explain', 'not sure', 'unclear', 'help',
    'what is', 'how', 'skip', 'i\'m not sure', 'im not sure', 'i don\'t know', 'i dont know',
    'what format', 'how should', 'give me an example', 'show me', 'tutorial'
  ]
  
  if any(indicator in user_lower for indicator in confusion_indicators) or len(user_lower) < 2:
    is_asking_for_help = True
  else:
    # Smart detection for complex questions using AI
    try:
      intent_prompt = f"""
      Analyze this user message in the context of a CV building chatbot.
      The user is currently at the step: '{steps_info[step]['description']}'.
      
      User message: "{user_input}"
      
      Is the user providing the information requested (DATA) or are they asking a question/expressing confusion (QUESTION)?
      Example of DATA: "John Doe", "john@email.com", "Software Engineer".
      Example of QUESTION: "Does it have to be my real name?", "What format should I use?", "Can I skip this?".
      
      Respond with ONLY one word: DATA or QUESTION.
      """
      intent_result = generate_text(intent_prompt, temperature=0).strip().upper()
      if "QUESTION" in intent_result:
        is_asking_for_help = True
    except:
      pass # Fallback to keyword-only detection if AI fails
  
  # If asking for help, provide AI-generated clarification OR standard help
  if is_asking_for_help:
    try:
      # Try to generate a smart, contextual answer to the user's specific question
      ai_help_prompt = f"""
      You are a CV builder assistant. The user is at the step: '{steps_info[step]['description']}'.
      They just asked/said: "{user_input}"
      
      Answer their specific question concisely and professionally.
      Then, remind them what information you still need from them to move forward.
      Keep it friendly and encouraging.
      """
      ai_response = generate_text(ai_help_prompt)
      if ai_response and len(ai_response.strip()) > 10:
        return ai_response
    except:
      pass

    # Fallback to standard clarification prompts
    clarification_prompts = [
      (0, "I need your full name to address you and put it at the top of your CV. For example, you can just type: **'John Doe'**."),
      (1, "An email address is essential for employers to contact you. A good example would be: **'john.doe@email.com'**."),
      (2, "A phone number is optional but recommended. You can type something like **'+1 234 567 890'** or just type **'skip'**."),
      (3, "Describe your work history. Start with your most recent job. Example: **'I worked as a Software Engineer at Tech Corp for 3 years, where I built web apps using React.'**"),
      (4, "What are you good at? List your technical and soft skills. Example: **'Python, Project Management, Team Leadership, and SQL.'**"),
      (5, "Tell me about your studies. Example: **'BSc in Computer Science from University of Paris, 2020.'**"),
      (6, "Here are the CV visual styles I can use: **Professional** (classic), **Modern** (clean & bold), or **Creative** (unique and expressive). Please choose the one that fits your goal."),
      (7, "Pick a color theme: **'Blue'** (corporate), **'Black'** (minimalist), **'Green'** (fresh), or **'Purple'** (stylish). What's your choice?"),
    ]

    for step_num, clarification in clarification_prompts:
      if step == step_num:
        return f"No problem! Here's what I need: {clarification}\n\n**Try typing something like that!**"

    return "I'm here to help! I'm currently building your CV. Is there a specific section you're stuck on? You can also just type 'skip' for some parts."

  # Define enhanced step information
  # Words that are clearly not names — greetings, filler words, etc.
  NON_NAME_WORDS = {
    'hello', 'hi', 'hey', 'hola', 'bonjour', 'salut', 'yo', 'sup',
    'bye', 'goodbye', 'ok', 'okay', 'yes', 'no', 'maybe', 'sure',
    'thanks', 'thank', 'please', 'sorry', 'what', 'why', 'how',
    'good', 'great', 'fine', 'nice', 'cool', 'wow', 'oh', 'ah',
    'lol', 'haha', 'hmm', 'uh', 'um', 'err',
  }

  def _is_valid_name(x):
    x = x.strip()
    # Reject sentences that look like questions
    if '?' in x or x.lower().startswith(('why', 'how', 'what', 'can', 'do', 'is')):
      return False
    # Must be longer than 2 chars
    if len(x) < 3:
      return False
    # Must not contain digits
    if any(c.isdigit() for c in x):
      return False
    # Reject if the entire input is a known non-name word
    if x.lower() in NON_NAME_WORDS:
      return False
    # Should ideally contain at least one space (first + last name)
    # but allow single names — just not single common words
    words = x.split()
    if len(words) == 1 and x.lower() in NON_NAME_WORDS:
      return False
    return True

  steps_info = [
    {
      'field': 'name',
      'description': 'Full name',
      'validate': _is_valid_name,
      'error': 'That doesn\'t look like a full name. Please enter your real full name as it should appear on your CV (e.g., "John Smith").',
    },
    {
      'field': 'email',
      'description': 'email address',
      'validate': lambda x: '@' in x and '.' in x and len(x) > 5,
      'error': 'That doesn\'t look like a valid email. Please use format: yourname@example.com',
    },
    {
      'field': 'phone',
      'description': 'phone number (optional)',
      'validate': lambda x: True,
      'error': '',
    },
    {
      'field': 'experience',
      'description': 'work experience',
      'validate': lambda x: len(x.strip()) > 5,
      'error': 'Please tell me a bit more about your work experience.',
    },
    {
      'field': 'skills',
      'description': 'professional skills',
      'validate': lambda x: len(x.strip()) > 2,
      'error': 'Please provide at least a few skills (e.g., Python, Teamwork).',
    },
    {
      'field': 'education',
      'description': 'educational background',
      'validate': lambda x: len(x.strip()) > 3,
      'error': 'Please provide some details about your education.',
    },
    {
      'field': 'certificates',
      'description': 'certifications and training',
      'validate': lambda x: True, # Optional
      'error': '',
    },
    {
      'field': 'languages',
      'description': 'languages spoken',
      'validate': lambda x: len(x.strip()) > 2,
      'error': 'Please mention at least one language and your proficiency level.',
    },
    {
      'field': 'interests',
      'description': 'personal interests',
      'validate': lambda x: len(x.strip()) > 3,
      'error': 'Please share some of your interests.',
    },
    {
      'field': 'style_preference',
      'description': 'CV style',
      'validate': lambda x: True,
      'error': '',
    },
    {
      'field': 'color_preference',
      'description': 'color scheme',
      'validate': lambda x: True,
      'error': '',
    },
  ]

  if step < len(steps_info):
    step_info = steps_info[step]
    validator = step_info['validate']
    error_msg = step_info['error']

    if not validator(user_input):
      return f"{error_msg} (Or type 'help' if you're stuck!)"


    # Store data
    if step == 9: # Style — detect from natural language
      styling['style'] = detect_style_from_text(user_input)
      state['styling'] = styling
    elif step == 10: # Color — detect from natural language
      styling['colors'] = detect_color_from_text(user_input)
      state['styling'] = styling
    else:
      cv_data[step_info['field']] = user_input

    # Move to next step
    if step >= 10:
      state['step'] = 10
      state['preview_ready'] = True
      return "Fantastic! I've gathered all your details and preferences. I'm now generating your custom professional CV. Ready to see the result?"
    
    state['step'] = step + 1
    
    # Smart next question generation
    next_step = state['step']
    if next_step == 1:
      prompt = f"Great to meet you, {user_input}! What is your professional email address?"
    elif next_step == 2:
      prompt = "Perfect. And what's your phone number? (You can type 'skip' if you prefer not to include it)."
    elif next_step == 3:
      prompt = "Now, let's talk about your career. Tell me about your work experience - what roles have you held and what were your main achievements?"
    elif next_step == 4:
      prompt = "That sounds like some solid experience! What are your key skills? Think about technical tools, languages, or soft skills like leadership."
    elif next_step == 5:
      prompt = "Got it. Now, could you describe your educational background? Include your degrees and the institutions you attended."
    elif next_step == 6:
      prompt = "Do you have any professional certifications, licenses, or special training? (Type 'none' to skip)."
    elif next_step == 7:
      prompt = "What languages can you speak? Please also tell me how good you are at speaking them (e.g., Native, Fluent, Intermediate)."
    elif next_step == 8:
      prompt = "Interesting! And what are your personal interests or hobbies? This helps show your personality."
    elif next_step == 9:
      prompt = " **Choose your CV style!** This will determine the tone and presentation of your resume:\n\n• **Professional**: Classic, formal design perfect for traditional industries like finance, law, and consulting\n• **Modern**: Sleek, bold layout ideal for tech, marketing, and creative fields\n• **Creative**: Artistic, personality-driven design great for design, media, and innovative roles\n\nWhich style appeals to you most? (Professional/Modern/Creative)"
    elif next_step == 10:
      prompt = " **Pick your color theme!** Choose a color that reflects your personality and industry:\n\n• **Blue**: Professional and trustworthy (great for business roles)\n• **Black**: Minimalist and sophisticated (ideal for modern industries)\n• **Green**: Fresh and eco-friendly (perfect for sustainability roles)\n• **Purple**: Creative and elegant (excellent for design and tech)\n• **Pink**: Friendly and approachable (wonderful for creative fields)\n\nWhat's your favorite color theme?"
    try:
      # Try to make the transition smarter with AI
      ai_prompt = f"The user just said: '{user_input}'. The next question is about {steps_info[next_step]['description']}. Generate a friendly, professional transition and the question."
      response = generate_text(ai_prompt)
      if not response or len(response.strip()) < 5:
        response = prompt
    except Exception as e:
      err_str = str(e)
      if 'RATE_LIMIT' in err_str:
        return "[AI unavailable] Token limit reached. Your answer is saved! Please wait a moment and send your next response."
      response = prompt
      
    return response

  return "Processing your CV..."

def build_fallback_cv_text(cv_data):
  """Build a basic CV text if the AI model is unavailable."""
  skills = cv_data.get('skills', '').strip()
  experience = cv_data.get('experience', '').strip()
  education = cv_data.get('education', '').strip()

  summary = (
    f"I am a dedicated professional with experience in {experience[:100]}... "
    f"I have strong skills in {skills} and a solid academic foundation."
  )

  return (
    f"PROFESSIONAL SUMMARY:\n{summary}\n\n"
    f"SKILLS:\n{skills}\n\n"
    f"PROFESSIONAL EXPERIENCE:\n{experience}\n\n"
    f"EDUCATION:\n{education}\n\n"
    f"LANGUAGES:\n{cv_data.get('languages', '')}\n\n"
    f"INTERESTS:\n{cv_data.get('interests', '')}"
  )


# ─── Style-specific CV prompts ────────────────────────────────────────────────

def _build_professional_prompt(cv_data):
  """Classic, ATS-optimised, formal tone in first-person."""
  return f"""You are a senior professional CV writer. Create a polished, formal CV using ONLY the candidate data below. Do NOT invent or fabricate any information.

CANDIDATE DATA
Name: {cv_data['name']}
Email: {cv_data['email']}
Phone: {cv_data.get('phone', 'Not provided')}
Skills: {cv_data['skills']}
Experience: {cv_data['experience']}
Education: {cv_data['education']}
Certificates: {cv_data.get('certificates', 'Not provided')}
Languages: {cv_data.get('languages', 'Not provided')}
Interests: {cv_data.get('interests', 'Not provided')}

=== ABSOLUTE FORMATTING RULES — VIOLATING ANY RULE IS A FAILURE ===

RULE 0 — "voice":
Write all sections in the first person using "I," "my," "me," and "we" only when referring to team accomplishments. Do not use third person pronouns such as "he," "she," or "they." Maintain a confident, professional tone.

RULE 1 — "summary":
Write ONE SINGLE unbroken paragraph of approximately 7 lines (about 100-120 words). No bullets, dashes, or dots. NO line breaks or newlines inside the text. Create a compelling professional summary that highlights the candidate's key strengths, experience, and value proposition in the first person. Keep it concise yet impactful.

RULE 2 — "experience":
Write 3-4 concise, impactful sentences per job role (maximum 2 lines each). EVERY sentence MUST be well-structured and start with a strong action verb. The sentences MUST clearly mention and emphasize exactly what the candidate is able to do in their field, highlighting their concrete capabilities and practical expertise. Include quantified achievements where possible. Each sentence MUST:
- Start with a dot (.) for aesthetic purposes
- Sit on its OWN line.
- MUST be separated from the next sentence by a completely EMPTY LINE (i.e. double return/newline).
Example:
. Orchestrated the full software development lifecycle for 3 major enterprise products, successfully reducing release cycles from 6 weeks to 2 weeks through agile methodologies.

. Spearheaded a cross-functional engineering team of 12 developers, achieving a 95 percent on-time delivery rate across all sprints while improving code quality metrics.

RULE 3 — "skills":
Write 4-6 concise, impactful sentences (maximum 2 lines each). Each skill MUST be a well-structured sentence highlighting expertise AND value proposition. Each skill MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.
Example:
. Demonstrate profound proficiency in Python programming with hands-on experience building high-performance backend systems and automated data pipelines.

. Possess advanced expertise in cloud infrastructure including AWS, enabling the deployment of scalable architectures serving over 1 million active users.

RULE 4 — "education":
Write 1-2 concise, descriptive sentences per entry (maximum 2 lines each). Each entry MUST include the degree earned, the institution name, graduation year, and relevant courses or honors. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.
Example:
. Earned a Bachelor of Science in Computer Science from Massachusetts Institute of Technology (MIT), graduating in 2020 with high honors, featuring specialized coursework in Machine Learning and Distributed Systems.

RULE 5 — "certifications", "interests":
Write 2-4 concise sentences per section (maximum 2 lines each). Each item is a complete, well-structured descriptive sentence. Each item MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 6 — "languages":
List each language with its level of mastery. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.
Example:
. English: Native proficiency

. French: Professional working proficiency

. Arabic: Intermediate level

DO NOT use HTML. DO NOT use markdown. Output ONLY raw JSON.

OUTPUT FORMAT:
{{
 "summary": "...",
 "skills": "...",
 "experience": "...",
 "education": "...",
 "certifications": "...",
 "languages": "...",
 "interests": "..."
}}
"""

def _build_modern_prompt(cv_data):
  """Sleek, minimalist, confident first-person tone."""
  return f"""You are a top-tier CV strategist who writes bold, modern, first-person resumes. Use ONLY the candidate data below. Do NOT invent anything.

CANDIDATE DATA
Name: {cv_data['name']}
Email: {cv_data['email']}
Phone: {cv_data.get('phone', 'Not provided')}
Skills: {cv_data['skills']}
Experience: {cv_data['experience']}
Education: {cv_data['education']}
Certifications: {cv_data.get('certificates', 'Not provided')}
Languages: {cv_data.get('languages', 'Not provided')}
Interests: {cv_data.get('interests', 'Not provided')}

=== ABSOLUTE FORMATTING RULES — VIOLATING ANY RULE IS A FAILURE ===

RULE 0 — "voice":
Write all sections in the first person using "I," "my," "me," and "we" only when referring to team accomplishments. Do not use third person pronouns such as "he," "she," or "they." Rewrite any third-person phrasing into first person.

RULE 1 — "summary":
Write ONE SINGLE unbroken, confident first-person paragraph of approximately 7 lines (about 100-120 words). No bullets, dashes, or dots. NO line breaks or newlines inside the text. Create a compelling modern summary that showcases expertise, quantified achievements, and professional identity. Keep it concise yet powerful.

RULE 2 — "experience":
Write 3-4 concise, impactful first-person sentences per job (maximum 2 lines each). EVERY sentence MUST be well-structured and start with a strong action verb. The sentences MUST clearly mention and emphasize exactly what the user is able to do in their field, highlighting their concrete capabilities. Each sentence MUST:
- Start with a dot (.) for aesthetic purposes
- Sit on its OWN line.
- MUST be separated from the next sentence by a completely EMPTY LINE (i.e. double return/newline).
Example:
. I architected and deployed highly scalable cloud-native microservices that effortlessly handle over 10 million daily requests while maintaining 99.9 percent uptime.

. I successfully reduced deployment time by 60 percent through the strategic implementation of CI/CD pipelines incorporating automated testing and staging environments.

RULE 3 — "skills":
Write 4-6 concise, impactful sentences (maximum 2 lines each). Each skill MUST be a well-structured sentence highlighting expertise AND value proposition. Each skill MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 4 — "education":
Write 1-2 concise, descriptive sentences per entry (maximum 2 lines each). Each entry MUST include degree, institution, graduation year, and relevant courses or honors. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 5 — "certifications", "interests":
Write 2-4 concise sentences per section (maximum 2 lines each). Each item is a complete, well-structured descriptive sentence. Each item MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 6 — "languages":
List each language with its level of mastery. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.
Example:
. English: Native proficiency

. French: Professional working proficiency

. Arabic: Intermediate level

DO NOT use HTML. DO NOT use markdown. Output ONLY raw JSON.

OUTPUT FORMAT:
{{
 "summary": "...",
 "skills": "...",
 "experience": "...",
 "education": "...",
 "certifications": "...",
 "languages": "...",
 "interests": "..."
}}
"""

def _build_creative_prompt(cv_data):
  """Storytelling, personality-driven, vivid and expressive tone."""
  return f"""You are a creative branding expert who crafts vivid, personality-driven CVs. Use ONLY the candidate data below. Do NOT invent anything.

CANDIDATE DATA
Name: {cv_data['name']}
Email: {cv_data['email']}
Phone: {cv_data.get('phone', 'Not provided')}
Skills: {cv_data['skills']}
Experience: {cv_data['experience']}
Education: {cv_data['education']}
Certificates: {cv_data.get('certificates', 'Not provided')}
Languages: {cv_data.get('languages', 'Not provided')}
Interests: {cv_data.get('interests', 'Not provided')}

=== ABSOLUTE FORMATTING RULES — VIOLATING ANY RULE IS A FAILURE ===

RULE 0 — "voice":
Write all sections in the first person using "I," "my," "me," and "we" only when referring to team accomplishments. Do not use third person pronouns such as "he," "she," or "they." Rewrite any third-person phrasing into first person.

RULE 1 — "summary":
Write ONE SINGLE unbroken, expressive storytelling paragraph of approximately 7 lines (about 100-120 words). No bullets, dashes, or dots. NO line breaks or newlines inside the text. Create a vivid, personality-driven summary that paints a compelling picture of the candidate. Keep it concise yet engaging.

RULE 2 — "experience":
Write 3-4 vivid, concise sentences per job (maximum 2 lines each). EVERY sentence MUST be well-structured and start with a strong action verb. The sentences MUST clearly mention and emphasize exactly what the user is able to do in their field, showcasing creative capabilities. Each sentence MUST:
- Start with a dot (.) for aesthetic purposes
- Sit on its OWN line.
- MUST be separated from the next sentence by a completely EMPTY LINE (i.e. double return/newline).
Example:
. Crafted more than 50 compelling visual brand identities that successfully increased brand recognition by 35 percent across key target demographics.

. Collaborated extensively with cross-functional teams comprising 12 designers and engineers, consistently delivering innovative projects 20 percent ahead of schedule.

RULE 3 — "skills":
Write 4-6 concise, expressive sentences (maximum 2 lines each). Each skill MUST be a well-structured sentence highlighting expertise AND value. Each skill MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 4 — "education":
Write 1-2 concise, descriptive sentences per entry (maximum 2 lines each). Each entry MUST include degree, institution, graduation year, and relevant courses or honors. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 5 — "certifications", "interests":
Write 2-4 concise sentences per section (maximum 2 lines each). Each item is a complete, rich sentence. Each item MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.

RULE 6 — "languages":
List each language with its level of mastery. Each entry MUST start with a dot (.) for aesthetic purposes, sit on its own line, followed by a blank line.
Example:
. English: Native proficiency

. French: Professional working proficiency

. Arabic: Intermediate level

DO NOT use HTML. DO NOT use markdown. Output ONLY raw JSON.

OUTPUT FORMAT:
{{
 "summary": "...",
 "skills": "...",
 "experience": "...",
 "education": "...",
 "certifications": "...",
 "languages": "...",
 "interests": "..."
}}
"""


def _build_refine_prompt(cv_data, feedback):
  return f"""You are an expert CV editor. Apply the user's requested changes to the existing CV while preserving the strict formatting rules.

CURRENT CV DATA
Name: {cv_data['name']}
Email: {cv_data['email']}
Phone: {cv_data.get('phone', 'Not provided')}
Summary: {cv_data.get('summary', '')}
Skills: {cv_data.get('skills', '')}
Experience: {cv_data.get('experience', '')}
Education: {cv_data.get('education', '')}
Certifications: {cv_data.get('certificates', '')}
Languages: {cv_data.get('languages', '')}
Interests: {cv_data.get('interests', '')}

USER FEEDBACK / REQUESTED CHANGES
"{feedback}"

=== ABSOLUTE FORMATTING RULES — VIOLATING ANY RULE IS A FAILURE ===

RULE 0 — "voice":
Write all sections in the first person using "I," "my," "me," and "we" only when referring to team accomplishments. Do not use third person pronouns such as "he," "she," or "they." Maintain a confident, professional tone.

RULE 1 — "summary": ONE SINGLE unbroken paragraph of approximately 7 lines (about 100-120 words). No bullets, no dots. NO line breaks or newlines inside the text. Create a compelling professional summary in the first person.

RULE 2 — "experience": 3-4 concise, impactful sentences per job (maximum 2 lines each). Each starts with a dot (.) for aesthetic purposes, is a well-structured sentence, own line. MUST BE SEPARATED BY AN EMPTY LINE (\n\n).

RULE 3 — "skills": 4-6 concise, impactful sentences (maximum 2 lines each). Each skill starts with a dot (.) for aesthetic purposes, sits on its own line, separated by an empty line (\n\n).

RULE 4 — "education": 1-2 concise, descriptive sentences per entry (maximum 2 lines each). Each entry starts with a dot (.) for aesthetic purposes, sits on its own line, separated by an empty line (\n\n).

RULE 5 — "certifications", "interests": 2-4 concise sentences per section (maximum 2 lines each). Each item starts with a dot (.) for aesthetic purposes, sits on its own line, separated by an empty line (\n\n).

RULE 6 — "languages": List each language with its level of mastery. Each entry starts with a dot (.) for aesthetic purposes, sits on its own line, separated by an empty line (\n\n).

Output ONLY raw JSON. No markdown. No HTML.
{{
 "summary": "...",
 "skills": "...",
 "experience": "...",
 "education": "...",
 "certifications": "...",
 "languages": "...",
 "interests": "..."
}}
"""

def generate_professional_cv(cv_data, styling=None, feedback=None):
  """
  Generate CV content using Groq AI with genuinely style-specific prompts.
  """
  style_key = 'professional'
  if styling:
    raw_style = styling.get('style', 'professional')
    style_key = detect_style_from_text(raw_style)

  if feedback:
    prompt = _build_refine_prompt(cv_data, feedback)
  else:
    prompt_builders = {
      'professional': _build_professional_prompt,
      'modern': _build_modern_prompt,
      'creative': _build_creative_prompt,
    }
    build_prompt = prompt_builders.get(style_key, _build_professional_prompt)
    prompt = build_prompt(cv_data)

  response = generate_text(prompt, temperature=0.2, max_tokens=4096)
  if not response:
    response = "{}" # Fallback empty JSON
  elif _contains_third_person(response):
    repaired_response = _rewrite_cv_output_to_first_person(response)
    if repaired_response:
      response = repaired_response

  resolved_styling = dict(styling or {})
  resolved_styling['style'] = style_key
  parsed_result = parse_cv_response_optimized(response, cv_data, resolved_styling)

  # If any parsed section still contains third-person pronouns, try repairing again.
  combined_text = ' '.join([parsed_result.get(field, '') for field in ['summary', 'experience', 'education', 'skills', 'certifications', 'languages', 'interests']])
  if _contains_third_person(combined_text):
    repaired_response = _rewrite_cv_output_to_first_person(response)
    if repaired_response:
      parsed_result = parse_cv_response_optimized(repaired_response, cv_data, resolved_styling)

  return parsed_result


import json
import re

def _contains_third_person(text):
  if not text:
    return False
  return bool(re.search(r"\b(he|she|they|his|her|their|the candidate|the applicant)\b", text, re.IGNORECASE))


def _rewrite_cv_output_to_first_person(raw_response):
  prompt = f"""Rewrite the following CV JSON output into first person only, preserving the exact JSON structure and keys. Do not invent any new content.

If the content uses third-person references such as he, she, they, his, her, their, the candidate, or the applicant, transform them into first-person references like I, my, me, or we when describing team accomplishments.

Keep the output valid JSON with the keys: summary, skills, experience, education, certifications, languages, interests.

Original output:
{raw_response}
"""
  return generate_text(prompt, temperature=0.2, max_tokens=4096)

def parse_cv_response_optimized(response, cv_data, styling=None):
  """
  Optimized parsing of CV response - handles both JSON and text formats
  """
  # Try JSON first
  match = re.search(r'\{.*\}', response, re.DOTALL)
  if match:
    json_str = match.group(0)
    
    # Fix malformed JSON by adding quotes around unquoted string values
    def fix_json_quotes(json_str):
      # Simple fix: wrap everything after "key": until , or } in quotes
      # But this is tricky with complex strings. Let's try a different approach.
      # Replace unquoted values that start after "key": 
      import re
      # Pattern: "key": (anything that's not quoted and not a number/bool) followed by , or }
      # This is complex. Let's use a simpler approach: if json.loads fails, fall back to text parsing
      return json_str
    
    json_str = fix_json_quotes(json_str)
    
    try:
      parsed_data = json.loads(json_str)
      # Make key access case-insensitive
      data_lower = {k.lower(): v for k, v in parsed_data.items()}
    except json.JSONDecodeError:
      # Fall back to text parsing
      parsed_data = None
  else:
    parsed_data = None
  
  # If JSON parsing failed, try extracting from malformed JSON
  if parsed_data is None:
    # Try to extract sections from malformed JSON
    sections = {}
    
    # Extract summary (from "summary": to "skills":)
    summary_match = re.search(r'"summary"\s*:\s*(.*?)(?=\s*"skills"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if summary_match:
      sections['summary'] = summary_match.group(1).strip()
    
    # Extract skills (from "skills": to "experience":)
    skills_match = re.search(r'"skills"\s*:\s*(.*?)(?=\s*"experience"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if skills_match:
      sections['skills'] = skills_match.group(1).strip()
    
    # Extract experience (from "experience": to "education":)
    experience_match = re.search(r'"experience"\s*:\s*(.*?)(?=\s*"education"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if experience_match:
      sections['experience'] = experience_match.group(1).strip()
    
    # Extract education (from "education": to "certifications": or "languages":)
    education_match = re.search(r'"education"\s*:\s*(.*?)(?=\s*"(?:certifications|languages)"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if education_match:
      sections['education'] = education_match.group(1).strip()
    
    # Extract certifications (from "certifications": to "languages":)
    cert_match = re.search(r'"certifications"\s*:\s*(.*?)(?=\s*"languages"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if cert_match:
      sections['certifications'] = cert_match.group(1).strip()
    
    # Extract languages (from "languages": to "interests":)
    lang_match = re.search(r'"languages"\s*:\s*(.*?)(?=\s*"interests"\s*:)', response, re.IGNORECASE | re.DOTALL)
    if lang_match:
      sections['languages'] = lang_match.group(1).strip()
    
    # Extract interests (from "interests": to })
    interests_match = re.search(r'"interests"\s*:\s*(.*?)\s*}', response, re.IGNORECASE | re.DOTALL)
    if interests_match:
      sections['interests'] = interests_match.group(1).strip()
    
    data_lower = sections
  else:
    data_lower = {k.lower(): v for k, v in parsed_data.items()}
  
  # Helper to ensure we have clean strings
  def to_string(val):
    if isinstance(val, list):
      val = "\n".join(str(i) for i in val)
    s = str(val or "")
    s = re.sub(r'<[^>]*>', '', s)
    return s.strip()

  # Force summary to be a single unbroken paragraph
  def format_summary(text):
    text = to_string(text)
    # Replace all newlines with spaces to enforce single paragraph
    text = re.sub(r'\s+', ' ', text)
    return text.strip()
    
  # Force list sections to have double newlines (\n\n) between items
  def format_list_section(text):
    text = to_string(text)
    # Split by newlines, clean up empty lines
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    
    # Join with exactly two newlines (an empty line between each)
    return '\n\n'.join(lines)

  skills = format_list_section(data_lower.get('skills')) or cv_data.get('skills', '')
  experience = format_list_section(data_lower.get('experience')) or cv_data.get('experience', '')
  education = format_list_section(data_lower.get('education')) or cv_data.get('education', '')
  certificates = format_list_section(data_lower.get('certifications') or data_lower.get('certificates')) or cv_data.get('certificates', '')
  languages = format_list_section(data_lower.get('languages')) or cv_data.get('languages', '')
  interests = format_list_section(data_lower.get('interests')) or cv_data.get('interests', '')

  summary = format_summary(data_lower.get('summary')) or format_summary(cv_data.get('summary', ''))
  if not summary:
    summary = (
      "I am a dedicated professional with experience in "
      f"{experience[:100]}... "
      f"I have strong skills in {skills} and a solid academic foundation."
    )
  
  return {
    'name': cv_data['name'],
    'email': cv_data['email'],
    'phone': cv_data.get('phone', ''),
    'summary': summary,
    'skills': skills,
    'experience': experience,
    'education': education,
    'certificates': certificates,
    'languages': languages,
    'interests': interests,
    'styling': styling or {},
    'raw_content': response
  }

@login_required
def update_cv_content(request):
  """Save manual edits from the preview page to the session and database"""
  if request.method == 'POST':
    if 'generated_cv' not in request.session:
      return HttpResponse("No CV data found.", status=400)
      
    cv_data = request.session['generated_cv']
    editing_id = request.session.get('editing_cv_id')
    
    # Update text fields in session with safe defaults
    cv_data['name'] = request.POST.get('name', cv_data.get('name', ''))
    cv_data['email'] = request.POST.get('email', cv_data.get('email', ''))
    cv_data['phone'] = request.POST.get('phone', cv_data.get('phone', ''))
    cv_data['summary'] = request.POST.get('summary', cv_data.get('summary', ''))
    cv_data['skills'] = request.POST.get('skills', cv_data.get('skills', ''))
    cv_data['experience'] = request.POST.get('experience', cv_data.get('experience', ''))
    cv_data['education'] = request.POST.get('education', cv_data.get('education', ''))
    cv_data['certificates'] = request.POST.get('certificates', cv_data.get('certificates', ''))
    cv_data['languages'] = request.POST.get('languages', cv_data.get('languages', ''))
    cv_data['interests'] = request.POST.get('interests', cv_data.get('interests', ''))
    
    # Update styling (style and color)
    if 'styling' not in cv_data:
      cv_data['styling'] = {}
    cv_data['styling']['style'] = request.POST.get('style', cv_data['styling'].get('style', 'professional'))
    cv_data['styling']['colors'] = request.POST.get('color', cv_data['styling'].get('colors', 'blue'))
    
    request.session['generated_cv'] = cv_data
    request.session.modified = True
    
    # If we are editing a saved CV, update the database record too
    if editing_id:
      try:
        cv_obj = CV.objects.get(id=editing_id, user=request.user)
        cv_obj.name = cv_data['name']
        cv_obj.email = cv_data['email']
        cv_obj.phone = cv_data.get('phone', '')
        cv_obj.summary = cv_data['summary']
        cv_obj.skills = cv_data['skills']
        cv_obj.experience = cv_data['experience']
        cv_obj.education = cv_data['education']
        cv_obj.certificates = cv_data.get('certificates', '')
        cv_obj.languages = cv_data['languages']
        cv_obj.interests = cv_data['interests']
        cv_obj.style = cv_data['styling'].get('style', 'professional')
        cv_obj.color = cv_data['styling'].get('colors', 'blue')
        cv_obj.save()
      except CV.DoesNotExist:
        pass
    
    # Return to preview with styling data
    if request.POST.get('download_after_save') == 'true':
      try:
        pdf_content = generate_cv_pdf(cv_data)
        response = HttpResponse(pdf_content, content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{cv_data["name"].replace(" ", "_")}_CV.pdf"'
        return response
      except Exception as e:
        print(f"PDF Generation Error: {e}")
    
    return render(request, 'cvapp/cv_preview.html', {
      'cv_data': cv_data,
      'ai_used': True,
      'cv_colors': CV_COLORS,
      'cv_styles': CV_STYLES,
      'selected_styling': cv_data.get('styling', {})
    })
  return redirect('cv_builder_chatbot')

@login_required
def download_cv_pdf(request):
  """Generate and download CV as PDF"""
  if 'generated_cv' not in request.session:
    return HttpResponse("No CV data found. Please generate a CV first.", status=400)
  
  cv_data = request.session['generated_cv']
  
  try:
    pdf_content = generate_cv_pdf(cv_data)
    
    response = HttpResponse(pdf_content, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{cv_data["name"].replace(" ", "_")}_CV.pdf"'
    
    return response
  except Exception as e:
    return HttpResponse(f"Error generating PDF: {str(e)}", status=500)

@login_required
def cv_analyzer_upload(request):
  """CV Analysis page - Upload PDF and get AI-powered analysis"""
  cv_id = None

  if request.method == 'POST':
    form = CVAnalysisForm(request.POST, request.FILES)
    cv_id = request.POST.get('cv_id')
    if form.is_valid():
      try:
        # Extract text from PDF (optimized)
        pdf_file = request.FILES['cv_file']
        extracted_text = extract_text_from_pdf_optimized(pdf_file)
        cleaned_text = clean_extracted_text_optimized(extracted_text)

        # Parse text into components (optimized)
        cv_components = parse_cv_text_optimized(cleaned_text)

        # Debug logging for education detection
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"Cleaned text: {cleaned_text[:500]}...")
        logger.info(f"Parsed components: {cv_components}")
        logger.info(f"Education component: {cv_components.get('education', 'NOT FOUND')}")

        # Additional debug: check for education keywords in raw text
        education_keywords = ['education', 'degree', 'university', 'college', 'school', 'academic', 'bachelor', 'master', 'phd', 'diploma', 'certificate']
        found_keywords = [kw for kw in education_keywords if kw in cleaned_text.lower()]
        logger.info(f"Education keywords found in text: {found_keywords}")

        # Check if education section exists but is empty
        if 'education' in cv_components and not cv_components['education'].strip():
          logger.warning("Education key exists but is empty - parser may have detected header but no content")

        # Calculate score using existing ML pipeline
        score, feedback_details = calculate_cv_score(
          skills=cv_components.get('skills', ''),
          experience=cv_components.get('experience', ''),
          education=cv_components.get('education', ''),
          name=cv_components.get('name', 'Unknown'),
          email=cv_components.get('email', '')
        )

        # Generate AI feedback (optional - can be disabled for speed)
        feedback = None
        ai_feedback_enabled = request.POST.get('generate_ai_feedback') == 'on'
        if ai_feedback_enabled:
          try:
            feedback = generator_cv_feedback(cv_components, score)
          except Exception as e:
            feedback = f"AI feedback temporarily unavailable: {str(e)}"

        # Calculate percentages for template
        feedback_details_with_percentages = {}
        for section, details in feedback_details.items():
          percentage = (details['score'] / details['max_score'] * 100) if details['max_score'] > 0 else 0
          feedback_details_with_percentages[section] = {
            **details,
            'percentage': round(percentage, 1)
          }

        # Update an existing CV if cv_id is provided and belongs to the current user
        saved_cv = None
        if cv_id:
          try:
            saved_cv = CV.objects.get(pk=int(cv_id), user=request.user)
          except (CV.DoesNotExist, ValueError, TypeError):
            saved_cv = None

        # If no specific cv_id, check for duplicate by name and email
        if not saved_cv:
          extracted_name = cv_components.get('name', '').strip()
          extracted_email = cv_components.get('email', '').strip()
          
          if extracted_name and extracted_email:
            # Check if CV with same name and email already exists
            potential_duplicates = CV.objects.filter(
              user=request.user,
              name=extracted_name,
              email=extracted_email
            )
            if potential_duplicates.exists():
              saved_cv = potential_duplicates.first()

        if saved_cv:
          saved_cv.name = cv_components.get('name', saved_cv.name)
          saved_cv.email = cv_components.get('email', saved_cv.email)
          saved_cv.skills = cv_components.get('skills', '')
          saved_cv.experience = cv_components.get('experience', '')
          saved_cv.education = cv_components.get('education', '')
          saved_cv.certificates = cv_components.get('certificates', '')
          saved_cv.languages = cv_components.get('languages', '')
          saved_cv.interests = cv_components.get('interests', '')
          saved_cv.score = score
          saved_cv.ai_feedback = feedback
          saved_cv.save()
        else:
          saved_cv = CV.objects.create(
            user=request.user,
            name=cv_components.get('name', 'Unknown'),
            email=cv_components.get('email', ''),
            summary='',
            skills=cv_components.get('skills', ''),
            experience=cv_components.get('experience', ''),
            education=cv_components.get('education', ''),
            certificates=cv_components.get('certificates', ''),
            languages=cv_components.get('languages', ''),
            interests=cv_components.get('interests', ''),
            style='professional',
            color='blue',
            score=score,
            ai_feedback=feedback
          )

        context = {
          'form': form,
          'score': round(score, 1),
          'feedback': feedback,
          'feedback_details': feedback_details_with_percentages,
          'extracted_text': cleaned_text[:500] + '...' if len(cleaned_text) > 500 else cleaned_text,
          'cv_components': cv_components,
          'ai_feedback_enabled': ai_feedback_enabled,
          'cv': saved_cv,
          'cv_id': cv_id
        }

        return render(request, 'cvapp/cv_analysis_result.html', context)

      except Exception as e:
        context = {
          'form': form,
          'error': f"Error processing CV: {str(e)}"
        }
        return render(request, 'cvapp/cv_analyzer_upload.html', context)
  else:
    cv_id = request.GET.get('cv_id')
    form = CVAnalysisForm(initial={'cv_id': cv_id})

  return render(request, 'cvapp/cv_analyzer_upload.html', {'form': form, 'cv_id': cv_id})

def parse_cv_text(text):
  """Parse extracted CV text into components"""
  # Simple parsing logic - can be improved
  lines = text.split('\n')
  components = {
    'name': '',
    'email': '',
    'skills': '',
    'experience': '',
    'education': ''
  }
  
  current_section = None
  
  for line in lines:
    line = line.strip()
    if not line:
      continue
      
    # Detect sections
    if any(keyword in line.lower() for keyword in ['experience', 'work', 'employment']):
      current_section = 'experience'
      continue
    elif any(keyword in line.lower() for keyword in ['education', 'degree', 'university']):
      current_section = 'education'
      continue
    elif any(keyword in line.lower() for keyword in ['skills', 'technologies', 'competencies']):
      current_section = 'skills'
      continue
    elif '@' in line and '.' in line:
      components['email'] = line
      continue
    elif not components['name'] and len(line.split()) <= 4 and not any(char.isdigit() for char in line):
      components['name'] = line
      continue
      
    # Add content to current section
    if current_section and line:
      components[current_section] += line + '\n'
  
  # Clean up
  for key in components:
    components[key] = components[key].strip()
  
  return components

def register(request):
  if request.method == 'POST':
    form = UserCreationForm(request.POST)
    if form.is_valid():
      user = form.save()
      # login the user after registration
      auth_login(request, user)
      return redirect('dashboard')
  else:
    form = UserCreationForm()

  return render(request, 'register.html', {'form': form})

@login_required
def edit_cv(request, cv_id):
  """View to modify an existing CV using the preview interface"""
  cv = get_object_or_404(CV, id=cv_id, user=request.user)
  
  # Prepare data for preview page
  cv_data = {
    'id': cv.id,
    'name': cv.name,
    'email': cv.email,
    'phone': cv.phone or '',
    'summary': cv.summary or '',
    'skills': cv.skills,
    'experience': cv.experience,
    'education': cv.education,
    'certificates': cv.certificates or '',
    'languages': cv.languages or '',
    'interests': cv.interests or '',
    'styling': {'style': cv.style, 'colors': cv.color}
  }
  
  # Store in session so cv_preview.html can use it
  request.session['generated_cv'] = cv_data
  request.session['editing_cv_id'] = cv.id
  
  return render(request, 'cvapp/cv_preview.html', {
    'cv_data': cv_data,
    'ai_used': False,
    'cv_colors': CV_COLORS,
    'cv_styles': CV_STYLES,
    'selected_styling': cv_data['styling']
  })

@login_required
def view_cv(request, cv_id):
  """View a saved CV in the preview interface"""
  cv = get_object_or_404(CV, id=cv_id, user=request.user)
  
  cv_data = {
    'id': cv.id,
    'name': cv.name,
    'email': cv.email,
    'phone': cv.phone or '',
    'summary': cv.summary or '',
    'skills': cv.skills,
    'experience': cv.experience,
    'education': cv.education,
    'certificates': cv.certificates or '',
    'languages': cv.languages or '',
    'interests': cv.interests or '',
    'styling': {'style': cv.style, 'colors': cv.color}
  }
  
  request.session['generated_cv'] = cv_data
  request.session['editing_cv_id'] = cv.id
  
  return render(request, 'cvapp/cv_preview.html', {
    'cv_data': cv_data,
    'ai_used': False,
    'cv_colors': CV_COLORS,
    'cv_styles': CV_STYLES,
    'selected_styling': cv_data['styling']
  })

@login_required
def delete_cv(request, cv_id):
  """Delete a saved CV"""
  cv = get_object_or_404(CV, id=cv_id, user=request.user)
  if request.method == 'POST':
    cv.delete()
    return redirect('dashboard')
  
  return render(request, 'cvapp/cv_confirm_delete.html', {'cv': cv})

@login_required
def download_cv_pdf_from_saved(request, cv_id):
  """Generate and download a saved CV as PDF"""
  cv = get_object_or_404(CV, id=cv_id, user=request.user)
  
  cv_data = {
    'name': cv.name,
    'email': cv.email,
    'summary': cv.summary or '',
    'skills': cv.skills,
    'experience': cv.experience,
    'education': cv.education,
    'certificates': cv.certificates or '',
    'languages': cv.languages or '',
    'interests': cv.interests or '',
    'phone': cv.phone or '', 
    'styling': {'style': cv.style, 'colors': cv.color}
  }
  
  try:
    pdf_content = generate_cv_pdf(cv_data)
    response = HttpResponse(pdf_content, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{cv.name.replace(" ", "_")}_CV.pdf"'
    return response
  except Exception as e:
    return HttpResponse(f"Error generating PDF: {str(e)}", status=500)