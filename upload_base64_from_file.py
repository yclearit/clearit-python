"""
Upload base64 image code from a text file to Streamlit

This script reads base64-encoded image data from a .txt file and sends it
directly to the Streamlit upload API endpoint.

Usage:
    python upload_base64_from_file.py <base64_file.txt> [--format png]
    
Example:
    python upload_base64_from_file.py my_image_base64.txt
    python upload_base64_from_file.py my_image_base64.txt --format jpg
"""
import sys
import requests
import argparse
import json
from pathlib import Path


def upload_base64_from_file(base64_file: str, api_url: str = "http://localhost:8000", 
                            image_format: str = "png", auto_process: bool = True):
    """
    Read base64 string from a text file and upload to Streamlit API
    
    Args:
        base64_file: Path to text file containing base64-encoded image
        api_url: Base URL of the API server
        image_format: Image format (png, jpg, jpeg, bmp)
        auto_process: Whether to automatically start processing
    
    Returns:
        Response from the API
    """
    # Check if file exists
    if not Path(base64_file).exists():
        raise FileNotFoundError(f"Base64 file not found: {base64_file}")
    
    # Read base64 string from file
    print(f"Reading base64 from: {base64_file}")
    with open(base64_file, "r", encoding="utf-8") as f:
        base64_string = f.read().strip()
    
    # Remove any whitespace/newlines
    base64_string = base64_string.replace('\n', '').replace('\r', '').replace(' ', '')
    
    # Remove data URL prefix if present (e.g., "data:image/png;base64,")
    if ',' in base64_string:
        base64_string = base64_string.split(',')[-1]
    
    if not base64_string:
        raise ValueError("Base64 string is empty in the file")
    
    print(f"Base64 string length: {len(base64_string)} characters")
    print(f"Image format: {image_format}")
    
    # Prepare the request
    url = f"{api_url}/api/v1/upload-to-streamlit"
    
    payload = {
        "image_base64": base64_string,
        "auto_process": auto_process,
        "image_format": image_format
    }
    
    print(f"Uploading to {url}...")
    response = requests.post(url, json=payload)
    response.raise_for_status()
    
    return response.json()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Upload base64 image code from text file to Streamlit",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python upload_base64_from_file.py image_base64.txt
  python upload_base64_from_file.py image_base64.txt --format jpg
  python upload_base64_from_file.py image_base64.txt --api-url http://localhost:8000
        """
    )
    parser.add_argument("base64_file", help="Path to text file containing base64-encoded image")
    parser.add_argument("--api-url", default="http://localhost:8000", help="API server URL")
    parser.add_argument("--format", default="png", choices=["png", "jpg", "jpeg", "bmp"],
                       help="Image format (default: png)")
    parser.add_argument("--no-auto-process", action="store_true", 
                       help="Don't auto-process the image")
    
    args = parser.parse_args()
    
    try:
        result = upload_base64_from_file(
            args.base64_file,
            api_url=args.api_url,
            image_format=args.format,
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
        print(f"   2. Click '🔄 Refresh & Load Images' button in the sidebar")
        print(f"   3. The image will be automatically loaded and processing will start")
        
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to API server.")
        print(f"   Make sure the API is running at {args.api_url}")
        print(f"   Start it with: python -m api.main")
        sys.exit(1)
    except FileNotFoundError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except ValueError as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
    except requests.exceptions.HTTPError as e:
        print(f"❌ HTTP Error: {e}")
        if e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"   Details: {json.dumps(error_detail, indent=2)}")
            except:
                print(f"   Response: {e.response.text}")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

