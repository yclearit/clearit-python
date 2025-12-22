"""
Helper script to convert image to base64 for API testing
Accepts base64 image string directly or fetches from database URL
Run this to get base64 string you can paste into FastAPI docs
"""
import cv2
import base64
import io
from PIL import Image
import sys
import requests
from urllib.parse import urlparse

def is_url(path: str) -> bool:
    """Check if the given path is a URL"""
    try:
        result = urlparse(path)
        return all([result.scheme, result.netloc])
    except:
        return False

def is_base64_string(s: str) -> bool:
    """Check if string looks like a base64 encoded string"""
    if not s or len(s) < 10:
        return False
    # Base64 strings typically contain A-Z, a-z, 0-9, +, /, and = for padding
    try:
        # Try to decode a sample to verify it's valid base64
        base64.b64decode(s[:100] + '==', validate=True)
        return True
    except:
        return False

def fetch_base64_from_url(url: str) -> str:
    """Fetch base64 string from a database URL"""
    try:
        print(f"Fetching base64 string from database URL: {url}")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        content = response.text.strip()
        
        # Remove any whitespace/newlines
        content = content.replace('\n', '').replace('\r', '').replace(' ', '')
        
        # Remove data URL prefix if present (e.g., "data:image/png;base64,")
        if ',' in content:
            content = content.split(',')[-1]
        
        # Validate it's base64
        if not is_base64_string(content):
            print("Warning: Content from URL doesn't appear to be valid base64")
        
        return content
    except requests.exceptions.RequestException as e:
        print(f"Error fetching from URL: {str(e)}")
        return None
    except Exception as e:
        print(f"Error processing URL content: {str(e)}")
        return None

def normalize_base64_string(base64_str: str) -> str:
    """Normalize base64 string by removing whitespace and data URL prefix"""
    # Remove any whitespace/newlines
    normalized = base64_str.replace('\n', '').replace('\r', '').replace(' ', '')
    
    # Remove data URL prefix if present (e.g., "data:image/png;base64,")
    if ',' in normalized:
        normalized = normalized.split(',')[-1]
    
    return normalized

def image_to_base64(image_path: str) -> str:
    """Convert image file to base64 string for API"""
    try:
        # Read image
        img = cv2.imread(image_path)
        if img is None:
            print(f"Error: Could not read image from {image_path}")
            return None
        
        # Convert BGR to RGB for PIL
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(img_rgb)
        
        # Convert to base64
        buffer = io.BytesIO()
        pil_image.save(buffer, format="PNG")
        img_str = base64.b64encode(buffer.getvalue()).decode()
        
        return img_str
    except Exception as e:
        print(f"Error converting image: {str(e)}")
        return None

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_api_with_image.py <base64_string_or_url_or_image_path>")
        print("\nExamples:")
        print("  python test_api_with_image.py \"iVBORw0KGgoAAAANS...\"  # Direct base64 string")
        print("  python test_api_with_image.py https://example.com/db/base64-endpoint  # Database URL")
        print("  python test_api_with_image.py test_image.jpg  # Image file (converts to base64)")
        print("\nThis will output a base64 string you can copy into FastAPI docs")
        sys.exit(1)
    
    input_arg = sys.argv[1]
    base64_str = None
    
    # Check if it's a URL
    if is_url(input_arg):
        print("Detected URL - fetching base64 string from database URL...")
        base64_str = fetch_base64_from_url(input_arg)
    elif is_base64_string(input_arg):
        # It's a base64 string directly
        print("Detected base64 string - normalizing...")
        base64_str = normalize_base64_string(input_arg)
    else:
        # Assume it's an image file path
        print("Detected image file - converting to base64...")
        base64_str = image_to_base64(input_arg)
    
    if base64_str:
        print("\n" + "="*80)
        print("BASE64 IMAGE STRING (copy this):")
        print("="*80)
        print(base64_str)
        print("="*80)
        print(f"\nBase64 string size: {len(base64_str)} characters")
        print("\nTo use in FastAPI docs:")
        print("1. Go to http://localhost:8000/docs")
        print("2. Find the endpoint you want to test")
        print("3. Click 'Try it out'")
        print("4. Paste the base64 string into the 'image_base64' field")
        print("5. Click 'Execute'")
        print("\nNote: For large images, the base64 string might be very long!")
    else:
        print("Failed to process input")

