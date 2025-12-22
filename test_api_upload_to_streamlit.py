"""
Test script for the /api/v1/upload-to-streamlit endpoint

This script can upload images in two ways:
1. From an image file (converts to base64 automatically)
2. From a text file containing base64 code (if file ends with .txt)

Usage:
    python test_api_upload_to_streamlit.py <image_path_or_base64_file>
    
Examples:
    python test_api_upload_to_streamlit.py test_image.jpg
    python test_api_upload_to_streamlit.py image_base64.txt
"""
import sys
import requests
import argparse
import base64
from pathlib import Path


def upload_image_to_streamlit(image_path: str, api_url: str = "http://localhost:8000", auto_process: bool = True):
    """
    Upload an image to Streamlit via API using base64 encoding
    
    Supports two modes:
    1. Image file: Reads image and converts to base64
    2. Text file (.txt): Reads base64 string directly from file
    
    Args:
        image_path: Path to the image file or base64 text file
        api_url: Base URL of the API server
        auto_process: Whether to automatically start processing (default: True)
    
    Returns:
        Response from the API
    """
    # Check if file exists
    if not Path(image_path).exists():
        raise FileNotFoundError(f"File not found: {image_path}")
    
    file_path = Path(image_path)
    
    # Check if it's a text file (base64 code)
    if file_path.suffix.lower() == '.txt':
        print(f"Detected text file - reading base64 code directly...")
        with open(image_path, "r", encoding="utf-8") as f:
            image_base64 = f.read().strip()
        
        # Remove any whitespace/newlines
        image_base64 = image_base64.replace('\n', '').replace('\r', '').replace(' ', '')
        
        # Remove data URL prefix if present (e.g., "data:image/png;base64,")
        if ',' in image_base64:
            image_base64 = image_base64.split(',')[-1]
        
        # Try to detect format from base64 or default to png
        image_format = 'png'  # Default
        # Could add format detection logic here if needed
    else:
        # Read image file and encode to base64
        print(f"Detected image file - converting to base64...")
        with open(image_path, "rb") as f:
            image_bytes = f.read()
            image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        # Determine image format from file extension
        ext = file_path.suffix.lower()
        format_map = {
            '.jpg': 'jpg',
            '.jpeg': 'jpg',
            '.png': 'png',
            '.bmp': 'bmp'
        }
        image_format = format_map.get(ext, 'png')
    
    # Prepare the request
    url = f"{api_url}/api/v1/upload-to-streamlit"
    
    payload = {
        "image_base64": image_base64,
        "auto_process": auto_process,
        "image_format": image_format
    }
    
    print(f"Uploading {image_path} to {url} (base64 encoded)...")
    response = requests.post(url, json=payload)
    response.raise_for_status()
    
    return response.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Upload image to Streamlit via API")
    parser.add_argument("image_path", help="Path to the image file")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API server URL")
    parser.add_argument("--no-auto-process", action="store_true", help="Don't auto-process the image")
    
    args = parser.parse_args()
    
    try:
        result = upload_image_to_streamlit(
            args.image_path,
            api_url=args.api_url,
            auto_process=not args.no_auto_process
        )
        
        print("\n✅ Success!")
        print(f"Status: {result.get('status')}")
        print(f"Message: {result.get('message')}")
        print(f"Filename: {result.get('filename')}")
        print(f"File path: {result.get('file_path')}")
        print(f"\n📝 Instructions:")
        print(f"   {result.get('instructions')}")
        print(f"\n💡 Next steps:")
        print(f"   1. Open your Streamlit app (usually at http://localhost:8501)")
        print(f"   2. The image will be automatically loaded and processing will start")
        print(f"   3. If the page doesn't refresh automatically, click the refresh button")
        
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API server.")
        print(f"   Make sure the API is running at {args.api_url}")
        print(f"   Start it with: python -m api.main")
        sys.exit(1)
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP Error: {e}")
        if e.response is not None:
            print(f"   Response: {e.response.text}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)

