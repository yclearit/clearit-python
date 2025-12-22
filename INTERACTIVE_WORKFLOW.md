# Interactive Workflow Design

## Problem
You want users to:
1. Upload image → See segmentation mask
2. Edit mask (add/remove regions)
3. When mask is edited → Automatically update boundary + color analysis

## Solution: New Endpoint `/api/v1/mask/process`

This endpoint takes an **edited mask** and returns:
- Boundary ring (always)
- Color analysis (optional, but recommended)

## Workflow

```
1. User uploads image
   ↓
2. API: POST /api/v1/upload-and-segment (extract_boundary=False)
   → Returns: job_id, detections, mask_count
   → User sees mask, can edit it
   ↓
3. User edits mask (add/remove regions in Streamlit)
   ↓
4. API: POST /api/v1/mask/process
   → Input: edited_mask_base64, image_base64, analyze_colors=True
   → Returns: boundary_ring_base64, color_analysis
   → Everything updates automatically!
```

## Implementation in Streamlit

```python
# Step 1: Initial segmentation
result = api_client.upload_and_segment(image, extract_boundary=False)
# Show mask to user, allow editing

# Step 2: When user edits mask
edited_mask = st.session_state.refined_mask  # After user edits

# Step 3: Process edited mask (updates everything)
boundary_result = api_client.process_mask(
    edited_mask,
    image,
    analyze_colors=True,
    skin_profile=st.session_state.get('skin_profile')
)

# Update session state
st.session_state.boundary_ring_for_analysis = boundary_result['boundary_image']
st.session_state.detected_colors_working = boundary_result['color_analysis']['colors']
st.session_state.pixel_classifications = boundary_result['color_analysis']['pixel_map_tuples']
```

## API Client Method to Add

```python
def process_mask(
    self,
    mask: np.ndarray,
    image: np.ndarray,
    analyze_colors: bool = True,
    boundary_fraction: float = 0.075,
    skin_profile: Optional[Dict] = None
) -> Dict:
    """
    Process a mask: extract boundary and optionally analyze colors
    
    This is called whenever the user edits the mask to update
    boundary and color analysis automatically.
    """
    try:
        mask_base64 = self._image_to_base64(mask)
        image_base64 = self._image_to_base64(image)
        
        response = self.session.post(
            f"{self.base_url}/api/v1/mask/process",
            json={
                "mask_base64": mask_base64,
                "image_base64": image_base64,
                "boundary_fraction": boundary_fraction,
                "analyze_colors": analyze_colors,
                "skin_profile": skin_profile
            },
            timeout=60
        )
        response.raise_for_status()
        result = response.json()
        
        # Convert boundary back to image
        if result.get('boundary_image_base64'):
            result['boundary_image'] = self._base64_to_image(result['boundary_image_base64'])
        
        # Convert pixel_map to tuple keys
        if result.get('color_analysis', {}).get('pixel_map'):
            pixel_map = result['color_analysis']['pixel_map']
            pixel_map_tuples = {}
            for key, color in pixel_map.items():
                try:
                    x, y = map(int, key.strip('()').split(','))
                    pixel_map_tuples[(x, y)] = color
                except:
                    continue
            result['color_analysis']['pixel_map_tuples'] = pixel_map_tuples
        
        return result
    except Exception as e:
        logger.error(f"Process mask failed: {str(e)}")
        raise
```

## Streamlit Integration Pattern

```python
# In your mask editing section, after user makes changes:

if st.session_state.refined_mask is not None:
    # Check if mask was modified
    if mask_was_modified:  # Your logic to detect changes
        with st.spinner("Updating boundary and color analysis..."):
            try:
                result = st.session_state.api_client.process_mask(
                    st.session_state.refined_mask,
                    st.session_state.working_img,
                    analyze_colors=True,
                    skin_profile=st.session_state.get('skin_profile')
                )
                
                # Update everything
                st.session_state.boundary_ring_for_analysis = result['boundary_image']
                st.session_state.detected_colors_working = result['color_analysis']['colors']
                st.session_state.pixel_classifications = result['color_analysis']['pixel_map_tuples']
                
                st.success("✅ Boundary and color analysis updated!")
            except Exception as e:
                st.error(f"Update failed: {str(e)}")
```

## Benefits

✅ **Automatic Updates**: When mask changes, everything updates  
✅ **User Control**: User edits mask first, then gets results  
✅ **Efficient**: One API call updates boundary + colors  
✅ **Flexible**: Can get just boundary, or boundary + colors  

## File Status

⚠️ **Note**: The `api/main.py` file needs to be restored. The new endpoint code is in `api/NEW_ENDPOINT_TO_ADD.py` - add it manually to your restored `api/main.py` file.

