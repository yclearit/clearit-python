# How to Use the API Server

## ✅ Your API Server is Running!

The server is now running on: **http://localhost:8000**

The warnings you see are harmless:
- **Streamlit warnings**: Normal (some modules import Streamlit but we're not using it)
- **CUDA warnings**: Normal (falling back to CPU, which is fine)

## Step 1: Test the API

### Option A: Test with Browser

Open your browser and go to:
```
http://localhost:8000/docs
```

This opens the **FastAPI interactive documentation** (Swagger UI) where you can:
- See all available endpoints
- Test API calls directly
- View request/response schemas

### Option B: Test with curl

Open a **new terminal** (keep the API server running) and test:

```bash
# Health check
curl http://localhost:8000/health

# Should return:
# {"status":"healthy","services":{"segmentation":"operational",...}}
```

### Option C: Test with Python

Create a test file `test_api.py`:

```python
from utils.api_client import APIClient
import cv2

# Initialize client
client = APIClient(base_url="http://localhost:8000")

# Test health check
health = client.health_check()
print("API Health:", health)

# Test segmentation (if you have an image)
# image = cv2.imread("path/to/your/image.jpg")
# result = client.run_segmentation(image)
# print(f"Found {len(result.get('masks', []))} masks")
```

Run it:
```bash
python test_api.py
```

## Step 2: Use API in Your Streamlit App

### Update `app.py` to use the API

Add this at the top of your `app.py` (after imports):

```python
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client in session state
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")
    
    # Test connection
    try:
        health = st.session_state.api_client.health_check()
        st.sidebar.success("✅ API Connected")
    except Exception as e:
        st.sidebar.error(f"❌ API Connection Failed: {str(e)}")
        st.sidebar.info("Make sure API server is running: `python -m api.main`")
```

### Replace Direct Calls with API Calls

**Example 1: Replace Segmentation**

**Before:**
```python
inference_result = inference_engine.run_inference(edited_img)
```

**After:**
```python
try:
    inference_result = st.session_state.api_client.run_segmentation(edited_img)
    # Process result (masks are in inference_result['masks'])
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
    inference_result = {'masks': None, 'detections': []}
```

**Example 2: Replace Color Analysis**

**Before:**
```python
distribution, pixel_classifications = analyze_boundary_ring_numpy(
    boundary_img_resized,
    skin_profile=st.session_state.skin_profile,
    progress_callback=update_progress
)
```

**After:**
```python
try:
    result = st.session_state.api_client.analyze_colors(
        boundary_img,
        skin_profile=st.session_state.skin_profile
    )
    
    # Store results
    st.session_state.detected_colors_working = result['colors']
    st.session_state.pixel_classifications = result['pixel_map_tuples']
    
except Exception as e:
    st.error(f"Color analysis failed: {str(e)}")
```

**Example 3: Pixel Highlighting (Client-Side)**

```python
# After color analysis, when user clicks a color:
if highlighted_color_idx is not None:
    color_name = working_colors[highlighted_color_idx]['color']
    
    # Get pixels from stored map (no API call needed!)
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
    
    st.image(cv2.cvtColor(highlighted_img, cv2.COLOR_BGR2RGB))
```

## Step 3: Run Both Services

You need **two terminals**:

### Terminal 1: API Server (Already Running)
```bash
python -m api.main
```
Keep this running! ✅

### Terminal 2: Streamlit App
```bash
streamlit run app.py
```

Now your Streamlit app will use the API server for processing!

## Quick Test Workflow

1. **Start API Server** (Terminal 1):
   ```bash
   python -m api.main
   ```
   Wait for: `Uvicorn running on http://0.0.0.0:8000`

2. **Start Streamlit** (Terminal 2):
   ```bash
   streamlit run app.py
   ```

3. **Use the App**:
   - Upload an image
   - Run segmentation (now uses API)
   - Perform color analysis (now uses API)
   - Click colors to highlight (client-side, instant!)

## API Endpoints Available

You can test these in the browser at `http://localhost:8000/docs`:

### Segmentation
- `POST /api/v1/segmentation/infer` - Run segmentation
- `POST /api/v1/segmentation/roi` - Segment region of interest
- `GET /api/v1/segmentation/status/{job_id}` - Check job status

### Color Analysis
- `POST /api/v1/color/analyze` - Analyze colors in boundary ring
- `GET /api/v1/color/pixel-map/{analysis_id}` - Get pixel mappings
- `POST /api/v1/color/classify-pixels` - Classify pixels

### Mask Processing
- `POST /api/v1/mask/extract-boundary` - Extract boundary ring
- `POST /api/v1/mask/refine` - Refine mask
- `POST /api/v1/mask/merge` - Merge masks

### Utilities
- `GET /health` - Health check
- `GET /` - Root endpoint
- `POST /api/v1/upload` - Upload image file

## Example: Full Integration

Here's a complete example of replacing the color analysis section:

```python
# In your app.py, around line 1300-1400

if st.session_state.get("show_color_analysis", False):
    if (st.session_state.boundary_ring_for_analysis is not None and 
        (st.session_state.detected_colors_working is None or 
         len(st.session_state.detected_colors_working) == 0)):
        
        # Show progress
        progress_bar = st.progress(0)
        status_text = st.empty()
        status_text.info("🔄 Starting color analysis via API...")
        
        try:
            # Call API
            boundary_img = st.session_state.boundary_ring_for_analysis
            skin_profile = st.session_state.get('skin_profile')
            
            progress_bar.progress(0.3)
            status_text.info("🔄 Sending request to API...")
            
            result = st.session_state.api_client.analyze_colors(
                boundary_img,
                skin_profile=skin_profile
            )
            
            progress_bar.progress(0.9)
            status_text.info("🔄 Processing results...")
            
            # Store results
            st.session_state.detected_colors_working = result['colors']
            st.session_state.detected_colors_frozen = result['colors'].copy()
            st.session_state.pixel_classifications = result['pixel_map_tuples']
            st.session_state.analysis_id = result.get('analysis_id')
            
            progress_bar.progress(1.0)
            status_text.success("✅ Color analysis complete!")
            
            st.rerun()
            
        except Exception as e:
            progress_bar.empty()
            status_text.error(f"❌ Error: {str(e)}")
            st.exception(e)
            st.session_state.show_color_analysis = False
```

## Troubleshooting

### Issue: "Connection refused"
**Solution**: Make sure API server is running in Terminal 1

### Issue: "API Connection Failed"
**Solution**: 
1. Check API server is running: `curl http://localhost:8000/health`
2. Verify port 8000 is not blocked
3. Check firewall settings

### Issue: "Module not found: api_client"
**Solution**: Make sure you're in the project root directory

### Issue: Slow API calls
**Solution**: 
- This is normal for ML inference
- Consider adding progress indicators
- Use async calls if needed

## Next Steps

1. ✅ **API Server Running** - Done!
2. ✅ **Test API** - Use browser at `http://localhost:8000/docs`
3. ⏳ **Update Streamlit** - Replace direct calls with API calls
4. ⏳ **Test Integration** - Run both services and test workflow

## Summary

- **API Server**: Running on `http://localhost:8000` ✅
- **Test It**: Open `http://localhost:8000/docs` in browser
- **Use It**: Update `app.py` to use `APIClient`
- **Run Both**: Keep API server running, start Streamlit separately

The API is ready to use! 🚀

