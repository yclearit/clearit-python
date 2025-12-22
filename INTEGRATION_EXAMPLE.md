# Integration Example: Using APIs in Streamlit

This document shows how to integrate the API services into your Streamlit app while maintaining interactive features.

## Setup

1. **Start the API server**:
```bash
cd c:\Users\devsp\Downloads\cursor\clearit-python
python -m api.main
```

The API will run on `http://localhost:8000`

2. **Install dependencies** (if not already installed):
```bash
pip install fastapi uvicorn requests
```

## Example: Refactored Color Analysis Section

Here's how to refactor the color analysis section to use APIs while keeping interactivity:

```python
import streamlit as st
import numpy as np
import cv2
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client
api_client = APIClient(base_url="http://localhost:8000")

# In your Streamlit app, replace the color analysis section:

if st.session_state.get("show_color_analysis", False):
    if (st.session_state.boundary_ring_for_analysis is not None and 
        (st.session_state.detected_colors_working is None or 
         len(st.session_state.detected_colors_working) == 0)):
        
        # Show progress
        progress_bar = st.progress(0)
        status_text = st.empty()
        status_text.info("🔄 Starting color analysis via API...")
        
        try:
            # Call API for color analysis
            boundary_img = st.session_state.boundary_ring_for_analysis
            skin_profile = st.session_state.get('skin_profile')
            
            progress_bar.progress(0.2)
            status_text.info("🔄 Sending request to API...")
            
            # API call
            result = api_client.analyze_colors(
                boundary_img,
                skin_profile=skin_profile
            )
            
            progress_bar.progress(0.8)
            status_text.info("🔄 Processing results...")
            
            # Store results in session state
            st.session_state.detected_colors_working = result['colors']
            st.session_state.detected_colors_frozen = result['colors'].copy()
            
            # Store pixel map for highlighting (use tuple keys)
            st.session_state.pixel_classifications = result.get('pixel_map_tuples', {})
            st.session_state.analysis_id = result.get('analysis_id')
            
            progress_bar.progress(1.0)
            status_text.success("✅ Color analysis complete!")
            
            st.rerun()
            
        except Exception as e:
            progress_bar.empty()
            status_text.error(f"❌ Error: {str(e)}")
            st.session_state.show_color_analysis = False

# Pixel highlighting (client-side, no API call needed)
highlighted_color_idx = st.session_state.get('highlighted_color')
if (highlighted_color_idx is not None and 
    st.session_state.get("pixel_classifications") is not None):
    
    # Get color name
    working_colors = st.session_state.get("detected_colors_working", [])
    if working_colors and 0 <= highlighted_color_idx < len(working_colors):
        color_to_highlight = working_colors[highlighted_color_idx].get('color')
        
        # Get pixels for this color (client-side lookup)
        pixel_map = st.session_state.pixel_classifications
        pixels_to_highlight = PixelHighlighter.get_pixels_for_color(
            pixel_map, color_to_highlight
        )
        
        # Highlight pixels on the image (client-side rendering)
        if pixels_to_highlight and st.session_state.working_img is not None:
            highlighted_image = PixelHighlighter.highlight_pixels(
                st.session_state.working_img.copy(),
                pixels_to_highlight,
                highlight_color=(0, 0, 255),  # Red
                fade_non_highlighted=True,
                fade_alpha=0.4
            )
            
            # Display highlighted image
            st.image(cv2.cvtColor(highlighted_image, cv2.COLOR_BGR2RGB))
```

## Example: Segmentation with API

```python
# Replace direct inference calls with API calls

# OLD WAY (direct):
# inference_result = inference_engine.run_inference(edited_img)

# NEW WAY (API):
try:
    inference_result = api_client.run_segmentation(edited_img)
    
    # Process results (same as before)
    if inference_result.get('masks') is not None:
        # ... process masks ...
        pass
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
```

## Example: ROI Segmentation with API

```python
# When user draws a box for ROI segmentation
if st.session_state.pending_roi_segment is not None:
    roi = st.session_state.pending_roi_segment
    x1, y1, x2, y2 = roi['x1'], roi['y1'], roi['x2'], roi['y2']
    
    try:
        # Call API for ROI segmentation
        result = api_client.segment_roi(
            edited_img, x1, y1, x2, y2
        )
        
        if result.get('mask') is not None:
            roi_mask = result['mask']
            # Merge into existing mask
            current_mask[y1:y2, x1:x2] = np.maximum(
                current_mask[y1:y2, x1:x2],
                roi_mask
            )
            st.session_state.refined_mask = current_mask.copy()
            st.success("✅ ROI segmented successfully")
    except Exception as e:
        st.error(f"ROI segmentation failed: {str(e)}")
```

## Key Points

### 1. **Interactive Features Stay Client-Side**
- Canvas drawing: Still handled by Streamlit's `st_canvas`
- Pixel highlighting: Client-side after initial API call
- Real-time UI updates: Streamlit's session state

### 2. **Heavy Processing Goes to API**
- Segmentation inference: API call
- Color analysis: API call
- Boundary extraction: API call (optional, can stay client-side)

### 3. **Pixel Highlighting Flow**
1. User clicks "Perform Color Analysis"
2. Frontend calls API: `api_client.analyze_colors()`
3. API returns: colors list + pixel_map
4. Frontend stores pixel_map in session state
5. User clicks on a color
6. Frontend looks up pixels from stored pixel_map (no API call)
7. Frontend highlights pixels client-side (instant)

### 4. **Benefits**
- ✅ Scalable: API can be deployed separately
- ✅ Maintainable: Clear separation of concerns
- ✅ Interactive: No latency for highlighting
- ✅ Flexible: Easy to swap implementations

## Migration Strategy

### Phase 1: Hybrid Approach (Recommended)
- Keep Streamlit UI
- Move heavy processing to APIs
- Use client-side highlighting

### Phase 2: Full API Integration
- All processing via APIs
- Add WebSocket for real-time updates
- Enhanced error handling

### Phase 3: Optional Frontend Migration
- Migrate to React/Vue if needed
- Keep same API contracts
- Better canvas interactivity

## Testing

Test the API independently:
```python
from utils.api_client import APIClient
import cv2

client = APIClient()
image = cv2.imread("test_image.jpg")

# Test segmentation
result = client.run_segmentation(image)
print(f"Found {len(result['masks'])} masks")

# Test color analysis
boundary = cv2.imread("boundary.jpg")
colors = client.analyze_colors(boundary)
print(f"Detected {len(colors['colors'])} colors")
```

