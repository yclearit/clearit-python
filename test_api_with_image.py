"""
test_api_with_image.py - Image to Base64 Converter and API Testing Tool

This script provides multiple ways to work with base64-encoded images for API testing:
1. Convert local image files to base64 strings
2. Fetch base64 strings from database URLs
3. Accept base64 strings directly (via command-line or stdin)
4. Call the API directly with base64 images

The script is designed to handle long base64 strings that exceed Windows command-line
length limits by supporting stdin input and direct API calls.

USAGE MODES:
------------

1. Convert Image File to Base64:
   python test_api_with_image.py image.jpg
   python test_api_with_image.py image.png --format png

2. Fetch Base64 from Database URL:
   python test_api_with_image.py https://api.example.com/image/base64
   python test_api_with_image.py https://api.example.com/image/base64 --api-call

3. Read Base64 from Stdin (Recommended for Long Strings):
   python test_api_with_image.py --stdin
   python test_api_with_image.py --stdin --api-call

4. Direct Base64 String (Short strings only):
   python test_api_with_image.py "iVBORw0KGgoAAAANS..."

5. Call API Directly (Bypasses Command-Line Length Limits):
   python test_api_with_image.py --stdin --api-call
   python test_api_with_image.py https://api.example.com/base64 --api-call
   python test_api_with_image.py image.jpg --api-call

COMMAND-LINE OPTIONS:
--------------------

  input                    Base64 string, URL, or image file path (optional if using --stdin)
  --stdin                  Read base64 string from stdin (use for long strings)
  --api-call               Call the API directly instead of just outputting base64
  --api-url URL            API server URL (default: http://localhost:8000)
  --endpoint PATH          API endpoint path (default: /api/v1/upload-to-streamlit)
  --format FORMAT          Image format: png, jpg, jpeg, bmp (default: png)
  --no-auto-process        Don't automatically start processing after upload

EXAMPLES:
---------

  # Convert image and output base64 string:
  python test_api_with_image.py photo.jpg

  # Fetch from database URL and call API:
  python test_api_with_image.py https://db.example.com/api/image/123 --api-call

  # Read long base64 string from stdin and call API:
  python test_api_with_image.py --stdin --api-call
  # Then paste your base64 string and press Ctrl+Z (Windows) or Ctrl+D (Linux/Mac)

  # Use custom API endpoint:
  python test_api_with_image.py image.jpg --api-call --endpoint /api/v1/upload

  # Specify image format:
  python test_api_with_image.py image.jpg --format jpg --api-call

TROUBLESHOOTING:
---------------

  "Input line is too long" error:
    - Use --stdin flag to read from stdin instead of command-line
    - Use --api-call to send directly to API (bypasses command-line limits)
    - Use database URL instead of passing string directly

  API connection errors:
    - Ensure API server is running at the specified URL
    - Check --api-url parameter matches your API server
    - Verify network connectivity

  Invalid base64 errors:
    - Ensure base64 string is complete and valid
    - Remove any data URL prefixes (e.g., "data:image/png;base64,")
    - Check for extra whitespace or newlines

API ENDPOINT:
-------------

  Default endpoint: POST /api/v1/upload-to-streamlit
  
  Request body:
  {
    "image_base64": "base64_encoded_string",
    "auto_process": true,
    "image_format": "png"
  }
  
  Response:
  {
    "status": "success",
    "message": "Image uploaded successfully...",
    "file_path": "/path/to/saved/image.png",
    "filename": "upload_20231204_123456.png"
  }

REQUIREMENTS:
-------------

  - opencv-python (cv2)
  - Pillow (PIL)
  - requests
  - Python 3.7+

AUTHOR:
-------

  Part of the ClearIt Python project
  Repository: https://github.com/yclearit/clearit-python
"""
import cv2
import base64
import io
from PIL import Image
import sys
import requests
from urllib.parse import urlparse
import argparse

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
    """
    Fetch base64 string from a database URL endpoint.
    
    Args:
        url: HTTP/HTTPS URL that returns base64-encoded image string
        
    Returns:
        Normalized base64 string (whitespace removed, data URL prefix stripped)
        Returns None on error
    """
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

def read_from_stdin() -> str:
    """
    Read base64 string from stdin (for long strings that exceed command-line limits).
    
    This function reads from standard input, which allows handling very long base64
    strings without hitting Windows command-line length limits (8191 characters).
    
    Usage:
        On Windows: Paste string, then press Ctrl+Z followed by Enter
        On Linux/Mac: Paste string, then press Ctrl+D
    
    Returns:
        Normalized base64 string (whitespace removed, data URL prefix stripped)
        Returns None if stdin is empty or on error
    """
    try:
        print("Reading base64 string from stdin...")
        print("(Paste your base64 string and press Ctrl+Z then Enter on Windows, or Ctrl+D on Linux/Mac)")
        content = sys.stdin.read().strip()
        if not content:
            return None
        return normalize_base64_string(content)
    except Exception as e:
        print(f"Error reading from stdin: {str(e)}")
        return None

def call_api_directly(base64_str: str, api_url: str = "http://localhost:8000", 
                      endpoint: str = "/api/v1/upload-to-streamlit",
                      image_format: str = "png", auto_process: bool = True):
    """
    Call the API directly with the base64 string.
    
    This function sends the base64-encoded image directly to the API endpoint,
    bypassing command-line length limits. It's the recommended method for
    handling long base64 strings.
    
    Args:
        base64_str: Base64-encoded image string
        api_url: Base URL of the API server (default: http://localhost:8000)
        endpoint: API endpoint path (default: /api/v1/upload-to-streamlit)
        image_format: Image format - png, jpg, jpeg, or bmp (default: png)
        auto_process: Whether to automatically start processing (default: True)
        
    Returns:
        API response as dictionary, or None on error
        
    Raises:
        Prints error messages but doesn't raise exceptions (returns None on error)
    """
    try:
        url = f"{api_url}{endpoint}"
        payload = {
            "image_base64": base64_str,
            "auto_process": auto_process,
            "image_format": image_format
        }
        
        print(f"\nCalling API endpoint: {url}")
        print(f"Base64 string length: {len(base64_str)} characters")
        print(f"Image format: {image_format}")
        
        response = requests.post(url, json=payload, timeout=60)
        response.raise_for_status()
        
        result = response.json()
        print("\n✅ API call successful!")
        print(f"Status: {result.get('status', 'unknown')}")
        print(f"Message: {result.get('message', 'No message')}")
        if 'file_path' in result:
            print(f"File path: {result.get('file_path')}")
        if 'filename' in result:
            print(f"Filename: {result.get('filename')}")
        
        return result
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API server.")
        print(f"   Make sure the API is running at {api_url}")
        return None
    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP Error: {e}")
        if e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"   Details: {error_detail}")
            except:
                print(f"   Response: {e.response.text}")
        return None
    except Exception as e:
        print(f"❌ Unexpected error: {str(e)}")
        return None

def image_to_base64(image_path: str) -> str:
    """
    Convert image file to base64 string for API usage.
    
    Supported image formats: PNG, JPEG, JPG, BMP (via OpenCV)
    
    Args:
        image_path: Path to the image file
        
    Returns:
        Base64-encoded string of the image (PNG format)
        Returns None if file cannot be read or converted
    """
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
    parser = argparse.ArgumentParser(
        description="Convert image to base64 or fetch from URL for API testing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Read from stdin (recommended for long base64 strings):
  python test_api_with_image.py --stdin
  
  # Fetch from database URL:
  python test_api_with_image.py https://example.com/db/base64-endpoint
  
  # Convert image file to base64:
  python test_api_with_image.py test_image.jpg
  
  # Call API directly (avoids command-line length limits):
  python test_api_with_image.py --stdin --api-call
  
  # Use database URL and call API:
  python test_api_with_image.py https://example.com/db/base64-endpoint --api-call
        """
    )
    parser.add_argument("input", nargs="?", help="Base64 string, URL, or image file path")
    parser.add_argument("--stdin", action="store_true", 
                       help="Read base64 string from stdin (use this for long strings)")
    parser.add_argument("--api-call", action="store_true",
                       help="Call the API directly instead of just outputting base64 string")
    parser.add_argument("--api-url", default="http://localhost:8000",
                       help="API server URL (default: http://localhost:8000)")
    parser.add_argument("--endpoint", default="/api/v1/upload-to-streamlit",
                       help="API endpoint (default: /api/v1/upload-to-streamlit)")
    parser.add_argument("--format", default="png", choices=["png", "jpg", "jpeg", "bmp"],
                       help="Image format (default: png)")
    parser.add_argument("--no-auto-process", action="store_true",
                       help="Don't auto-process the image")
    
    args = parser.parse_args()
    
    base64_str = None
    
    # Handle stdin input (for long base64 strings)
    if args.stdin:
        base64_str = read_from_stdin()
    elif args.input:
        input_arg = args.input
        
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
    else:
        parser.print_help()
        sys.exit(1)
    
    if not base64_str:
        print("❌ Failed to process input")
        sys.exit(1)
    
    # If --api-call flag is set, call the API directly
    if args.api_call:
        call_api_directly(
            base64_str,
            api_url=args.api_url,
            endpoint=args.endpoint,
            image_format=args.format,
            auto_process=not args.no_auto_process
        )
    else:
        # Otherwise, just output the base64 string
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
        print("\n💡 Tip: For long base64 strings, use --stdin --api-call to call API directly!")
        print("   Example: python test_api_with_image.py --stdin --api-call")

