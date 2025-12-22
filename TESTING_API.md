# Testing API with Images in FastAPI Docs

## Quick Guide: Testing with Images

### Method 1: Using the Helper Script (Easiest)

1. **Convert your image to base64:**
   ```bash
   python test_api_with_image.py path/to/your/image.jpg
   ```

2. **Copy the base64 string** that's printed

3. **Go to FastAPI docs**: `http://localhost:8000/docs`

4. **Test an endpoint**:
   - Click on an endpoint (e.g., `POST /api/v1/segmentation/infer`)
   - Click **"Try it out"**
   - Paste the base64 string into the `image_base64` field
   - Set `image_format` to `"png"` (or `"jpg"`)
   - Click **"Execute"**

5. **See the results** in the response section below!

### Method 2: Using File Upload Endpoint

1. **Go to**: `http://localhost:8000/docs`

2. **Find**: `POST /api/v1/upload`

3. **Click "Try it out"**

4. **Upload your image file** directly (no base64 needed!)

5. **Get base64 string** from response

6. **Use that base64** in other endpoints

### Method 3: Direct Python Test

Create `test_segmentation.py`:

```python
from utils.api_client import APIClient
import cv2

# Initialize client
client = APIClient(base_url="http://localhost:8000")

# Load image
image = cv2.imread("path/to/your/image.jpg")

# Run segmentation
print("Running segmentation...")
result = client.run_segmentation(image)

print(f"Found {len(result.get('masks', []))} masks")
print(f"Detections: {len(result.get('detections', []))}")
print(f"Job ID: {result.get('job_id')}")
```

Run it:
```bash
python test_segmentation.py
```

## Step-by-Step: Testing Segmentation

### 1. Prepare Your Image

```bash
# Convert image to base64
python test_api_with_image.py your_image.jpg
```

### 2. Open FastAPI Docs

Go to: `http://localhost:8000/docs`

### 3. Find Segmentation Endpoint

Look for: **`POST /api/v1/segmentation/infer`**

### 4. Test It

1. Click on the endpoint
2. Click **"Try it out"** button
3. You'll see a request body like this:
   ```json
   {
     "image_base64": "string",
     "image_format": "png"
   }
   ```
4. Paste your base64 string into `image_base64`
5. Keep `image_format` as `"png"` (or change to `"jpg"`)
6. Click **"Execute"**

### 5. View Results

You'll see:
- **Response code**: 200 (success)
- **Response body**: JSON with masks, detections, job_id
- **Response headers**: Content type, etc.

## Step-by-Step: Testing Color Analysis

### 1. First, Get a Boundary Image

You need a boundary ring image (extracted from a mask). You can:
- Use the mask extraction endpoint first
- Or use an existing boundary image

### 2. Convert Boundary Image

```bash
python test_api_with_image.py boundary_image.jpg
```

### 3. Test Color Analysis

1. Go to: `POST /api/v1/color/analyze`
2. Click **"Try it out"**
3. Paste base64 string into `boundary_image_base64`
4. For `skin_profile`, use `null` or `{}` (optional)
5. Click **"Execute"**

### 4. View Results

You'll get:
- `analysis_id`: Unique ID for this analysis
- `colors`: List of detected colors with percentages
- `pixel_map`: Dictionary mapping pixel coordinates to colors
- `status`: "completed"

## Example: Complete Workflow

### Step 1: Upload Image
```
POST /api/v1/upload
→ Upload image file
→ Get base64 string from response
```

### Step 2: Run Segmentation
```
POST /api/v1/segmentation/infer
→ Use base64 from step 1
→ Get masks and detections
```

### Step 3: Extract Boundary
```
POST /api/v1/mask/extract-boundary
→ Use mask and image from step 2
→ Get boundary ring image (base64)
```

### Step 4: Analyze Colors
```
POST /api/v1/color/analyze
→ Use boundary from step 3
→ Get color analysis results
```

## Tips for Testing

### 1. Use Small Images First
- Large images = very long base64 strings
- Start with small test images (e.g., 500x500px)
- Once it works, try larger images

### 2. Check Response Size
- FastAPI docs might truncate very large responses
- Use curl or Python client for full responses

### 3. View Images in Response
- Base64 images in responses can be viewed
- Copy base64 string
- Use: `data:image/png;base64,<your_base64_string>`
- Paste in browser address bar or use in `<img>` tag

### 4. Error Handling
- If you get errors, check:
  - Image format is correct
  - Base64 string is complete (not truncated)
  - API server is still running
  - Image size is reasonable

## Example Request Body

### Segmentation Request:
```json
{
  "image_base64": "iVBORw0KGgoAAAANSUhEUgAA...",
  "image_format": "png"
}
```

### Color Analysis Request:
```json
{
  "boundary_image_base64": "iVBORw0KGgoAAAANSUhEUgAA...",
  "skin_profile": null
}
```

### With Skin Profile:
```json
{
  "boundary_image_base64": "iVBORw0KGgoAAAANSUhEUgAA...",
  "skin_profile": {
    "mean_rgb": [180, 150, 120],
    "tol_rgb": [20, 20, 20],
    "mean_hsv": [30, 20, 70],
    "tol_hsv": [10, 10, 10]
  }
}
```

## Viewing Base64 Images

To view a base64 image from the API response:

1. **Copy the base64 string** from response
2. **Create HTML file**:
   ```html
   <!DOCTYPE html>
   <html>
   <body>
     <img src="data:image/png;base64,PASTE_BASE64_HERE" />
   </body>
   </html>
   ```
3. **Open in browser** to see the image

Or use Python:
```python
import base64
from PIL import Image
import io

# Base64 string from API
base64_str = "iVBORw0KGgoAAAANSUhEUgAA..."

# Decode and display
image_data = base64.b64decode(base64_str)
image = Image.open(io.BytesIO(image_data))
image.show()
```

## Troubleshooting

### Issue: "Base64 string too long"
**Solution**: Use smaller images or use file upload endpoint

### Issue: "Invalid image data"
**Solution**: 
- Make sure base64 string is complete
- Check image file is valid
- Try using file upload endpoint instead

### Issue: "Request timeout"
**Solution**: 
- Segmentation can take time for large images
- Use smaller images for testing
- Check API server logs

### Issue: "Can't see response"
**Solution**: 
- Response might be truncated in docs
- Use curl or Python client for full response
- Check browser console for errors

## Quick Test Commands

```bash
# Health check
curl http://localhost:8000/health

# Convert image
python test_api_with_image.py test.jpg

# Test with Python
python -c "from utils.api_client import APIClient; import cv2; c=APIClient(); img=cv2.imread('test.jpg'); print(c.run_segmentation(img))"
```

## Summary

✅ **FastAPI Docs**: `http://localhost:8000/docs` - Interactive testing  
✅ **Helper Script**: `python test_api_with_image.py image.jpg` - Get base64  
✅ **File Upload**: Use `/api/v1/upload` endpoint - No base64 needed  
✅ **Python Client**: Use `APIClient` - Easiest for automation  

Happy testing! 🚀

