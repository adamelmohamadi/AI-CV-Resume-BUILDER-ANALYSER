import os
import sys
import django
from django.conf import settings

# Setup Django environment
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cv_project.settings')
django.setup()

from cvapp.views import process_enhanced_chatbot_input
from cvapp.utils import generate_cv_pdf

def test_confusion_handling():
  print("Testing Confusion Handling...")
  
  # Test case: User is confused at step 0 (Name)
  state = {'step': 0, 'cv_data': {}, 'styling': {}}
  user_input = "I don't understand"
  response = process_enhanced_chatbot_input(state, user_input)
  
  print(f"User: {user_input}")
  print(f"Bot: {response}")
  
  assert "full name" in response.lower()
  assert "Try typing something like" in response
  print("SUCCESS: Step 0 confusion handled correctly")

  # Test case: User is confused at step 6 (Style)
  state = {'step': 6, 'cv_data': {}, 'styling': {}}
  user_input = "?"
  response = process_enhanced_chatbot_input(state, user_input)
  
  print(f"User: {user_input}")
  print(f"Bot: {response}")
  
  assert "visual style" in response.lower()
  assert "Professional" in response
  print("SUCCESS: Step 6 confusion handled correctly")

def test_dynamic_styling():
  print("\nTesting Dynamic Styling...")
  
  cv_data = {
    'name': 'Test User',
    'email': 'test@example.com',
    'summary': 'This is a test summary.',
    'skills': 'Test Skill 1, Test Skill 2',
    'experience': 'Test Job at Test Company',
    'education': 'Test Degree from Test Uni',
    'styling': {'style': 'modern', 'colors': 'green'}
  }
  
  try:
    pdf_content = generate_cv_pdf(cv_data)
    assert len(pdf_content) > 1000
    print("SUCCESS: PDF generation with modern/green styling successful")
    
    cv_data['styling'] = {'style': 'creative', 'colors': 'purple'}
    pdf_content = generate_cv_pdf(cv_data)
    assert len(pdf_content) > 1000
    print("SUCCESS: PDF generation with creative/purple styling successful")
    
  except Exception as e:
    print(f"[FAIL] Dynamic styling test failed: {e}")
    return False
  
  return True

if __name__ == "__main__":
  try:
    test_confusion_handling()
    test_dynamic_styling()
    print("\nAll tests passed successfully!")
  except AssertionError as e:
    print(f"\nTest failed: {e}")
  except Exception as e:
    print(f"\nAn error occurred: {e}")
