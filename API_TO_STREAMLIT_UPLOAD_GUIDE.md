# API to Streamlit Auto-Upload Guide

This guide explains how to use the new API endpoint that automatically uploads images to Streamlit and starts processing.

## Overview

The `/api/v1/upload-to-streamlit` endpoint allows you to upload an image via API, and Streamlit will automatically detect, load, and process it without requiring manual file upload.

## How It Works

1. **API Endpoint**: Accepts an image file via POST request
2. **Shared Directory**: Saves the image to a shared directory (`tempdir/streamlit_uploads/`)
3. **Streamlit Detection**: Streamlit checks this directory on each page load/refresh
4. **Auto-Load**: When a new image is detected, Streamlit automatically loads it
5. **Auto-Process**: Processing starts automatically (segmentation, mask extraction, etc.)

## API Endpoint

### POST `/api/v1/upload-to-streamlit`

**Request:**
- Method: `POST`
- Content-Type: `application/json`
- Body (JSON):
  ```json
  {
    "image_base64": "base64_encoded_image_string",
    "auto_process": true,
    "image_format": "png"
  }
  ```
- Parameters:
  - `image_base64` (required): Base64-encoded image string
  - `auto_process` (optional, default: `true`): Whether to automatically start processing
  - `image_format` (optional, default: `"png"`): Image format - "png", "jpg", "jpeg", or "bmp"

**Response:**
```json
{
  "status": "success",
  "message": "Image uploaded successfully. Streamlit will automatically load and process it.",
  "file_path": "/tmp/streamlit_uploads/upload_20231204_123456_789012.png",
  "filename": "upload_20231204_123456_789012.png",
  "auto_process": true,
  "instructions": "The image has been saved and Streamlit will detect it on the next page refresh."
}
```

**Note:** There's also a legacy endpoint `/api/v1/upload-to-streamlit-file` that accepts multipart/form-data file uploads for backward compatibility.

## Usage Examples

### 1. Using Python `requests`

```python
import requests
import base64

url = "http://localhost:8000/api/v1/upload-to-streamlit"

# Read and encode image to base64
with open("my_image.jpg", "rb") as f:
    image_bytes = f.read()
    image_base64 = base64.b64encode(image_bytes).decode('utf-8')

# Send request
payload = {
    "image_base64": image_base64,
    "auto_process": True,
    "image_format": "jpg"
}

response = requests.post(url, json=payload)
result = response.json()
print(result)
```

### 2. Using cURL

```bash
# First, encode image to base64 (on Linux/Mac)
IMAGE_B64=$(base64 -w 0 my_image.jpg)

# Then send request
curl -X POST "http://localhost:8000/api/v1/upload-to-streamlit" \
  -H "Content-Type: application/json" \
  -d "{\"image_base64\": \"$IMAGE_B64\", \"auto_process\": true, \"image_format\": \"jpg\"}"
```

### 3. Using the Test Script

```bash
python test_api_upload_to_streamlit.py my_image.jpg
```

### 4. Using JavaScript/Fetch

```javascript
// Convert file to base64
const fileInput = document.querySelector('input[type="file"]');
const file = fileInput.files[0];

const reader = new FileReader();
reader.onload = function(e) {
    const base64String = e.target.result.split(',')[1]; // Remove data:image/...;base64, prefix
    
    fetch('http://localhost:8000/api/v1/upload-to-streamlit', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            image_base64: base64String,
            auto_process: true,
            image_format: file.name.split('.').pop().toLowerCase()
        })
    })
    .then(response => response.json())
    .then(data => console.log(data));
};

reader.readAsDataURL(file);
```

## Workflow

1. **Start the API server:**
   ```bash
   python -m api.main
   ```
   API will run on `http://localhost:8000`

2. **Start the Streamlit app:**
   ```bash
   streamlit run app.py
   ```
   Streamlit will run on `http://localhost:8501`

3. **Upload image via API:**
   ```bash
   python test_api_upload_to_streamlit.py path/to/image.jpg
   ```

4. **View in Streamlit:**
   - Open `http://localhost:8501` in your browser
   - The image will be automatically loaded
   - Processing will start automatically
   - If the page doesn't refresh automatically, click the refresh button

## Technical Details

### Shared Directory Location

- **Windows**: `%TEMP%\streamlit_uploads\`
- **Linux/Mac**: `/tmp/streamlit_uploads/`

The directory is automatically created if it doesn't exist.

### File Naming

Uploaded files are named with a timestamp to ensure uniqueness:
- Format: `upload_YYYYMMDD_HHMMSS_microseconds.extension`
- Example: `upload_20231204_123456_789012.png`

### Metadata Files

Each upload creates a `.meta` file containing:
- Filename
- File path
- Timestamp
- Auto-process flag
- Status (pending/processed)

### Processing Status

- **Pending**: Image uploaded but not yet processed by Streamlit
- **Processed**: Image has been loaded and processed by Streamlit

## Troubleshooting

### Image not appearing in Streamlit

1. **Check API is running:**
   ```bash
   curl http://localhost:8000/health
   ```

2. **Check shared directory:**
   - Verify files exist in the shared directory
   - Check metadata files are present

3. **Refresh Streamlit:**
   - Click the refresh button in Streamlit
   - Or press `R` in the Streamlit app

4. **Check Streamlit console:**
   - Look for error messages in the Streamlit terminal

### API Connection Errors

- Ensure the API server is running on port 8000
- Check firewall settings
- Verify CORS is enabled (should be enabled by default)

### File Not Found Errors

- Ensure the image file exists and is readable
- Check file permissions
- Verify the file is a valid image format (jpg, jpeg, png, bmp)

## Notes

- Images are stored in the system temp directory and may be cleaned up by the OS
- Each image is processed only once (tracked by filename)
- Multiple images can be queued; Streamlit processes them one at a time
- The manual file uploader still works alongside the API upload feature

