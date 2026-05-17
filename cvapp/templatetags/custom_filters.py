from django import template

register = template.Library()

@register.filter
def get_item(dictionary, key):
    if hasattr(dictionary, 'get'):
        return dictionary.get(key)
    return None

@register.filter
def parse_items_as_list(text):
    """
    Parse text into a list of items. Handles both newline and comma-separated formats.
    Cleans up whitespace and removes empty items.
    """
    if not text:
        return []
    
    # Try to split by newlines first (more structured)
    items = text.split('\n')
    
    # If only one item and it contains commas, split by commas instead
    if len(items) == 1 and ',' in text:
        items = text.split(',')
    
    # Clean up items
    cleaned = []
    for item in items:
        item = item.strip()
        # Remove common bullet points
        if item.startswith('- '):
            item = item[2:].strip()
        elif item.startswith('• '):
            item = item[2:].strip()
        elif item.startswith('* '):
            item = item[2:].strip()
        
        if item:  # Only add non-empty items
            cleaned.append(item)
    
    return cleaned

@register.filter
def format_skills(text):
    """
    Format skills as a professional comma-separated list with proper styling.
    """
    items = text.split('\n') if '\n' in text else text.split(',')
    cleaned = []
    
    for item in items:
        item = item.strip()
        # Remove bullets
        if item.startswith(('- ', '• ', '* ')):
            item = item[2:].strip()
        if item:
            cleaned.append(item)
    
    return ', '.join(cleaned)

@register.filter
def format_interests(text):
    """
    Format interests as a professional comma-separated list.
    """
    items = text.split('\n') if '\n' in text else text.split(',')
    cleaned = []
    
    for item in items:
        item = item.strip()
        # Remove bullets
        if item.startswith(('- ', '• ', '* ')):
            item = item[2:].strip()
        if item:
            cleaned.append(item)
    
    return ', '.join(cleaned)
