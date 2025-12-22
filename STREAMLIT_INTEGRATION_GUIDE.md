# Complete Streamlit Integration Guide

## 🎯 Recommended Workflow

Your API has two ways to work with images:

### ✅ **EASY WAY** (Recommended): Job-based workflow

```
Upload → Segment → Extract Boundary → Analyze Colors
   ↓         ↓            ↓                  ↓
job_id → job_id → boundary_base64 → color results
```

### ❌ **HARD WAY**: Manual base64 handling

```
Encode → Segment → Encode mask → Extract boundary → Analyze
  ↓         ↓           ↓              ↓              ↓
base64 → masks → base64 mask → boundary → colors
(Too many conversions, error-prone)
```

---

## 📋 Complete Streamlit Integration

### 1. Updated API Client Class

The existing `utils/api_client.py` already has most of what you need! Here's how to use it:

```python
# In your app.py
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")
    
    # Test connection
    try:
        health = st.session_state.api_client.health_check()
        st.sidebar.success("✅ API Connected")
    except Exception as e:
        st.sidebar.error(f"❌ API Connection Failed: {str(e)}")
        st.sidebar.info("Start API server: `python -m api.main`")
```

### 2. Modified Streamlit App (app.py)

Here's how to integrate with your existing `app.py`:

```python
import streamlit as st
import cv2
import numpy as np
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client (add this near the top of your app.py)
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")

# Add to your existing session state initialization
if "current_job_id" not in st.session_state:
    st.session_state.current_job_id = None
if "pixel_classifications" not in st.session_state:
    st.session_state.pixel_classifications = None
if "boundary_ring_base64" not in st.session_state:
    st.session_state.boundary_ring_base64 = None

# ============================================================================
# REPLACE YOUR EXISTING SEGMENTATION CODE
# ============================================================================

# OLD WAY (direct inference):
# inference_result = inference_engine.run_inference(edited_img)

# NEW WAY (API):
try:
    inference_result = st.session_state.api_client.run_segmentation(edited_img)
    
    # Process results (same structure as before)
    if inference_result.get('masks') is not None:
        # ... process masks ...
        pass
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
    inference_result = {'masks': None, 'detections': []}

# ============================================================================
# REPLACE YOUR EXISTING COLOR ANALYSIS CODE
# ============================================================================

# OLD WAY:
# distribution, pixel_classifications = analyze_boundary_ring_numpy(...)

# NEW WAY:
if st.session_state.boundary_ring_for_analysis is not None:
    try:
        result = st.session_state.api_client.analyze_colors(
            st.session_state.boundary_ring_for_analysis,
            skin_profile=st.session_state.get('skin_profile')
        )
        
        # Store results
        st.session_state.detected_colors_working = result['colors']
        st.session_state.pixel_classifications = result['pixel_map_tuples']  # Use tuple keys
        
    except Exception as e:
        st.error(f"Color analysis failed: {str(e)}")

# ============================================================================
# REPLACE YOUR EXISTING PIXEL HIGHLIGHTING CODE
# ============================================================================

# OLD WAY: Direct pixel lookup

# NEW WAY: Use PixelHighlighter utility
if highlighted_color_idx is not None:
    color_name = working_colors[highlighted_color_idx]['color']
    
    # Get pixels from stored map (NO API CALL - instant!)
    pixels = PixelHighlighter.get_pixels_for_color(
        st.session_state.pixel_classifications,
        color_name
    )
    
    # Highlight on image
    highlighted_img = PixelHighlighter.highlight_pixels(
        st.session_state.working_img.copy(),
        pixels,
        highlight_color=(0, 0, 255),  # Red in BGR
        fade_non_highlighted=True,
        fade_alpha=0.4
    )
    
    # Display
    st.image(cv2.cvtColor(highlighted_img, cv2.COLOR_BGR2RGB))
```

---

## 🚀 Complete Testing Workflow

### 1. Start the API Server

```bash
python -m api.main
```

You should see:
```
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 2. Start Streamlit App

```bash
streamlit run app.py
```

### 3. Test the Flow

1. Upload an image → ✅
2. Run segmentation → ✅ (uses API)
3. Extract boundary → ✅ (uses API or automatic)
4. Analyze colors → ✅ (uses API, stores pixel_map)
5. Click colors to highlight → ✅ (INSTANT - no API call!)

---

## 🎯 Key Integration Points

### Replace These Sections in Your app.py:

#### 1. Segmentation (around line 560)

**Before:**
```python
inference_result = inference_engine.run_inference(edited_img)
```

**After:**
```python
try:
    inference_result = st.session_state.api_client.run_segmentation(edited_img)
    # Note: masks might be None for large images
    # Use job_id to retrieve separately if needed
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
    inference_result = {'masks': None, 'detections': []}
```

#### 2. Color Analysis (around line 1300-1400)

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
        boundary_img,  # Use original size, API handles downsampling
        skin_profile=st.session_state.skin_profile
    )
    
    # Store results
    st.session_state.detected_colors_working = result['colors']
    st.session_state.pixel_classifications = result['pixel_map_tuples']
    st.session_state.analysis_id = result.get('analysis_id')
    
except Exception as e:
    st.error(f"Color analysis failed: {str(e)}")
    st.exception(e)
```

#### 3. Pixel Highlighting (around line 1033-1077)

**Before:**
```python
# Manual pixel lookup and highlighting
for (x, y), pixel_color in st.session_state.pixel_classifications.items():
    if pixel_color == color_to_highlight:
        cv2.circle(highlight_overlay, (x, y), 3, (0, 0, 255), -1)
```

**After:**
```python
# Use PixelHighlighter utility
pixels = PixelHighlighter.get_pixels_for_color(
    st.session_state.pixel_classifications,
    color_to_highlight
)

highlighted_img = PixelHighlighter.highlight_pixels(
    enhanced.copy(),
    pixels,
    highlight_color=(0, 0, 255),
    fade_non_highlighted=True,
    fade_alpha=0.4
)
```

---

## 🐛 Debugging Tips

### 1. Check API Health

```python
# In your Streamlit app
if st.button("Test API Connection"):
    try:
        health = st.session_state.api_client.health_check()
        st.json(health)
    except Exception as e:
        st.error(f"API not reachable: {str(e)}")
```

### 2. Test Individual Endpoints (FastAPI Docs)

Go to: **http://localhost:8000/docs**

Use the interactive docs to test each endpoint!

### 3. Enable Detailed Logging

```python
# In app.py
import logging
logging.basicConfig(level=logging.DEBUG)
```

### 4. Common Errors

**"API Server is not running"**
→ Start with: `python -m api.main`

**"Connection refused"**
→ Check API server is running on port 8000
→ Check firewall settings

**"Base64 string too short"**
→ Don't manually create base64 strings
→ Use `APIClient` methods which handle encoding properly

**"Timeout"**
→ Large images take time - be patient
→ Consider downsampling images before sending

---

## 📊 Performance Comparison

| Operation | Time | API Calls | Notes |
|-----------|------|-----------|-------|
| Upload + Segment | ~2-5s | 1 | Depends on image size |
| Extract Boundary | ~0.5s | 1 | Can be combined with segment |
| Analyze Colors | ~1-3s | 1 | Depends on boundary size |
| **Total Setup** | **~3.5-8s** | **3** | One-time cost |
| | | | |
| Highlight Color #1 | <50ms | 0 ✅ | Client-side |
| Highlight Color #2 | <50ms | 0 ✅ | Client-side |
| Highlight Color #3 | <50ms | 0 ✅ | Client-side |
| **100 Interactions** | **~5s** | **0** ✅ | All local! |

**Result**: After initial setup, all interactions are instant with zero API calls!

---

## 🎓 Next Steps

1. ✅ **API Integration** - Done! Use `APIClient` and `PixelHighlighter`
2. ⏳ **Add caching** to API (Redis) - For faster repeated requests
3. ⏳ **Add authentication** (API keys) - For production
4. ⏳ **Optimize segmentation** (GPU instances) - For faster processing
5. ⏳ **Add batch processing** (multiple images) - For efficiency
6. ⏳ **Add progress tracking** (WebSockets) - For better UX

Your architecture is now ready to scale! 🚀

---

## 📝 Quick Reference

### API Client Methods

```python
# Health check
api_client.health_check()

# Segmentation
result = api_client.run_segmentation(image)
# Returns: {'job_id', 'masks', 'detections'}

# ROI Segmentation
result = api_client.segment_roi(image, x1, y1, x2, y2)

# Color Analysis
result = api_client.analyze_colors(boundary_image, skin_profile=None)
# Returns: {'colors', 'pixel_map_tuples', 'analysis_id'}

# Boundary Extraction
boundary = api_client.extract_boundary(mask, image, boundary_fraction=0.075)
```

### Pixel Highlighting

```python
# Get pixels for a color
pixels = PixelHighlighter.get_pixels_for_color(pixel_map, color_name)

# Highlight pixels on image
highlighted = PixelHighlighter.highlight_pixels(
    image, pixels,
    highlight_color=(0, 0, 255),  # Red in BGR
    fade_non_highlighted=True
)
```

---

## ✅ Integration Checklist

- [ ] Add `APIClient` initialization to app.py
- [ ] Replace `inference_engine.run_inference()` with `api_client.run_segmentation()`
- [ ] Replace `analyze_boundary_ring_numpy()` with `api_client.analyze_colors()`
- [ ] Replace manual pixel highlighting with `PixelHighlighter.highlight_pixels()`
- [ ] Test with API server running
- [ ] Test with API server stopped (should show error)
- [ ] Test pixel highlighting (should be instant)

---

Happy coding! 🎉

