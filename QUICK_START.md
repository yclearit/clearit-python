# Quick Start Guide: Modular API Architecture

## Overview

This guide helps you get started with the new modular API architecture. The system is designed to keep interactive features smooth while making heavy processing scalable.

## Installation

### 1. Install API Dependencies

```bash
pip install -r requirements_api.txt
```

This installs:
- FastAPI (API framework)
- Uvicorn (ASGI server)
- Requests (HTTP client)
- WebSockets (real-time communication)

### 2. Verify Installation

```bash
python -c "import fastapi, uvicorn, requests; print('✅ All dependencies installed')"
```

## Running the System

### Option 1: Run API Server Separately (Recommended)

**Terminal 1 - Start API Server:**
```bash
cd c:\Users\devsp\Downloads\cursor\clearit-python
python -m api.main
```

You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://0.0.0.0:8000
```

**Terminal 2 - Start Streamlit App:**
```bash
cd c:\Users\devsp\Downloads\cursor\clearit-python
streamlit run app.py
```

### Option 2: Test API Only

```bash
# Start API server
python -m api.main

# In another terminal, test the API
curl http://localhost:8000/health
```

## Testing the API

### 1. Health Check

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "services": {
    "segmentation": "operational",
    "color_analysis": "operational",
    "mask_processing": "operational"
  }
}
```

### 2. Test Segmentation (Python)

```python
from utils.api_client import APIClient
import cv2

# Initialize client
client = APIClient(base_url="http://localhost:8000")

# Load test image
image = cv2.imread("path/to/test_image.jpg")

# Run segmentation
result = client.run_segmentation(image)
print(f"Found {len(result.get('masks', []))} masks")
```

### 3. Test Color Analysis (Python)

```python
from utils.api_client import APIClient
import cv2

client = APIClient()

# Load boundary image
boundary = cv2.imread("path/to/boundary.jpg")

# Analyze colors
result = client.analyze_colors(boundary)
print(f"Detected {len(result['colors'])} colors")
print(f"Pixel map has {len(result['pixel_map_tuples'])} pixels")
```

## Integration with Streamlit

### Step 1: Add API Client to Your App

At the top of `app.py`, add:

```python
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client (add to session state or global)
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")
```

### Step 2: Replace Direct Calls with API Calls

**Before (Direct):**
```python
inference_result = inference_engine.run_inference(edited_img)
```

**After (API):**
```python
try:
    inference_result = st.session_state.api_client.run_segmentation(edited_img)
    # Process masks from result['masks']
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
```

### Step 3: Implement Pixel Highlighting

**After color analysis:**
```python
# Store pixel map
result = st.session_state.api_client.analyze_colors(boundary_image)
st.session_state.pixel_classifications = result['pixel_map_tuples']
st.session_state.detected_colors_working = result['colors']
```

**When user clicks color:**
```python
# Get pixels for selected color
color_name = working_colors[highlighted_color_idx]['color']
pixels = PixelHighlighter.get_pixels_for_color(
    st.session_state.pixel_classifications,
    color_name
)

# Highlight on image
highlighted_img = PixelHighlighter.highlight_pixels(
    st.session_state.working_img.copy(),
    pixels,
    highlight_color=(0, 0, 255),  # Red
    fade_non_highlighted=True
)

# Display
st.image(cv2.cvtColor(highlighted_img, cv2.COLOR_BGR2RGB))
```

## Architecture Benefits

### ✅ Scalability
- Run API server on powerful machine
- Run Streamlit on any machine
- Scale API workers independently

### ✅ Maintainability
- Clear separation: UI vs Processing
- Easy to test each service
- Simple to update implementations

### ✅ Performance
- Heavy processing on backend
- Interactive features stay responsive
- Client-side highlighting is instant

## Common Issues & Solutions

### Issue: "Connection refused" when calling API

**Solution:**
1. Check API server is running: `curl http://localhost:8000/health`
2. Verify port 8000 is not in use
3. Check firewall settings

### Issue: "Module not found" errors

**Solution:**
```bash
# Install all dependencies
pip install -r requirements_api.txt

# Verify Python path
python -c "import sys; print(sys.path)"
```

### Issue: API calls are slow

**Solution:**
1. Check API server logs for errors
2. Verify model is loaded correctly
3. Consider adding caching (Redis)
4. Use async API calls in Streamlit

### Issue: Pixel highlighting not working

**Solution:**
1. Verify `pixel_classifications` is stored in session state
2. Check pixel coordinates are within image bounds
3. Ensure color names match exactly

## Next Steps

1. ✅ **Test API endpoints** - Verify all services work
2. ✅ **Integrate gradually** - Replace one feature at a time
3. ✅ **Add error handling** - Handle API failures gracefully
4. ✅ **Add caching** - Cache results for better performance
5. ✅ **Deploy services** - Use Docker for production

## File Structure

```
clearit-python/
├── api/
│   ├── __init__.py
│   └── main.py              # FastAPI application
├── services/
│   ├── __init__.py
│   ├── segmentation_service.py
│   ├── color_analysis_service.py
│   ├── mask_processing_service.py
│   └── websocket_service.py
├── utils/
│   ├── api_client.py        # HTTP client
│   └── pixel_highlighting.py
├── app.py                   # Streamlit app (your existing file)
├── ARCHITECTURE.md          # Detailed architecture
├── INTEGRATION_EXAMPLE.md   # Code examples
├── SOLUTION_SUMMARY.md      # Solution overview
└── QUICK_START.md           # This file
```

## Support

- Check `ARCHITECTURE.md` for design details
- See `INTEGRATION_EXAMPLE.md` for code examples
- Read `SOLUTION_SUMMARY.md` for answers to your questions

## Production Deployment

For production, consider:

1. **Use environment variables** for API URLs
2. **Add authentication** to API endpoints
3. **Use Redis** for job storage and caching
4. **Add monitoring** (Prometheus, Grafana)
5. **Use Docker** for containerization
6. **Add load balancing** for multiple API workers

Example environment config:
```python
import os
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
```

Happy coding! 🚀

