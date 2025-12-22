# Interactive Workflow Integration Guide

## 🎯 Complete Workflow

```
1. User uploads image
   ↓
2. API: upload_and_segment(extract_boundary=False)
   → Returns: job_id, detections, mask_count
   → User sees mask, can edit it
   ↓
3. User edits mask (add/remove regions in Streamlit canvas)
   ↓
4. API: process_mask(edited_mask, image, analyze_colors=True)
   → Returns: boundary_ring + color_analysis
   → Everything updates automatically!
   ↓
5. User can select skin profile region
   ↓
6. API: process_mask(edited_mask, image, analyze_colors=True, skin_profile=...)
   → Returns: Updated color_analysis with skin profile
```

## 📋 Streamlit Integration

### Step 1: Initial Setup

Add this to the top of your `app.py`:

```python
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter

# Initialize API client
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")
    
    # Test connection
    try:
        health = st.session_state.api_client.health_check()
        st.sidebar.success("✅ API Connected")
    except:
        st.sidebar.error("❌ API Not Connected - Start with: python -m api.main")

# Track mask changes for auto-update
if "last_mask_hash" not in st.session_state:
    st.session_state.last_mask_hash = None
if "mask_update_pending" not in st.session_state:
    st.session_state.mask_update_pending = False
```

### Step 2: Replace Initial Segmentation

**Find this section in your app.py (around line 560):**

```python
# OLD CODE:
inference_result = inference_engine.run_inference(edited_img)
```

**Replace with:**

```python
# NEW CODE: Use API for segmentation
try:
    # Upload and segment (NO boundary extraction yet - user edits mask first)
    result = st.session_state.api_client.upload_and_segment(
        edited_img,
        extract_boundary=False  # Don't extract boundary yet
    )
    
    # Process result to match your existing code structure
    inference_result = {
        'masks': None,  # Masks not included for large images
        'detections': result.get('detections', []),
        'job_id': result.get('job_id')
    }
    
    # Store job_id for later use
    st.session_state.current_job_id = result.get('job_id')
    st.session_state.mask_count = result.get('mask_count', 0)
    
except Exception as e:
    st.error(f"Segmentation failed: {str(e)}")
    inference_result = {'masks': None, 'detections': []}
```

### Step 3: Auto-Update When Mask Changes

**Add this after your mask editing section (around line 850, after mask is refined):**

```python
# After mask editing, check if mask changed and auto-update
if st.session_state.refined_mask is not None:
    # Calculate hash of current mask to detect changes
    import hashlib
    current_mask_hash = hashlib.md5(st.session_state.refined_mask.tobytes()).hexdigest()
    
    # Check if mask changed
    if st.session_state.last_mask_hash != current_mask_hash:
        st.session_state.last_mask_hash = current_mask_hash
        st.session_state.mask_update_pending = True  # Trigger update
        
        # Clear old results
        st.session_state.boundary_ring_for_analysis = None
        st.session_state.detected_colors_working = []
        st.session_state.pixel_classifications = None

# Auto-update boundary and colors when mask changes
if st.session_state.mask_update_pending and st.session_state.refined_mask is not None:
    with st.spinner("🔄 Updating boundary and color analysis..."):
        try:
            # Process edited mask (extracts boundary + analyzes colors)
            result = st.session_state.api_client.process_mask(
                st.session_state.refined_mask,
                st.session_state.working_img,
                analyze_colors=True,  # Get colors too!
                skin_profile=st.session_state.get('skin_profile')
            )
            
            # Update everything automatically
            if result.get('boundary_image'):
                st.session_state.boundary_ring_for_analysis = result['boundary_image']
                st.session_state.boundary_ring_base64 = result.get('boundary_image_base64')
            
            if result.get('color_analysis'):
                st.session_state.detected_colors_working = result['color_analysis']['colors']
                st.session_state.pixel_classifications = result['color_analysis'].get('pixel_map_tuples', {})
                st.session_state.analysis_id = result['color_analysis'].get('analysis_id')
            
            st.session_state.mask_update_pending = False
            st.success("✅ Boundary and color analysis updated!")
            st.rerun()
            
        except Exception as e:
            st.error(f"Update failed: {str(e)}")
            st.session_state.mask_update_pending = False
```

### Step 4: Update Skin Profile Selection

**Find your skin profile selection section (around line 1100-1266):**

After user selects skin profile, trigger mask reprocessing:

```python
# After skin profile is created (around line 1257)
if st.session_state.pending_skin_profile is not None:
    # ... existing skin profile creation code ...
    
    # After creating skin profile, reprocess mask with new profile
    if st.session_state.refined_mask is not None:
        st.session_state.mask_update_pending = True  # Trigger reprocessing
        st.rerun()
```

### Step 5: Remove Old Color Analysis Code

**Find and remove this section (around line 1300-1473):**

```python
# OLD CODE - Remove this entire section:
if st.session_state.get("show_color_analysis", False):
    if (st.session_state.boundary_ring_for_analysis is not None and 
        (st.session_state.detected_colors_working is None or 
         len(st.session_state.detected_colors_working) == 0)):
        
        # ... old analyze_boundary_ring_numpy code ...
```

**This is now handled automatically by the `process_mask` call above!**

### Step 6: Update Color Highlighting

**Your existing highlighting code (around line 1033-1077) should work as-is:**

```python
# This code already uses pixel_classifications, which is now updated automatically
if highlighted_color_idx is not None:
    color_name = working_colors[highlighted_color_idx]['color']
    
    # Get pixels (client-side, instant!)
    pixels = PixelHighlighter.get_pixels_for_color(
        st.session_state.pixel_classifications,
        color_name
    )
    
    # Highlight
    highlighted_img = PixelHighlighter.highlight_pixels(
        enhanced.copy(),
        pixels,
        highlight_color=(0, 0, 255),
        fade_non_highlighted=True
    )
```

## 🔄 Complete Flow Example

```python
# 1. User uploads image
uploaded_file = st.file_uploader("Upload Image")

if uploaded_file:
    image = load_image(uploaded_file)
    
    # 2. Initial segmentation (no boundary yet)
    if st.button("Run Segmentation"):
        result = api_client.upload_and_segment(image, extract_boundary=False)
        # Show mask to user
    
    # 3. User edits mask (your existing canvas code)
    # ... mask editing happens ...
    
    # 4. Auto-update when mask changes (code above handles this)
    # → Boundary extracted
    # → Colors analyzed
    # → Everything updates!
    
    # 5. User selects skin profile
    if skin_profile_selected:
        # Reprocess with skin profile
        result = api_client.process_mask(
            edited_mask, image,
            analyze_colors=True,
            skin_profile=new_skin_profile
        )
        # Colors update with better classification!
    
    # 6. User clicks colors → Instant highlighting (client-side)
    # Uses stored pixel_classifications - no API call needed!
```

## ✅ Benefits

1. **Automatic Updates**: When mask changes, everything updates
2. **User Control**: User edits mask first, then gets results
3. **Efficient**: One API call updates boundary + colors
4. **Interactive**: Skin profile selection triggers reprocessing
5. **Fast Highlighting**: Client-side pixel highlighting (instant)

## 🎯 Key Points

- **Initial segmentation**: `extract_boundary=False` (let user edit first)
- **After editing**: `process_mask()` automatically called when mask changes
- **Skin profile**: Reprocess mask when profile changes
- **Highlighting**: Always client-side (uses stored pixel_map)

## 🐛 Troubleshooting

**Mask updates not triggering?**
- Check `mask_update_pending` is set to `True` when mask changes
- Verify mask hash is being calculated correctly

**Color analysis not updating?**
- Make sure `analyze_colors=True` in `process_mask()` call
- Check `pixel_map_tuples` is being stored correctly

**Skin profile not working?**
- Ensure `skin_profile` is passed to `process_mask()`
- Verify skin profile format matches API expectations

---

Your workflow is now fully interactive! 🚀

