import sys
import os
import logging
import tempfile
from pathlib import Path
import colorsys

# Set headless mode for Linux/EC2 (no display)
# This prevents OpenCV and other libraries from trying to access a display
if os.name != 'nt':  # Not Windows
    # Only set DISPLAY if not already set (allows xvfb or other virtual displays)
    if 'DISPLAY' not in os.environ:
        os.environ['DISPLAY'] = ':99'  # Use virtual display number
    os.environ['QT_QPA_PLATFORM'] = 'offscreen'  # Qt headless
    os.environ['MPLBACKEND'] = 'Agg'  # Matplotlib headless

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))
from analysis.improved_color_clustering import extract_tattoo_colors, ImprovedColorAnalyzer
from analysis.click_color_integration import (
    analyze_boundary_ring_numpy,
    LASER_DATABASE, 
    COLOR_DISPLAY_MAP,
    classify_color,
    rgb_to_hsv
)
# Fix for streamlit_drawable_canvas compatibility with newer Streamlit versions
# This must be done BEFORE importing streamlit_drawable_canvas
# Patch streamlit.elements.image to have image_to_url for backward compatibility
def patch_streamlit_image_compatibility():
    """Patch streamlit.elements.image to work with streamlit_drawable_canvas
    
    This handles the difference between Streamlit versions:
    - Streamlit < 1.28: image_to_url is in streamlit.elements.image
    - Streamlit >= 1.28: image_to_url moved to streamlit.elements.lib.image_utils
    
    We patch streamlit.elements.image to always have image_to_url for backward compatibility.
    """
    # Import streamlit.elements.image first to ensure the module exists
    try:
        import streamlit.elements.image as st_image
    except ImportError:
        # If we can't import it, we can't patch it - this shouldn't happen
        # But on Ubuntu, module loading might be different, so we try to import streamlit first
        try:
            import streamlit
            import streamlit.elements.image as st_image
        except ImportError:
            return
    
    # Only patch if it doesn't already have image_to_url
    if hasattr(st_image, 'image_to_url'):
        return  # Already patched or exists
    
    # Strategy: Try new location first (Streamlit >= 1.28, like Ubuntu 1.52.0)
    # Then fall back to old location (Streamlit < 1.28, like Windows 1.40.1)
    # Finally create a shim if neither works
    image_to_url_func = None
    
    # Try new location first (for Ubuntu/Streamlit 1.52.0)
    try:
        from streamlit.elements.lib.image_utils import image_to_url as new_image_to_url
        image_to_url_func = new_image_to_url
    except (ImportError, AttributeError):
        # Try old location (for Windows/Streamlit 1.40.1)
        try:
            from streamlit.elements.image import image_to_url
            image_to_url_func = image_to_url
        except ImportError:
            # Create compatibility shim if neither location works
            def image_to_url(image, width=-1, clamp=False, channels="RGB", output_format="auto", image_id=""):
                """Compatibility shim for image_to_url"""
                import base64
                import io
                from PIL import Image as PILImage
                
                if isinstance(image, PILImage.Image):
                    img = image
                else:
                    img = PILImage.fromarray(image)
                
                buffer = io.BytesIO()
                img.save(buffer, format="PNG")
                img_str = base64.b64encode(buffer.getvalue()).decode()
                return f"data:image/png;base64,{img_str}"
            
            image_to_url_func = image_to_url
    
    # Patch the module with the function we found or created
    if image_to_url_func:
        st_image.image_to_url = image_to_url_func

# Note: streamlit_drawable_canvas will be imported after streamlit and patch are applied
import cv2
import numpy as np
from PIL import Image
import colorsys

# Configure OpenCV for headless operation (no GUI)
# This prevents cv2 from trying to access a display on Linux/EC2
cv2.setNumThreads(0)  # Use single thread to avoid issues
try:
    # Try to set backend to avoid display issues
    cv2.setUseOptimized(True)
except:
    pass


# Suppress MediaFileHandler warnings BEFORE importing streamlit
# These warnings occur when streamlit_cropper/st_canvas try to access temporary files
class SuppressMediaFileHandlerStderr:
    """Suppress MediaFileHandler errors from stderr"""
    def __init__(self, original_stderr):
        self.original_stderr = original_stderr
    
    def write(self, text):
        # Suppress any line containing MediaFileHandler or Missing file
        if not text:
            return
        
        # Convert bytes to string for checking and writing (stderr is a text stream)
        if isinstance(text, bytes):
            text_str = text.decode('utf-8', errors='ignore')
        else:
            text_str = text
        
        # Check the entire text block first (faster)
        # Also check for the timestamp pattern that Streamlit uses
        if "MediaFileHandler" in text_str or "Missing file" in text_str:
            # Completely suppress these messages
            return
        
        # Also check for the specific error pattern with timestamp
        if "MediaFileHandler:" in text_str and ("Missing file" in text_str or ".png" in text_str):
            return
            
        # No MediaFileHandler content, write as string (stderr expects strings)
        self.original_stderr.write(text_str)
    
    def flush(self):
        self.original_stderr.flush()
    
    def __getattr__(self, name):
        # Forward any other attributes to original stderr
        return getattr(self.original_stderr, name)
    
    def isatty(self):
        return self.original_stderr.isatty()

# Redirect stderr AND stdout before importing streamlit
# Streamlit may print to either
_original_stderr = sys.__stderr__
_original_stdout = sys.__stdout__
_original_print = __builtins__.get('print', print)

if not os.environ.get("STREAMLIT_DEBUG"):
    sys.stderr = SuppressMediaFileHandlerStderr(_original_stderr)
    
    # Also wrap stdout in case errors go there
    class SuppressMediaFileHandlerStdout:
        def __init__(self, original_stdout):
            self.original_stdout = original_stdout
        
        def write(self, text):
            if not text:
                return
            
            # Convert bytes to string for checking and writing (stdout is a text stream)
            if isinstance(text, bytes):
                text_str = text.decode('utf-8', errors='ignore')
            else:
                text_str = text
            
            if "MediaFileHandler" not in text_str and "Missing file" not in text_str:
                self.original_stdout.write(text_str)
        
        def flush(self):
            self.original_stdout.flush()
        
        def __getattr__(self, name):
            return getattr(self.original_stdout, name)
    
    sys.stdout = SuppressMediaFileHandlerStdout(_original_stdout)
    
    # Also patch print() function to catch MediaFileHandler errors
    def suppressed_print(*args, **kwargs):
        # Check if any argument contains MediaFileHandler
        text = ' '.join(str(arg) for arg in args)
        if "MediaFileHandler" not in text and "Missing file" not in text:
            _original_print(*args, **kwargs)
    
    __builtins__['print'] = suppressed_print

# Now import streamlit
import streamlit as st

# Apply compatibility patch for streamlit_drawable_canvas
# This must happen after streamlit is imported
# Patch immediately after streamlit import to catch all subsequent imports
patch_streamlit_image_compatibility()

# Also ensure the patch is in sys.modules so it persists across imports
# This is important for Ubuntu where module loading might differ
import sys
if 'streamlit.elements.image' in sys.modules:
    patch_streamlit_image_compatibility()

# Now import streamlit_drawable_canvas after the patch is applied
from streamlit_drawable_canvas import st_canvas

# Additional logging filter for MediaFileHandler
class MediaFileHandlerFilter(logging.Filter):
    def filter(self, record):
        try:
            msg = record.getMessage()
            # Also check the record name and levelname
            if "MediaFileHandler" in msg or "Missing file" in msg:
                return False
            if hasattr(record, 'name') and "MediaFileHandler" in str(record.name):
                return False
            return True
        except:
            return True

# Apply filter to all loggers
for logger_name in ["", "root", "streamlit", "streamlit.runtime", "streamlit.runtime.media_file_manager", "streamlit.web.cli"]:
    logger = logging.getLogger(logger_name)
    logger.addFilter(MediaFileHandlerFilter())
    # Set level to WARNING to suppress INFO level MediaFileHandler messages
    logger.setLevel(logging.WARNING)
    
    # Also set handlers to ERROR level
    for handler in logger.handlers:
        handler.setLevel(logging.ERROR)

# Try to patch MediaFileHandler directly if it exists
try:
    from streamlit.runtime.media_file_manager import MediaFileManager
    original_get = MediaFileManager.get
    
    def patched_get(self, url_path, *args, **kwargs):
        try:
            return original_get(self, url_path, *args, **kwargs)
        except Exception as e:
            if "Missing file" in str(e) or "MediaFileHandler" in str(e):
                # Return None or a placeholder instead of raising
                return None
            raise
    
    MediaFileManager.get = patched_get
except (ImportError, AttributeError):
    # MediaFileManager might not be accessible, that's okay
    pass

# Also try to patch the logger that prints MediaFileHandler errors
try:
    import streamlit.runtime.media_file_manager as mfm_module
    # Patch any print statements or logger calls in the module
    if hasattr(mfm_module, 'logger'):
        mfm_module.logger.addFilter(MediaFileHandlerFilter())
        mfm_module.logger.setLevel(logging.ERROR)  # Only show errors, not warnings/info
except:
    pass

# Patch all existing handlers to add our filter
def patch_all_handlers():
    """Add MediaFileHandler filter to all existing logging handlers"""
    root_logger = logging.getLogger()
    for handler in root_logger.handlers:
        if not any(isinstance(f, MediaFileHandlerFilter) for f in handler.filters):
            handler.addFilter(MediaFileHandlerFilter())
    
    # Also patch streamlit loggers
    for logger_name in ["streamlit", "streamlit.runtime", "streamlit.runtime.media_file_manager"]:
        logger = logging.getLogger(logger_name)
        for handler in logger.handlers:
            if not any(isinstance(f, MediaFileHandlerFilter) for f in handler.filters):
                handler.addFilter(MediaFileHandlerFilter())

# Call after streamlit is imported
patch_all_handlers()

# Replace the imports section at the top of app.py (after all the stderr suppression code)
# Around line 150-160

from config import Config
from models.model_loader import ModelLoader
from inference.segmentation import SegmentationInference
from inference.postprocessor import MaskPostprocessor
from ui.canvas_tools import CanvasTools
from utils.image_utils import ImageUtils

# Import improved color analyzer
from analysis.improved_color_clustering import extract_tattoo_colors, ImprovedColorAnalyzer

# Clear cache on startup
st.cache_data.clear()
st.cache_resource.clear()

# Clear cache on startup
st.cache_data.clear()
st.cache_resource.clear()

# -----------------------------
# STREAMLIT CONFIG
# -----------------------------
st.set_page_config(
    page_title="Tattoo Segmentation & Color Analysis Tool", 
    layout="wide"
)
st.title("Tattoo Segmentation & Color Analysis Tool")
st.write("Upload an image, segment tattoos, and perform detailed color analysis on boundaries.")

# -----------------------------
# LOAD MODEL & ANALYZERS
# -----------------------------
session, input_name, output_names = ModelLoader.load_model()
inference_engine = SegmentationInference(session, input_name, output_names)
postprocessor = MaskPostprocessor()
#color_analyzer = ColorClusterAnalyzer()

# -----------------------------
# SESSION STATE
# -----------------------------

if "working_img" not in st.session_state:
    st.session_state.working_img = None
if "orig_img" not in st.session_state:
    st.session_state.orig_img = None
if "canvas_key" not in st.session_state:
    st.session_state.canvas_key = 0
if "mask_canvas_key" not in st.session_state:  # NEW: Separate key for mask canvas
    st.session_state.mask_canvas_key = 0
if "show_color_analysis" not in st.session_state:
    st.session_state.show_color_analysis = False
if "boundary_ring_for_analysis" not in st.session_state:
    st.session_state.boundary_ring_for_analysis = None
# --- REQUIRED SESSION STATE INITIALIZATION ---
if "detected_colors_working" not in st.session_state:
    st.session_state.detected_colors_working = []

if "detected_colors_frozen" not in st.session_state:
    st.session_state.detected_colors_frozen = []

if "boundary_ring_working" not in st.session_state:
    st.session_state.boundary_ring_working = None

if "highlighted_color" not in st.session_state:
    st.session_state.highlighted_color = None

if "pending_color_delete" not in st.session_state:
    st.session_state.pending_color_delete = None

if "skin_profile" not in st.session_state:
    st.session_state.skin_profile = None

if "pixel_classifications" not in st.session_state:
    st.session_state.pixel_classifications = None

if "skin_select_mode" not in st.session_state:
    st.session_state.skin_select_mode = False

if "skin_select_canvas_key" not in st.session_state:
    st.session_state.skin_select_canvas_key = 0

if "pending_skin_profile" not in st.session_state:
    st.session_state.pending_skin_profile = None

if "refined_mask" not in st.session_state:
    st.session_state.refined_mask = None

if "mask_tool" not in st.session_state:
    st.session_state.mask_tool = "add"

if "mask_stroke_size" not in st.session_state:
    st.session_state.mask_stroke_size = 25

if "pending_roi_segment" not in st.session_state:
    st.session_state.pending_roi_segment = None

# Track image/mask changes to avoid unnecessary clearing
if "last_working_img_hash" not in st.session_state:
    st.session_state.last_working_img_hash = None
if "last_mask_hash" not in st.session_state:
    st.session_state.last_mask_hash = None
if "last_inference_hash" not in st.session_state:
    st.session_state.last_inference_hash = None
if "cached_inference_result" not in st.session_state:
    st.session_state.cached_inference_result = None
# Add to your session state initialization at the top


# -----------------------------
# UPLOAD IMAGE
# -----------------------------
# Replace the uploaded_file section (around lines 183-203) with this:

uploaded_file = st.file_uploader(
    "Choose an image...", 
    type=["jpg", "jpeg", "png", "bmp"]
)

if uploaded_file is not None:
    # Check if this is a NEW upload (different file)
    current_file_id = f"{uploaded_file.name}_{uploaded_file.size}"
    
    # Only reset if it's a different file
    if "last_uploaded_file_id" not in st.session_state or st.session_state.last_uploaded_file_id != current_file_id:
        with tempfile.NamedTemporaryFile(delete=False) as tmp:
            tmp.write(uploaded_file.read())
            tmp_path = tmp.name
        
        orig_img = cv2.imread(tmp_path)
        st.session_state.orig_img = orig_img
        st.session_state.working_img = orig_img.copy()
        
        # Reset analysis state when a NEW file is uploaded
        st.session_state.show_color_analysis = False
        st.session_state.boundary_ring_for_analysis = None
        st.session_state.current_highlighted = None
        st.session_state.canvas_key += 1
        st.session_state.mask_canvas_key += 1
        st.session_state.refined_mask = None
        
        # Clear color analysis state
        st.session_state.detected_colors_working = []
        st.session_state.detected_colors_frozen = []
        st.session_state.boundary_ring_working = None
        st.session_state.highlighted_color = None
        
        # Clear caches
        st.session_state.last_working_img_hash = None
        st.session_state.last_mask_hash = None
        st.session_state.last_inference_hash = None
        st.session_state.cached_inference_result = None
        
        # Store the file ID
        st.session_state.last_uploaded_file_id = current_file_id
        
        st.rerun()

# -----------------------------
# MAIN PIPELINE
# -----------------------------
if st.session_state.working_img is not None:
    st.subheader("Step 1: Erase or View Mode")
    
    # Tool controls
    col_tools = st.columns([1, 1, 2])
    with col_tools[0]:
        erase_mode = st.toggle("Erase Mode", value=True)
    with col_tools[1]:
        brush_size = st.slider(
            "Brush Size", 
            Config.MIN_BRUSH_SIZE, 
            Config.MAX_BRUSH_SIZE, 
            Config.DEFAULT_BRUSH_SIZE
        )
    with col_tools[2]:
        if st.button("Reset to Original"):
            st.session_state.working_img = st.session_state.orig_img.copy()
            st.session_state.canvas_key += 1
            st.session_state.mask_canvas_key += 1
            st.session_state.refined_mask = None
            st.session_state.show_color_analysis = False
            
            # Clear color analysis state when resetting to original
            st.session_state.detected_colors_working = []
            st.session_state.detected_colors_frozen = []
            st.session_state.boundary_ring_working = None
            st.session_state.boundary_ring_for_analysis = None
            st.session_state.highlighted_color = None
            
            # Clear caches
            st.session_state.last_working_img_hash = None
            st.session_state.last_mask_hash = None
            st.session_state.last_inference_hash = None
            st.session_state.cached_inference_result = None
            
            st.rerun()

    # -----------------------------
    # MAIN HEADER: SEGMENTATION RESULT
    # -----------------------------
    st.markdown("<h2 style='text-align: center;'>🎯 Segmentation Result</h2>", unsafe_allow_html=True)
    st.markdown("---")
    
    # -----------------------------
    # SIDE-BY-SIDE: ERASE + REFINE MASK
    # -----------------------------
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("### 🖌️ Erase / Edit Image")
        
        # Store original dimensions for scaling back later
        orig_img_height, orig_img_width = st.session_state.working_img.shape[:2]
        
        # FIXED canvas dimensions - always the same size
        canvas_width = Config.CANVAS_WIDTH
        canvas_height = Config.CANVAS_HEIGHT
        
        # Resize to exactly match canvas dimensions
        working_img_resized = cv2.resize(
            st.session_state.working_img, 
            (canvas_width, canvas_height), 
            interpolation=cv2.INTER_LINEAR
        )
        display_img = Image.fromarray(cv2.cvtColor(working_img_resized, cv2.COLOR_BGR2RGB))
        
        st.caption(f"📐 Canvas: {canvas_width}×{canvas_height} | Original: {orig_img_width}×{orig_img_height}")
        
        canvas_result = CanvasTools.create_erase_canvas(
            display_img, 
            brush_size, 
            st.session_state.canvas_key,
            canvas_width,
            canvas_height
        )

    # Run inference on current edited image (processing outside columns)
    edited_img = st.session_state.working_img.copy()
    
    # Track if the image was actually modified
    image_modified = False
    if canvas_result.image_data is not None:
        new_edited_img = ImageUtils.apply_erase_mask(
            st.session_state.working_img, canvas_result.image_data
        )
        # Check if image actually changed
        if not np.array_equal(new_edited_img, st.session_state.working_img):
            st.session_state.working_img = new_edited_img
            edited_img = new_edited_img
            image_modified = True
            
            # Clear color analysis state only when image is actually modified
            st.session_state.detected_colors_working = []
            st.session_state.detected_colors_frozen = []
            st.session_state.boundary_ring_working = None
            st.session_state.highlighted_color = None
            st.session_state.last_working_img_hash = None  # Force cache refresh

    # Cache inference results to avoid re-running on every rerun
    current_img_hash = hash(edited_img.tobytes())
    if (st.session_state.last_inference_hash != current_img_hash or 
        st.session_state.cached_inference_result is None):
        inference_result = inference_engine.run_inference(edited_img)
        st.session_state.cached_inference_result = inference_result
        st.session_state.last_inference_hash = current_img_hash
    else:
        inference_result = st.session_state.cached_inference_result

    # ------------------------------------------------------------
    # 1. Get or create the current mask (model → refined)
    # ------------------------------------------------------------
    if st.session_state.refined_mask is None:
        # First time → extract best mask from model
        if (inference_result['masks'] is not None and 
            len(inference_result['masks']) > 0):
            scores = [d[4] if len(d) > 4 else 0 for d in inference_result['detections']]
            best_idx = np.argmax(scores)
            raw_mask = inference_result['masks'][best_idx]

            orig_size = inference_result['orig_size']
            padded_size = inference_result['padded_size']
            scale = inference_result.get('scale', 1.0)

            # Use the same mask resizing logic as the working inference code
            mask_resized = MaskPostprocessor.resize_mask_to_original(
                raw_mask, scale, orig_size, padded_size
            )
            model_mask = (mask_resized > 0.5).astype(np.uint8) * 255
            st.session_state.refined_mask = model_mask
        else:
            h, w = edited_img.shape[:2]
            st.session_state.refined_mask = np.zeros((h, w), dtype=np.uint8)

    current_mask = st.session_state.refined_mask

    # ------------------------------------------------------------
    # Process ROI segmentation if a box was selected
    # ------------------------------------------------------------
    if st.session_state.pending_roi_segment is not None:
        roi = st.session_state.pending_roi_segment
        x1, y1, x2, y2 = roi['x1'], roi['y1'], roi['x2'], roi['y2']
        
        # Extract ROI from edited image
        roi_img = edited_img[y1:y2, x1:x2].copy()
        
        if roi_img.size > 0 and roi_img.shape[0] > 10 and roi_img.shape[1] > 10:
            # Run inference on ROI
            roi_inference = inference_engine.run_inference(roi_img)
            
            if (roi_inference['masks'] is not None and 
                len(roi_inference['masks']) > 0):
                # Get the best mask from ROI inference
                scores = [d[4] if len(d) > 4 else 0 for d in roi_inference['detections']]
                best_idx = np.argmax(scores)
                roi_mask_raw = roi_inference['masks'][best_idx]
                
                # Resize mask to ROI size
                orig_size = roi_inference['orig_size']
                padded_size = roi_inference['padded_size']
                scale = roi_inference.get('scale', 1.0)
                
                roi_mask_resized = MaskPostprocessor.resize_mask_to_original(
                    roi_mask_raw, scale, orig_size, padded_size
                )
                roi_mask_binary = (roi_mask_resized > 0.5).astype(np.uint8) * 255
                
                # Ensure ROI mask matches ROI image size
                if roi_mask_binary.shape[:2] != roi_img.shape[:2]:
                    roi_mask_binary = cv2.resize(
                        roi_mask_binary,
                        (roi_img.shape[1], roi_img.shape[0]),
                        interpolation=cv2.INTER_NEAREST
                    )
                
                # Merge ROI mask into existing mask, preserving user edits
                # Only update the ROI region, keep everything else as is
                if current_mask is None:
                    h, w = edited_img.shape[:2]
                    current_mask = np.zeros((h, w), dtype=np.uint8)
                
                # Ensure mask is the right size
                if current_mask.shape[:2] != edited_img.shape[:2]:
                    h, w = edited_img.shape[:2]
                    current_mask = cv2.resize(
                        current_mask,
                        (w, h),
                        interpolation=cv2.INTER_NEAREST
                    )
                
                # Merge: combine ROI mask with existing mask in the ROI region
                # Use OR operation to add new segmentation while preserving existing edits
                current_mask[y1:y2, x1:x2] = np.maximum(
                    current_mask[y1:y2, x1:x2],
                    roi_mask_binary
                )
                
                st.session_state.refined_mask = current_mask.copy()
                st.success(f"✅ Segmented region at ({x1}, {y1}) to ({x2}, {y2})")
            else:
                st.warning("No detections found in selected region")
        else:
            st.warning("Selected region is too small")
        
        # Clear pending ROI
        st.session_state.pending_roi_segment = None
        st.session_state.mask_canvas_key += 1  # Reset canvas to clear the box
        st.rerun()

    # ------------------------------------------------------------
    # 2. MASK REFINEMENT CANVAS (in col2)
    # ------------------------------------------------------------
    with col2:
        st.markdown("### ✏️ Refine Tattoo Mask")
        
        col_canvas, col_tools = st.columns([4, 1])

        with col_canvas:
            # Store original dimensions for scaling strokes back later
            orig_height, orig_width = edited_img.shape[:2]
            
            # Overlay current mask for visual feedback (at original size)
            overlay = edited_img.copy()
            mask_color = np.zeros_like(overlay)
            mask_color[:] = (220, 50, 80)  # red-purple
            
            # Ensure current_mask is not None and has proper shape
            if current_mask is not None and current_mask.shape[:2] == overlay.shape[:2]:
                mask_bool = (current_mask // 255).astype(bool)
                blended = cv2.addWeighted(overlay, 0.7, mask_color, 0.3, 0)
                overlay = np.where(mask_bool[..., None], blended, overlay)
            else:
                # Fallback: just show original image
                st.warning("Mask shape mismatch, showing original image")
            
            # FIXED canvas dimensions - always the same size
            display_width = Config.MASK_CANVAS_WIDTH
            display_height = Config.MASK_CANVAS_HEIGHT
            
            # Resize to exactly match canvas dimensions
            overlay_resized = cv2.resize(overlay, (display_width, display_height), interpolation=cv2.INTER_LINEAR)
            overlay_rgb = cv2.cvtColor(overlay_resized, cv2.COLOR_BGR2RGB)
            
            # Show display info and tool mode
            current_tool = st.session_state.get("mask_tool", "add")
            tool_hint = ""
            if current_tool == "box_select":
                tool_hint = " | 📦 Draw a box to segment that region"
            elif current_tool == "add":
                tool_hint = " | 🖌️ Draw to add to mask"
            elif current_tool == "erase":
                tool_hint = " | 🗑️ Draw to erase from mask"
            
            st.caption(f"📐 Canvas: {display_width}×{display_height} | Original: {orig_width}×{orig_height}{tool_hint}")

            # Determine drawing mode based on tool
            current_tool = st.session_state.get("mask_tool", "add")
            if current_tool == "box_select":
                drawing_mode = "rect"
                stroke_color = "rgba(0, 255, 0, 0.8)"  # Green for box selection
                fill_color = "rgba(0, 255, 0, 0.1)"
            else:
                drawing_mode = "freedraw"
                stroke_color = "rgba(255, 0, 0, 1)" if current_tool == "add" else "rgba(0, 0, 0, 1)"
                fill_color = "rgba(255, 100, 100, 0.5)"

            canvas = st_canvas(
                fill_color=fill_color,
                stroke_width=st.session_state.mask_stroke_size if current_tool != "box_select" else 2,
                stroke_color=stroke_color,
                background_image=Image.fromarray(overlay_rgb),
                drawing_mode=drawing_mode,
                key=f"mask_refiner_{st.session_state.mask_canvas_key}",
                height=display_height,
                width=display_width,
                update_streamlit=True,
            )

            # Handle box selection for region segmentation
            if current_tool == "box_select" and canvas.json_data is not None:
                import json
                try:
                    # Parse JSON data to get rectangle coordinates
                    json_str = canvas.json_data
                    if isinstance(json_str, str):
                        data = json.loads(json_str)
                    else:
                        data = json_str
                    
                    # Handle different JSON structures
                    objects = []
                    if isinstance(data, list):
                        objects = data
                    elif isinstance(data, dict):
                        if "objects" in data:
                            objects = data["objects"]
                        elif "drawings" in data:
                            objects = data["drawings"]
                        else:
                            # Try to find any list of objects
                            for key, value in data.items():
                                if isinstance(value, list):
                                    objects = value
                                    break
                    
                    # Find rectangle objects
                    for obj in objects:
                        obj_type = obj.get("type") if isinstance(obj, dict) else None
                        if obj_type == "rect":
                            # Get rectangle coordinates (x, y, width, height)
                            x = obj.get("left", obj.get("x", 0))
                            y = obj.get("top", obj.get("y", 0))
                            w = obj.get("width", obj.get("w", 0))
                            h = obj.get("height", obj.get("h", 0))
                            
                            # Only process if rectangle has valid size
                            if w > 10 and h > 10:
                                # Scale coordinates from display size to original image size
                                scale_x = orig_width / display_width
                                scale_y = orig_height / display_height
                                
                                # Convert to original image coordinates
                                orig_x1 = int(x * scale_x)
                                orig_y1 = int(y * scale_y)
                                orig_x2 = int((x + w) * scale_x)
                                orig_y2 = int((y + h) * scale_y)
                                
                                # Clamp to image boundaries
                                orig_x1 = max(0, min(orig_x1, orig_width - 1))
                                orig_y1 = max(0, min(orig_y1, orig_height - 1))
                                orig_x2 = max(0, min(orig_x2, orig_width))
                                orig_y2 = max(0, min(orig_y2, orig_height))
                                
                                # Ensure valid rectangle
                                if orig_x2 > orig_x1 and orig_y2 > orig_y1:
                                    # Store ROI for processing
                                    st.session_state.pending_roi_segment = {
                                        'x1': orig_x1, 'y1': orig_y1,
                                        'x2': orig_x2, 'y2': orig_y2
                                    }
                                    st.rerun()
                                    break  # Process only the first valid rectangle
                except Exception as e:
                    # Silently handle parsing errors - user might be in the middle of drawing
                    pass
            
            # Auto-apply drawn strokes (for add/erase tools)
            elif canvas.image_data is not None and current_tool != "box_select":
                drawn = np.array(canvas.image_data).astype(np.uint8)
                
                # Get the alpha channel to detect actual strokes
                alpha_channel = drawn[:, :, 3]  # Alpha channel shows where user drew
                
                # Strokes are where alpha is high (user drew something)
                stroke_mask = alpha_channel > 200  # Detect where user actually drew
                
                if current_tool == "erase":
                    # For erase tool, look for black strokes (RGB all low) where alpha is high
                    is_black = (drawn[:, :, 0] < 50) & (drawn[:, :, 1] < 50) & (drawn[:, :, 2] < 50)
                    stroke_pixels = stroke_mask & is_black
                else:
                    # For add tool, look for red strokes (high R, low G/B) where alpha is high
                    is_red = (drawn[:, :, 0] > 150) & (drawn[:, :, 1] < 150) & (drawn[:, :, 2] < 150)
                    stroke_pixels = stroke_mask & is_red
                
                if np.sum(stroke_pixels) > 0:
                    # Scale strokes from display size to original size
                    if stroke_pixels.shape != current_mask.shape:
                        stroke_pixels_scaled = cv2.resize(
                            stroke_pixels.astype(np.uint8), 
                            (current_mask.shape[1], current_mask.shape[0]),
                            interpolation=cv2.INTER_NEAREST  # Changed to NEAREST to preserve binary mask
                        ) > 0
                    else:
                        stroke_pixels_scaled = stroke_pixels
                    
                    before = np.sum(current_mask > 0)
                    if current_tool == "erase":
                        current_mask[stroke_pixels_scaled] = 0
                    else:
                        current_mask[stroke_pixels_scaled] = 255
                    after = np.sum(current_mask > 0)
                    
                    # Only update if mask actually changed
                    if before != after:
                        st.session_state.refined_mask = current_mask.copy()
                        
                        # Clear color analysis state when mask is modified
                        st.session_state.detected_colors_working = []
                        st.session_state.detected_colors_frozen = []
                        st.session_state.boundary_ring_working = None
                        st.session_state.highlighted_color = None
                        st.session_state.last_mask_hash = None

        with col_tools:
            # Show current tool status
            current_tool = st.session_state.get("mask_tool", "add")
            
            # Stroke size slider
            st.session_state.mask_stroke_size = st.slider(
                "Stroke Size",
                min_value=5,
                max_value=100,
                value=st.session_state.mask_stroke_size,
                step=5,
                help="Adjust brush size for mask refinement"
            )
            
            st.markdown("---")
            
            # Tool buttons
            if st.button("🖌️ Add to Mask", use_container_width=True, 
                       type="primary" if current_tool == "add" else "secondary"):
                st.session_state.mask_tool = "add"
                st.session_state.mask_canvas_key += 1
                st.session_state.prev_canvas_json = None  # Reset canvas state
                st.rerun()
            
            if st.button("🗑️ Erase from Mask", use_container_width=True,
                       type="primary" if current_tool == "erase" else "secondary"):
                st.session_state.mask_tool = "erase"
                st.session_state.mask_canvas_key += 1
                st.session_state.prev_canvas_json = None  # Reset canvas state
                st.rerun()
            
            if st.button("📦 Segment Region", use_container_width=True,
                       type="primary" if current_tool == "box_select" else "secondary",
                       help="Draw a box to segment that specific area"):
                st.session_state.mask_tool = "box_select"
                st.session_state.mask_canvas_key += 1
                st.session_state.prev_canvas_json = None  # Reset canvas state
                st.rerun()

            st.markdown("---")
            
            # Reset buttons - NO NESTED COLUMNS
            if st.button("🔄 Reset to Model Mask", use_container_width=True):
                # Re-run inference to get fresh model mask
                inference_result = inference_engine.run_inference(edited_img)
                if (inference_result['masks'] is not None and 
                    len(inference_result['masks']) > 0):
                    scores = [d[4] if len(d) > 4 else 0 for d in inference_result['detections']]
                    best_idx = np.argmax(scores)
                    raw_mask = inference_result['masks'][best_idx]

                    orig_size = inference_result['orig_size']
                    padded_size = inference_result['padded_size']
                    scale = inference_result.get('scale', 1.0)

                    # Use the same mask resizing logic as the working inference code
                    mask_resized = MaskPostprocessor.resize_mask_to_original(
                        raw_mask, scale, orig_size, padded_size
                    )
                    model_mask = (mask_resized > 0.5).astype(np.uint8) * 255
                    st.session_state.refined_mask = model_mask
                else:
                    h, w = edited_img.shape[:2]
                    st.session_state.refined_mask = np.zeros((h, w), dtype=np.uint8)
                
                # Clear color analysis state when mask is reset
                st.session_state.detected_colors_working = []
                st.session_state.detected_colors_frozen = []
                st.session_state.boundary_ring_working = None
                st.session_state.highlighted_color = None
                st.session_state.last_mask_hash = None
                
                st.session_state.mask_canvas_key += 1
                st.session_state.prev_canvas_json = None  # Reset canvas state
                st.rerun()
    
    # Create boundary from current mask (single extraction, not duplicate)
    # Ensure the refined_mask is properly converted to binary (0 or 255, not 0 or 1)
    if st.session_state.refined_mask is not None:
        # Convert to binary mask with values 0 or 255
        binary_mask = ((st.session_state.refined_mask > 127) * 255).astype(np.uint8)
        # Verify conversion
        unique_vals = np.unique(binary_mask)
        if len(unique_vals) > 2:
            st.sidebar.error(f"❌ Binary mask has {len(unique_vals)} unique values (expected 2)")
    else:
        binary_mask = np.zeros(current_mask.shape, dtype=np.uint8)
    
    # Fixed boundary width at 7.5%
    boundary_fraction = 0.075
    
    # Ensure boundary_ring is always initialized
    try:
        if np.any(binary_mask):  # Only extract if mask has content
            # Extract boundary ring from the mask
            boundary_ring = MaskPostprocessor.extract_boundary_ring_from_binary_mask(
                edited_img, binary_mask, boundary_fraction=boundary_fraction
            )
            # Ensure boundary_ring is not None
            if boundary_ring is None:
                boundary_ring = np.zeros_like(edited_img)
            # Debug
            boundary_pixels = np.sum(boundary_ring > 0)
            if boundary_pixels == 0:
                st.warning(f"⚠️ Mask has {np.sum(binary_mask)} pixels but boundary extraction returned 0 pixels")
        else:
            # Create empty boundary if mask is empty
            boundary_ring = np.zeros_like(edited_img)
    except Exception as e:
        # Fallback: create empty boundary on error
        st.warning(f"⚠️ Error extracting boundary ring: {str(e)}")
        boundary_ring = np.zeros_like(edited_img)
    
    # Store the boundary ring for analysis (only the outer edge region, not the entire mask)
    # This is the specific region inside the boundary that we want to analyze
    if boundary_ring is not None and np.any(boundary_ring > 0):
        # Store the boundary ring image for analysis
        st.session_state.boundary_ring_for_analysis = boundary_ring.copy()
    else:
        st.session_state.boundary_ring_for_analysis = None

    # ------------------------------------------------------------
    # TWO-COLUMN LAYOUT: Boundary Ring + Color Analysis
    # ------------------------------------------------------------
    st.markdown("---")
    col_boundary, col_colors = st.columns([1, 1])

    with col_boundary:
        st.subheader("Boundary Ring with Context")
        
        # Debug check
        if boundary_ring is None:
            st.error("❌ Boundary ring is None!")
        elif np.sum(boundary_ring > 0) == 0:
            st.warning(f"⚠️ Boundary ring has 0 colored pixels (shape: {boundary_ring.shape})")

        # Display mode selector
        col_fade, col_mode = st.columns([2, 1])
        with col_fade:
            fade_alpha = st.slider(
                "Background Opacity", 0.05, 0.60, 0.27, 0.02,
                help="Lower = more focus on tattoo edge colors"
            )
        with col_mode:
            show_debug_view = st.checkbox("Debug View", value=False, help="Show mask and boundary separately")

        # Use the CURRENT boundary ring for display
        if show_debug_view:
            # Debug view: show mask and boundary side by side
            col_debug1, col_debug2 = st.columns(2)
            with col_debug1:
                st.write("**Current Mask**")
                mask_display = np.stack([binary_mask * 255] * 3, axis=-1)
                mask_display_resized = ImageUtils.resize_for_display(mask_display)
                # Convert PIL Image to numpy array to avoid MediaFileHandler caching issues
                if isinstance(mask_display_resized, Image.Image):
                    mask_display_resized = np.array(mask_display_resized)
                st.image(mask_display_resized, channels="RGB")
                st.caption(f"📐 Canvas: 450×300")
            with col_debug2:
                st.write("**Boundary Ring**")
                if boundary_ring is not None:
                    boundary_display = ImageUtils.resize_for_display(boundary_ring)
                    # Convert PIL Image to numpy array to avoid MediaFileHandler caching issues
                    if isinstance(boundary_display, Image.Image):
                        boundary_display = np.array(boundary_display)
                    st.image(boundary_display, channels="RGB")
                    st.caption(f"📐 Canvas: 450×300")
                else:
                    st.write("No boundary generated")
        else:
            # Normal view: overlay boundary on faded image
            # Proper overlay: fade background, show boundary at full brightness
            if boundary_ring is not None and np.any(boundary_ring > 0):
                # Create faded background
                enhanced = (edited_img * fade_alpha).astype(np.uint8)
                # Overlay boundary pixels at full brightness
                boundary_mask = np.any(boundary_ring > 30, axis=-1)  # Where boundary exists
                enhanced[boundary_mask] = boundary_ring[boundary_mask]
            else:
                enhanced = edited_img
            
            # Apply color highlighting if a color is selected
            highlighted_color_idx = st.session_state.get('highlighted_color')
            working_colors_check = st.session_state.get("detected_colors_working", [])
            if (highlighted_color_idx is not None and 
                st.session_state.pixel_classifications is not None and
                working_colors_check and 
                0 <= highlighted_color_idx < len(working_colors_check)):
                
                # Get the color name to highlight
                color_to_highlight = working_colors_check[highlighted_color_idx].get('color')
                
                # Get image dimensions
                eh, ew = enhanced.shape[:2]
                
                # Create highlight overlay (same size as enhanced image) - use BGR format
                highlight_overlay = np.zeros((eh, ew, 3), dtype=np.uint8)
                
                # Highlight pixels of the selected color
                # pixel_classifications coordinates are relative to boundary ring, which matches original image size
                highlighted_count = 0
                for (x, y), pixel_color in st.session_state.pixel_classifications.items():
                    if pixel_color == color_to_highlight:
                        # Clamp coordinates to image size
                        if 0 <= y < eh and 0 <= x < ew:
                            # Draw a bright red highlight (BGR format: Blue=0, Green=0, Red=255)
                            # Use a slightly larger circle for better visibility
                            cv2.circle(highlight_overlay, (x, y), 3, (0, 0, 255), -1)  # Red in BGR
                            highlighted_count += 1
                
                if highlighted_count > 0:
                    # Create mask for highlighted pixels
                    highlight_mask = np.any(highlight_overlay > 0, axis=-1)
                    
                    # Blend: fade non-highlighted areas, keep highlighted areas bright with red tint
                    enhanced_blended = enhanced.copy()
                    # Fade non-highlighted areas more
                    enhanced_blended[~highlight_mask] = (enhanced_blended[~highlight_mask] * 0.4).astype(np.uint8)
                    # Add red tint to highlighted pixels (blend red overlay with original)
                    enhanced_blended[highlight_mask] = cv2.addWeighted(
                        enhanced_blended[highlight_mask], 0.6,
                        highlight_overlay[highlight_mask], 0.4, 0
                    )
                    enhanced = enhanced_blended
                    
                    st.info(f"🔴 Highlighting {color_to_highlight.replace('_', ' ').title()}: {highlighted_count} pixels")

            # Resize for display only - ensure image is always shown
            try:
                enhanced_display = ImageUtils.resize_for_display(enhanced)
                # Convert PIL Image to numpy array to avoid MediaFileHandler caching issues
                if isinstance(enhanced_display, Image.Image):
                    enhanced_display = np.array(enhanced_display)
                st.image(enhanced_display, channels="RGB")
                st.caption(f"📐 Canvas: 450×300")
            except Exception as e:
                # Fallback: show original image if display fails
                st.error(f"Error displaying enhanced image: {str(e)}")
                try:
                    fallback_display = ImageUtils.resize_for_display(edited_img)
                    # Convert PIL Image to numpy array to avoid MediaFileHandler caching issues
                    if isinstance(fallback_display, Image.Image):
                        fallback_display = np.array(fallback_display)
                    st.image(fallback_display, channels="RGB")
                    st.caption(f"📐 Canvas: 450×300 (fallback)")
                except:
                    st.error("Failed to display image")

        # Skin Profile Selection Section
        st.markdown("---")
        st.markdown("### 🎨 Skin Profile Selection")
        
        col_skin1, col_skin2 = st.columns([2, 1])
        
        with col_skin1:
            if st.session_state.skin_profile is not None:
                p = st.session_state.skin_profile
                st.success("✅ Skin profile active")
                with st.expander("View Skin Profile Details"):
                    st.write(f"**Mean RGB:** ({p['mean_rgb'][0]:.1f}, {p['mean_rgb'][1]:.1f}, {p['mean_rgb'][2]:.1f})")
                    st.write(f"**RGB Tolerance:** {p['tol_rgb']}")
                    st.write(f"**Mean HSV:** H={p['mean_hsv'][0]:.1f}° S={p['mean_hsv'][1]:.1f}% V={p['mean_hsv'][2]:.1f}%")
                    st.write(f"**HSV Tolerance:** H={p['tol_hsv'][0]:.1f}° S={p['tol_hsv'][1]:.1f}% V={p['tol_hsv'][2]:.1f}%")
            else:
                st.info("No skin profile set. Select a skin region to improve color classification.")
        
        with col_skin2:
            if st.button("🖱️ Select Skin Region", use_container_width=True, 
                        type="primary" if st.session_state.skin_select_mode else "secondary"):
                st.session_state.skin_select_mode = not st.session_state.skin_select_mode
                if not st.session_state.skin_select_mode:
                    st.session_state.skin_select_canvas_key += 1
                st.rerun()
            
            if st.session_state.skin_profile is not None:
                if st.button("🗑️ Clear Skin Profile", use_container_width=True):
                    st.session_state.skin_profile = None
                    st.session_state.skin_select_canvas_key += 1
                    # Re-run analysis without skin profile
                    if st.session_state.get("show_color_analysis", False):
                        st.session_state.detected_colors_working = None
                    st.rerun()
        
        # Skin selection canvas (shown when in selection mode)
        if st.session_state.skin_select_mode:
            st.info("📌 **Skin Selection Mode Active:** Draw a rectangle on the image below to select a skin patch.")
            
            # Display the original edited image for skin selection
            orig_height, orig_width = edited_img.shape[:2]
            display_width = Config.MASK_CANVAS_WIDTH
            display_height = Config.MASK_CANVAS_HEIGHT
            
            # Resize image for canvas
            img_for_skin_select = cv2.resize(edited_img, (display_width, display_height), interpolation=cv2.INTER_LINEAR)
            img_rgb = cv2.cvtColor(img_for_skin_select, cv2.COLOR_BGR2RGB)
            
            st.caption(f"📐 Canvas: {display_width}×{display_height} | Original: {orig_width}×{orig_height}")
            
            # Canvas for skin selection
            skin_canvas = st_canvas(
                fill_color="rgba(0, 255, 0, 0.1)",
                stroke_width=2,
                stroke_color="rgba(0, 255, 0, 0.8)",
                background_image=Image.fromarray(img_rgb),
                drawing_mode="rect",
                key=f"skin_select_{st.session_state.skin_select_canvas_key}",
                height=display_height,
                width=display_width,
                update_streamlit=True,
            )
            
            # Process skin selection
            if skin_canvas.json_data is not None:
                import json
                try:
                    json_str = skin_canvas.json_data
                    if isinstance(json_str, str):
                        data = json.loads(json_str)
                    else:
                        data = json_str
                    
                    objects = []
                    if isinstance(data, list):
                        objects = data
                    elif isinstance(data, dict):
                        if "objects" in data:
                            objects = data["objects"]
                        elif "drawings" in data:
                            objects = data["drawings"]
                    
                    # Find rectangle objects
                    for obj in objects:
                        if obj.get("type") == "rect":
                            x = obj.get("left", 0)
                            y = obj.get("top", 0)
                            w = obj.get("width", 0)
                            h = obj.get("height", 0)
                            
                            if w > 10 and h > 10:
                                # Scale coordinates from display to original image
                                scale_x = orig_width / display_width
                                scale_y = orig_height / display_height
                                
                                orig_x1 = int(x * scale_x)
                                orig_y1 = int(y * scale_y)
                                orig_x2 = int((x + w) * scale_x)
                                orig_y2 = int((y + h) * scale_y)
                                
                                # Clamp to image boundaries
                                orig_x1 = max(0, min(orig_x1, orig_width - 1))
                                orig_y1 = max(0, min(orig_y1, orig_height - 1))
                                orig_x2 = max(0, min(orig_x2, orig_width))
                                orig_y2 = max(0, min(orig_y2, orig_height))
                                
                                if orig_x2 > orig_x1 and orig_y2 > orig_y1:
                                    st.session_state.pending_skin_profile = {
                                        'x1': orig_x1, 'y1': orig_y1,
                                        'x2': orig_x2, 'y2': orig_y2
                                    }
                                    break
                except Exception as e:
                    pass
        
        # Process pending skin profile
        if st.session_state.pending_skin_profile is not None:
            roi = st.session_state.pending_skin_profile
            x1, y1, x2, y2 = roi['x1'], roi['y1'], roi['x2'], roi['y2']
            
            # Extract region from edited image
            region = edited_img[y1:y2, x1:x2].copy()
            
            if region.size > 0 and region.shape[0] > 10 and region.shape[1] > 10:
                # Convert BGR to RGB
                region_rgb = cv2.cvtColor(region, cv2.COLOR_BGR2RGB)
                arr = region_rgb.reshape(-1, 3).astype(float)
                
                if arr.shape[0] > 0:
                    # Compute mean and std
                    mean_rgb = tuple(np.mean(arr, axis=0).tolist())
                    std_rgb = tuple(np.std(arr, axis=0).tolist())
                    
                    # Compute HSV for all pixels
                    hsv_list = np.array([rgb_to_hsv(int(px[0]), int(px[1]), int(px[2])) for px in arr])
                    mean_hsv = tuple(np.mean(hsv_list, axis=0).tolist())
                    std_hsv = tuple(np.std(hsv_list, axis=0).tolist())
                    
                    # Adaptive tolerances
                    tol_rgb = (
                        max(18, int(std_rgb[0] * 1.6 + 10)),
                        max(18, int(std_rgb[1] * 1.6 + 10)),
                        max(18, int(std_rgb[2] * 1.6 + 10))
                    )
                    tol_h = max(8.0, float(std_hsv[0] * 1.6 + 6.0))
                    tol_s = max(8.0, float(std_hsv[1] * 1.6 + 6.0))
                    tol_v = max(10.0, float(std_hsv[2] * 1.6 + 8.0))
                    
                    st.session_state.skin_profile = {
                        "mean_rgb": tuple(map(float, mean_rgb)),
                        "std_rgb": tuple(map(float, std_rgb)),
                        "tol_rgb": tol_rgb,
                        "mean_hsv": tuple(map(float, mean_hsv)),
                        "std_hsv": tuple(map(float, std_hsv)),
                        "tol_hsv": (tol_h, tol_s, tol_v)
                    }
                    
                    st.success(f"✅ Skin profile created from region ({x1}, {y1}) to ({x2}, {y2})")
                    
                    # Re-run analysis with new skin profile
                    if st.session_state.get("show_color_analysis", False):
                        st.session_state.detected_colors_working = None
            
            st.session_state.pending_skin_profile = None
            st.session_state.skin_select_mode = False
            st.session_state.skin_select_canvas_key += 1
            st.rerun()

        st.markdown("---")
        
        # Color Analysis button
        if st.button("Perform Color Analysis", type="primary", use_container_width=True):
            st.session_state.show_color_analysis = True
            st.rerun()
        
        # Highlight status and clear button
        highlighted_color_idx = st.session_state.get('highlighted_color')
        working_colors_check = st.session_state.get("detected_colors_working", [])
        if highlighted_color_idx is not None and working_colors_check and 0 <= highlighted_color_idx < len(working_colors_check):
            color_name = working_colors_check[highlighted_color_idx].get('color', 'Unknown')
            col_hl1, col_hl2 = st.columns([3, 1])
            with col_hl1:
                st.info(f"🔴 Highlighting: {color_name.replace('_', ' ').title()}")
            with col_hl2:
                if st.button("Clear Highlight", use_container_width=True):
                    st.session_state.highlighted_color = None
                    st.rerun()
        
        if st.session_state.get("show_color_analysis", False):
            st.success("✅ Color analysis active!")
        elif st.session_state.boundary_ring_for_analysis is not None and np.any(st.session_state.boundary_ring_for_analysis > 0):
            st.info("Click button to start color analysis")
        else:
            st.warning("No boundary detected")

    # ------------------------------------------------------------
    # COLOR ANALYSIS SECTION - COMPLETE FIX
    # ------------------------------------------------------------
    
    # Initialize color analysis if needed
    if st.session_state.get("show_color_analysis", False):
        if (st.session_state.boundary_ring_for_analysis is not None and 
            (st.session_state.detected_colors_working is None or len(st.session_state.detected_colors_working) == 0)):
            
            # Perform initial color analysis using click_color logic
            # Analyze ONLY the boundary ring region (outer edge of the mask)
            boundary_img = st.session_state.boundary_ring_for_analysis
            
            if boundary_img is not None and np.any(boundary_img > 0):
                # Check image size and downsample if too large for faster processing
                h, w = boundary_img.shape[:2]
                total_pixels = h * w
                
                # Show progress indicator for color analysis
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                # Downsample large images for faster analysis (we don't need pixel-perfect accuracy)
                # Keep max dimension at 1000px for reasonable processing time
                max_dimension = 1000
                if max(h, w) > max_dimension:
                    scale_factor = max_dimension / max(h, w)
                    new_w = int(w * scale_factor)
                    new_h = int(h * scale_factor)
                    boundary_img_resized = cv2.resize(boundary_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                    status_text.info(f"🔄 Downsampling image from {w}x{h} to {new_w}x{new_h} for faster analysis...")
                    # Store scale factor for mapping results back to original coordinates
                    scale_factor_stored = scale_factor
                else:
                    boundary_img_resized = boundary_img
                    scale_factor_stored = 1.0
                
                if total_pixels > 500000:  # > 500K pixels
                    status_text.warning(f"⚠️ Large image detected. Analysis may take 10-30 seconds...")
                else:
                    status_text.info("🔄 Starting color analysis...")
                
                try:
                    # Progress callback function with error handling
                    def update_progress(progress, message):
                        try:
                            progress_bar.progress(min(1.0, max(0.0, progress)))
                            status_text.info(message)
                        except Exception as e:
                            # Silently fail on progress updates - don't break analysis
                            pass
                    
                    # Use the boundary ring analysis function (analyzes only pixels in the boundary ring)
                    # Pass progress callback for updates
                    distribution, pixel_classifications = analyze_boundary_ring_numpy(
                        boundary_img_resized,
                        skin_profile=st.session_state.skin_profile,
                        progress_callback=update_progress
                    )
                    
                    # Scale pixel classifications back to original image coordinates if we downsampled
                    if scale_factor_stored != 1.0:
                        pixel_classifications_scaled = {}
                        for (x, y), color in pixel_classifications.items():
                            # Scale coordinates back to original size
                            orig_x = int(x / scale_factor_stored)
                            orig_y = int(y / scale_factor_stored)
                            pixel_classifications_scaled[(orig_x, orig_y)] = color
                        pixel_classifications = pixel_classifications_scaled
                    progress_bar.progress(1.0)
                    status_text.success("✅ Color analysis complete!")
                except Exception as e:
                    progress_bar.empty()
                    status_text.error(f"❌ Error during color analysis: {str(e)}")
                    st.exception(e)
                    st.session_state.show_color_analysis = False
                    st.rerun()
                
                # Convert to format compatible with existing UI
                colors_data = []
                for item in distribution:
                    color_name = item['color']
                    laser_info = item.get('laser', {})
                    primary = laser_info.get('primary', {})
                    
                    # Get color hex from display map
                    color_hex = COLOR_DISPLAY_MAP.get(color_name, "#999999")
                    # Convert hex to RGB
                    hex_clean = color_hex.lstrip('#')
                    r, g, b = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4))
                    
                    # Calculate HSV
                    h, s, v = rgb_to_hsv(r, g, b)
                    
                    colors_data.append({
                        'color': color_name,
                        'rgb': (r, g, b),
                        'hsv': (h, s, v),
                        'pixel_count': item['count'],
                        'percentage': item['percentage'],
                        'laser': {
                            'wavelength': primary.get('wavelength', 'N/A'),
                            'type': primary.get('type', 'N/A'),
                            'effectiveness': primary.get('effectiveness', 'Unknown'),
                            'spot_size': laser_info.get('spotSize', 'N/A'),
                            'fluence': laser_info.get('fluence', 'N/A'),
                            'notes': laser_info.get('notes', ''),
                            'alternate': laser_info.get('alternate')
                        },
                        'category': color_name.replace('_', ' ').title()
                    })
                
                # Verify no overlaps before storing
                # Build pixel sets per color to verify uniqueness
                pixel_sets = {}
                for (x, y), color in pixel_classifications.items():
                    if color not in pixel_sets:
                        pixel_sets[color] = set()
                    pixel_sets[color].add((x, y))
                
                # Check for any overlapping pixels between colors
                color_list = list(pixel_sets.keys())
                total_overlaps = 0
                for i, color1 in enumerate(color_list):
                    for color2 in color_list[i+1:]:
                        overlap = pixel_sets[color1] & pixel_sets[color2]
                        if overlap:
                            total_overlaps += len(overlap)
                            # Remove from color2 (keep in color1)
                            pixel_sets[color2] -= overlap
                            # Update pixel_classifications
                            for pixel in overlap:
                                if pixel in pixel_classifications:
                                    pixel_classifications[pixel] = color1
                
                if total_overlaps > 0:
                    st.warning(f"⚠️ Fixed {total_overlaps} overlapping pixels - re-running analysis")
                    # Recalculate distribution with corrected classifications
                    counts_corrected = {}
                    for (x, y), color in pixel_classifications.items():
                        if color in ("white", "other", "skin"):
                            continue
                        counts_corrected[color] = counts_corrected.get(color, 0) + 1
                    
                    total_corrected = sum(counts_corrected.values()) or 1
                    colors_data = []
                    for color, count in sorted(counts_corrected.items(), key=lambda kv: kv[1], reverse=True):
                        percentage = (count / total_corrected) * 100.0
                        laser = LASER_DATABASE.get(color, None)
                        primary = laser.get('primary', {}) if laser else {}
                        color_hex = COLOR_DISPLAY_MAP.get(color, "#999999")
                        hex_clean = color_hex.lstrip('#')
                        r, g, b = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4))
                        h, s, v = rgb_to_hsv(r, g, b)
                        
                        colors_data.append({
                            'color': color,
                            'rgb': (r, g, b),
                            'hsv': (h, s, v),
                            'pixel_count': count,
                            'percentage': percentage,
                            'laser': {
                                'wavelength': primary.get('wavelength', 'N/A'),
                                'type': primary.get('type', 'N/A'),
                                'effectiveness': primary.get('effectiveness', 'Unknown'),
                                'spot_size': laser.get('spotSize', 'N/A') if laser else 'N/A',
                                'fluence': laser.get('fluence', 'N/A') if laser else 'N/A',
                                'notes': laser.get('notes', '') if laser else '',
                                'alternate': laser.get('alternate') if laser else None
                            },
                            'category': color.replace('_', ' ').title()
                        })
                
                st.session_state.detected_colors_working = colors_data
                st.session_state.detected_colors_frozen = colors_data.copy()
                # Store the boundary ring for display
                st.session_state.boundary_ring_working = boundary_img.copy()
                st.session_state.pixel_classifications = pixel_classifications
                st.rerun()

    # Safe state access with fallbacks
    working_colors = st.session_state.get("detected_colors_working", [])
    
    # For display purposes, we use boundary_ring
    working_boundary = boundary_ring.copy() if boundary_ring is not None else np.zeros((100, 100, 3), dtype=np.uint8)

    # Handle color deletion (simplified - just remove from list)
    if "pending_color_delete" in st.session_state and st.session_state.pending_color_delete is not None:
        idx_to_delete = st.session_state.pending_color_delete
        
        if 0 <= idx_to_delete < len(working_colors):
            del working_colors[idx_to_delete]
            st.session_state.detected_colors_working = working_colors
            
            if st.session_state.get('highlighted_color') == idx_to_delete:
                st.session_state.highlighted_color = None
        
        st.session_state.pending_color_delete = None
        st.rerun()

    # Color Analysis List in right column
    with col_colors:
        if st.session_state.get("show_color_analysis", False) and working_colors:
            st.markdown("### 💊 Detected Pigments")

            # Reset and Back buttons
            col_reset, col_back = st.columns([1, 1])

            with col_reset:
                if st.button("🔄 Reset All", use_container_width=True):
                    # Clear all color analysis state
                    keys_to_clear = [
                        'detected_colors_frozen', 'detected_colors_working', 
                        'boundary_ring_working', 'highlighted_color', 'pending_color_delete'
                    ]
                    for key in keys_to_clear:
                        if key in st.session_state:
                            del st.session_state[key]
                    
                    st.session_state.show_color_analysis = False
                    st.rerun()

            with col_back:
                if st.button("← Back", use_container_width=True):
                    st.session_state.show_color_analysis = False
                    st.rerun()

            if not working_colors:
                st.warning("⚠️ All colors removed. Reset to start over.")
            else:
                st.info(f"📊 {len(working_colors)} distinct pigment(s) detected")
                
                for idx, color_data in enumerate(working_colors):
                    rgb = color_data['rgb']
                    hsv = color_data['hsv']
                    laser = color_data['laser']
                    intensity = color_data.get('intensity', {})
                    category = color_data['category']
                    
                    # Format color info
                    r, g, b = rgb
                    hex_code = f"#{r:02X}{g:02X}{b:02X}"
                    
                    # Shading indicator
                    has_shading = intensity and intensity.get('has_shading', False)
                    
                    # Calculate remaining coverage
                    total_pixels = color_data['pixel_count']
                    
                    # Color card with delete button
                    col_del, col_info = st.columns([0.5, 5])
                    
                    with col_del:
                        if st.button("×", key=f"del_{idx}", help="Remove this color"):
                            st.session_state.pending_color_delete = idx
                            st.rerun()
                    
                    with col_info:
                        # Get color display hex from COLOR_DISPLAY_MAP
                        color_name = color_data.get('color', category.lower().replace(' ', '_'))
                        display_hex = COLOR_DISPLAY_MAP.get(color_name, hex_code)
                        
                        # Create a clean, flat layout using markdown + expander-style info
                        effectiveness = laser.get('effectiveness', 'Unknown')
                        primary_wavelength = laser.get('wavelength', 'N/A')
                        laser_type = laser.get('type', 'N/A')
                        spot_size = laser.get('spot_size', 'N/A')
                        fluence = laser.get('fluence', 'N/A')
                        notes = laser.get('notes', '')
                        alternate = laser.get('alternate')
                        
                        # Main color card using clean markdown (no nested columns!)
                        st.markdown(f"""
                        <div style="border-left: 8px solid {display_hex}; padding: 12px; margin: 10px 0; border-radius: 8px; background-color: #fafafa;">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong style="font-size: 1.4em; color: #333;">{color_name.replace('_', ' ').title()}</strong>
                                    <span style="margin-left: 15px; font-size: 1.1em; color: #666;">
                                        ({color_data.get('percentage', 0):.1f}%)
                                    </span>
                                </div>
                                <div style="text-align: right;">
                                    <span style="font-size: 1.1em; color: #1e6fde;">{effectiveness}</span>
                                </div>
                            </div>
                            <br>
                            <div style="font-size: 1.1em; color: #222;">
                                <strong>PRIMARY TREATMENT</strong>
                            </div>
                            <div style="color: #555; margin-top: 5px;">
                                Wavelength: {primary_wavelength} nm | Type: {laser_type}
                            </div>
                            <div style="color: #555; margin-top: 3px;">
                                Spot Size: {spot_size} | Fluence: {fluence}
                            </div>
                            {f'<div style="color: #666; margin-top: 5px; font-size: 0.95em;"><strong>ALTERNATE:</strong> {alternate.get("wavelength", "N/A")} nm {alternate.get("type", "")} ({alternate.get("effectiveness", "N/A")})</div>' if alternate else ''}
                            <div style="color: #777; font-size: 0.9em; margin-top: 8px;">
                                Pixels: {total_pixels:,} • {notes if notes else 'Standard treatment parameters'}
                            </div>
                        </div>
                        """, unsafe_allow_html=True)

                        # Highlight button (outside HTML for functionality)
                        is_highlighted = st.session_state.get('highlighted_color') == idx
                        btn_label = "Unhighlight" if is_highlighted else "Highlight"
                        btn_type = "primary" if is_highlighted else "secondary"

                        if st.button(
                            f"{btn_label} this color",
                            key=f"hl_{idx}",
                            use_container_width=True,
                            type=btn_type
                        ):
                            if is_highlighted:
                                st.session_state.highlighted_color = None
                            else:
                                st.session_state.highlighted_color = idx
                            st.rerun()

                        st.markdown("---")
        else:
            # Show message when color analysis is active but no colors detected  
            if st.session_state.get("show_color_analysis", False):
                st.warning("🔄 Performing color analysis...")
                if st.button("Cancel Analysis"):
                    st.session_state.show_color_analysis = False
                    st.rerun()
