"""
Simple example showing how to upload an image to Streamlit using base64

This script demonstrates the base64 API endpoint usage.
"""
import requests
import base64
import json

# API endpoint
API_URL = "http://localhost:8000/api/v1/upload-to-streamlit"

# Example 1: Upload from file
def upload_from_file(image_path: str):
    """Upload an image file by encoding it to base64"""
    print(f"Reading image from: {image_path}")
    
    # Read image file
    with open(image_path, "rb") as f:
        image_bytes = f.read()
    
    # Encode to base64
    image_base64 = base64.b64encode(image_bytes).decode('utf-8')
    
    # Determine format from extension
    ext = image_path.lower().split('.')[-1]
    format_map = {
        'jpg': 'jpg',
        'jpeg': 'jpg',
        'png': 'png',
        'bmp': 'bmp'
    }
    image_format = format_map.get(ext, 'png')
    
    # Prepare request payload
    payload = {
        "image_base64": image_base64,
        "auto_process": True,
        "image_format": image_format
    }
    
    print(f"Uploading to {API_URL}...")
    print(f"Image size: {len(image_bytes)} bytes")
    print(f"Base64 length: {len(image_base64)} characters")
    print(f"Format: {image_format}")
    
    # Send request
    response = requests.post(API_URL, json=payload)
    response.raise_for_status()
    
    result = response.json()
    print("\n✅ Success!")
    print(json.dumps(result, indent=2))
    
    return result


# Example 2: Upload from base64 string directly
def upload_from_base64_string(base64_string: str, image_format: str = "png"):
    """Upload an image directly from a base64 string"""
    
    # Remove data URL prefix if present (e.g., "data:image/png;base64,")
    if ',' in base64_string:
        base64_string = base64_string.split(',')[1]
    
    # Prepare request payload
    payload = {
        "image_base64": base64_string,
        "auto_process": True,
        "image_format": image_format
    }
    
    print(f"Uploading base64 string to {API_URL}...")
    print(f"Base64 length: {len(base64_string)} characters")
    print(f"Format: {image_format}")
    
    # Send request
    response = requests.post(API_URL, json=payload)
    response.raise_for_status()
    
    result = response.json()
    print("\n✅ Success!")
    print(json.dumps(result, indent=2))
    
    return result


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 2:
        print("Usage:")
        print("  python example_base64_upload.py <image_path>")
        print("\nExample:")
        print("  python example_base64_upload.py my_image.jpg")
        sys.exit(1)
    
    image_path = sys.argv[1]
    
    try:
        upload_from_file(image_path)
        print("\n💡 Next steps:")
        print("  1. Open Streamlit app at http://localhost:8501")
        print("  2. Click '🔄 Refresh & Load Images' button in sidebar")
        print("  3. Image will be automatically loaded and processed")
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API server.")
        print(f"   Make sure the API is running at {API_URL}")
        print("   Start it with: python -m api.main")
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

