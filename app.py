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
    analyze_masked_region_numpy,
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
        # Match patterns like: "2025-12-04 06:48:08.957 MediaFileHandler: Missing file ..."
        if ("MediaFileHandler" in text_str or 
            "Missing file" in text_str or
            ("MediaFileHandler:" in text_str and ("Missing file" in text_str or ".png" in text_str or ".jpg" in text_str))):
            # Completely suppress these messages
            return
        
        # Also check for hash-like filenames (long hex strings) which are typical of MediaFileHandler
        # Pattern: long hex string followed by .png or .jpg
        import re
        if re.search(r'[0-9a-f]{32,}\.(png|jpg|jpeg)', text_str, re.IGNORECASE):
            if "MediaFileHandler" in text_str or "Missing file" in text_str:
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
            # Check for hash-like filenames (long hex strings) which are typical of MediaFileHandler
            import re
            if re.search(r'[0-9a-f]{32,}\.(png|jpg|jpeg)', msg, re.IGNORECASE):
                if "MediaFileHandler" in msg or "Missing file" in msg:
                    return False
            return True
        except:
            return True

# Apply filter to all loggers
for logger_name in ["", "root", "streamlit", "streamlit.runtime", "streamlit.runtime.media_file_manager", "streamlit.web.cli", "streamlit.runtime.media_file_manager.media_file_handler"]:
    logger = logging.getLogger(logger_name)
    logger.addFilter(MediaFileHandlerFilter())
    # Set level to ERROR to suppress WARNING and INFO level MediaFileHandler messages
    logger.setLevel(logging.ERROR)
    
    # Also set handlers to ERROR level
    for handler in logger.handlers:
        handler.setLevel(logging.ERROR)
        handler.addFilter(MediaFileHandlerFilter())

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
from utils.api_client import APIClient
from utils.pixel_highlighting import PixelHighlighter
from utils.pdf_report_generator import PDFReportGenerator
import hashlib
import tempfile
import os
import json
import time
from datetime import datetime

# Import improved color analyzer
from analysis.improved_color_clustering import extract_tattoo_colors, ImprovedColorAnalyzer

# Initialize logger
logger = logging.getLogger(__name__)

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
# INITIALIZE API CLIENT
# -----------------------------
if 'api_client' not in st.session_state:
    st.session_state.api_client = APIClient(base_url="http://localhost:8000")
    try:
        health = st.session_state.api_client.health_check()
        st.sidebar.success("✅ API Connected")
    except:
        st.sidebar.warning("⚠️ API Not Connected - Using local processing")
        st.sidebar.info("Start API: `python -m api.main`")

# -----------------------------
# API UPLOAD STATUS INDICATOR (Sidebar)
# -----------------------------
# Quick check for pending uploads - show in sidebar
shared_upload_dir_check = Path(tempfile.gettempdir()) / "streamlit_uploads"
pending_uploads = []
if shared_upload_dir_check.exists():
    try:
        meta_files = list(shared_upload_dir_check.glob("*.meta"))
        for meta_file in meta_files:
            try:
                with open(meta_file, "r") as f:
                    meta = json.load(f)
                    if meta.get("status") == "pending":
                        pending_uploads.append(meta.get("filename", "unknown"))
            except:
                pass
    except:
        pass

if pending_uploads:
    st.sidebar.warning(f"📤 {len(pending_uploads)} pending upload(s)")
    st.sidebar.caption("Click button below to load")
    if st.sidebar.button("🔄 Refresh & Load Images", use_container_width=True, type="primary"):
        # Force re-check by clearing processed list for these files
        if "processed_api_uploads" in st.session_state:
            for filename in pending_uploads:
                st.session_state.processed_api_uploads.discard(filename)
        st.rerun()
else:
    st.sidebar.info("✅ No pending uploads")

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

# Track mask changes for auto-update
if "mask_update_pending" not in st.session_state:
    st.session_state.mask_update_pending = False
if "use_api_processing" not in st.session_state:
    st.session_state.use_api_processing = True  # Toggle to use API or local processing


# -----------------------------
# CHECK FOR API-UPLOADED IMAGES
# -----------------------------
# Check for images uploaded via API in shared directory
shared_upload_dir = Path(tempfile.gettempdir()) / "streamlit_uploads"
shared_upload_dir.mkdir(exist_ok=True)

# Display upload directory info in sidebar (for debugging)
if st.sidebar.checkbox("Show Upload Directory Info", value=False):
    st.sidebar.info(f"Upload dir: {shared_upload_dir}")
    if shared_upload_dir.exists():
        files = list(shared_upload_dir.glob("*"))
        st.sidebar.write(f"Files: {len(files)}")
        for f in files[:5]:  # Show first 5
            st.sidebar.text(f"  - {f.name}")

# Initialize tracking for processed API uploads
if "processed_api_uploads" not in st.session_state:
    st.session_state.processed_api_uploads = set()

# Check for new API-uploaded images
api_uploaded_image = None
debug_info = []  # For debugging

if shared_upload_dir.exists():
    # Find all metadata files
    metadata_files = list(shared_upload_dir.glob("*.meta"))
    debug_info.append(f"Found {len(metadata_files)} metadata file(s)")
    
    for metadata_path in sorted(metadata_files, key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            with open(metadata_path, "r") as f:
                metadata = json.load(f)
            
            filename = metadata.get("filename")
            file_path_str = metadata.get("file_path", "")
            file_path = Path(file_path_str)
            auto_process = metadata.get("auto_process", True)
            status = metadata.get("status", "pending")
            
            debug_info.append(f"Checking: {filename}, status: {status}")
            
            # Skip if already processed
            if filename in st.session_state.processed_api_uploads:
                debug_info.append(f"  → Already processed, skipping")
                continue
            
            # Check if image file exists
            if not file_path.exists():
                debug_info.append(f"  → File not found: {file_path}")
                # Try alternative path construction
                file_path = shared_upload_dir / filename
                debug_info.append(f"  → Trying alternative: {file_path}")
            
            if file_path.exists() and file_path.is_file():
                # Load the image
                img = cv2.imread(str(file_path))
                if img is not None:
                    debug_info.append(f"  → Image loaded successfully: {img.shape}")
                    api_uploaded_image = {
                        "image": img,
                        "filename": filename,
                        "auto_process": auto_process,
                        "metadata_path": metadata_path
                    }
                    # Mark as processed
                    st.session_state.processed_api_uploads.add(filename)
                    break  # Process one at a time
                else:
                    debug_info.append(f"  → Failed to load image with cv2.imread")
            else:
                debug_info.append(f"  → File path invalid or not a file")
        except Exception as e:
            debug_info.append(f"  → Error: {str(e)}")
            # Show error in sidebar for debugging
            if st.sidebar.checkbox("Show API Upload Debug Info", value=False):
                st.sidebar.error(f"Error processing {metadata_path.name}: {str(e)}")

# Show debug info if enabled
if st.sidebar.checkbox("Show API Upload Debug Info", value=False) and debug_info:
    with st.sidebar.expander("Debug Info"):
        for info in debug_info:
            st.text(info)

# Process API-uploaded image
if api_uploaded_image is not None:
    img = api_uploaded_image["image"]
    filename = api_uploaded_image["filename"]
    auto_process = api_uploaded_image["auto_process"]
    
    # Set images in session state
    st.session_state.orig_img = img
    st.session_state.working_img = img.copy()
    
    # Reset analysis state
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
    st.session_state.last_uploaded_file_id = f"api_{filename}"
    
    # Show success message prominently
    st.success(f"✅ Image loaded from API: {filename}")
    st.info("🔄 Processing will start automatically...")
    
    # Clean up metadata file (optional - keep image for reference)
    try:
        if api_uploaded_image.get("metadata_path"):
            metadata_path = Path(api_uploaded_image["metadata_path"])
            if metadata_path.exists():
                # Update metadata to mark as processed
                with open(metadata_path, "r") as f:
                    metadata = json.load(f)
                metadata["status"] = "processed"
                metadata["processed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
                with open(metadata_path, "w") as f:
                    json.dump(metadata, f)
    except Exception as e:
        # Silently handle metadata update errors
        pass
    
    # Trigger rerun to start processing
    st.rerun()
elif pending_uploads and len(pending_uploads) > 0:
    # Show notification if there are pending uploads but they weren't loaded
    st.info(f"📤 {len(pending_uploads)} image(s) waiting to be loaded. Click '🔄 Refresh & Load Images' in the sidebar to load them.")

# -----------------------------
# MANUAL UPLOAD IMAGE
# -----------------------------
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
                        
                        # Calculate mask hash to detect changes for auto-update
                        current_mask_hash = hashlib.md5(current_mask.tobytes()).hexdigest()
                        
                        # If mask changed, trigger auto-update via API
                        if st.session_state.last_mask_hash != current_mask_hash:
                            st.session_state.last_mask_hash = current_mask_hash
                            st.session_state.mask_update_pending = True
                            
                            # Clear old results (will be updated by API automatically)
                            st.session_state.detected_colors_working = []
                            st.session_state.detected_colors_frozen = []
                            st.session_state.boundary_ring_working = None
                            st.session_state.boundary_ring_for_analysis = None
                            st.session_state.highlighted_color = None
                            st.session_state.pixel_classifications = None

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
    
    # ========================================================================
    # AUTO-UPDATE: Process mask when it changes (extract boundary + colors)
    # ========================================================================
    # Only process if pending AND not already processing (prevent infinite loop)
    if (st.session_state.mask_update_pending and 
        st.session_state.refined_mask is not None and 
        st.session_state.use_api_processing and
        not st.session_state.get('_processing_mask', False)):  # Guard against infinite loop
        
        # Set processing flag to prevent re-entry
        st.session_state._processing_mask = True
        
        # Check if API is available
        try:
            health = st.session_state.api_client.health_check()
            api_available = True
        except:
            api_available = False
        
        if api_available:
            with st.spinner("🔄 Updating boundary and color analysis..."):
                try:
                    # FIX: Use ORIGINAL image, not edited_img (which may have erase overlays)
                    # Color analysis must use original image colors, not edited/erased regions
                    original_img = st.session_state.orig_img if st.session_state.orig_img is not None else edited_img
                    
                    # Process edited mask via API (extracts boundary + analyzes colors)
                    result = st.session_state.api_client.process_mask(
                        st.session_state.refined_mask,
                        original_img,  # Use original image for accurate color analysis
                        analyze_colors=True,  # Get colors automatically!
                        skin_profile=st.session_state.get('skin_profile')
                    )
                    
                    # Update everything automatically
                    # Fix: Check if not None instead of truthy (numpy arrays can't be used in boolean context)
                    boundary_img = result.get('boundary_image')
                    if boundary_img is not None:
                        # FIX: Don't clear existing boundary - just update it
                        st.session_state.boundary_ring_for_analysis = boundary_img
                        st.session_state.boundary_ring_working = boundary_img.copy()
                    
                    color_analysis = result.get('color_analysis')
                    if color_analysis is not None:
                        st.session_state.detected_colors_working = color_analysis.get('colors', [])
                        st.session_state.detected_colors_frozen = color_analysis.get('colors', []).copy()
                        st.session_state.pixel_classifications = color_analysis.get('pixel_map_tuples', {})
                        st.session_state.analysis_id = color_analysis.get('analysis_id')
                        # Keep show_color_analysis True so button stays visible
                        st.session_state.show_color_analysis = True
                    
                    # Clear flags BEFORE rerun to prevent infinite loop
                    st.session_state.mask_update_pending = False
                    st.session_state._processing_mask = False
                    st.success("✅ Boundary and color analysis updated automatically!")
                    st.rerun()
                    
                except Exception as e:
                    st.error(f"Auto-update failed: {str(e)}")
                    st.session_state.mask_update_pending = False
                    st.session_state._processing_mask = False
                    # Fall back to local processing
                    api_available = False
        
        if not api_available:
            # Fallback to local processing
            st.session_state.mask_update_pending = False
            st.session_state._processing_mask = False
    
    # ========================================================================
    # LOCAL PROCESSING (fallback if API not available)
    # ========================================================================
    # FIX: Use original image for boundary extraction (not edited_img which may have overlays)
    # Color analysis must use original image colors, not edited/erased regions
    original_img = st.session_state.orig_img if st.session_state.orig_img is not None else edited_img
    
    if st.session_state.refined_mask is not None:
        binary_mask = ((st.session_state.refined_mask > 127) * 255).astype(np.uint8)
    else:
        binary_mask = np.zeros(original_img.shape[:2], dtype=np.uint8) if original_img is not None else np.zeros((100, 100), dtype=np.uint8)
    
    boundary_fraction = 0.075
    
    # Only do local processing if API didn't provide boundary
    # Fix: Check if None explicitly (not truthy) to avoid numpy array boolean issues
    boundary_ring = None
    if st.session_state.boundary_ring_for_analysis is None:
        try:
            if np.any(binary_mask):
                boundary_ring = MaskPostprocessor.extract_boundary_ring_from_binary_mask(
                    original_img, binary_mask, boundary_fraction=boundary_fraction  # Use original image
                )
                if boundary_ring is None:
                    boundary_ring = np.zeros_like(original_img)
            else:
                boundary_ring = np.zeros_like(original_img)
            
            # Fix: Check if not None and has content using np.any() instead of truthy check
            if boundary_ring is not None and np.any(boundary_ring > 0):
                st.session_state.boundary_ring_for_analysis = boundary_ring.copy()
        except Exception as e:
            st.warning(f"⚠️ Error extracting boundary ring: {str(e)}")
            boundary_ring = np.zeros_like(original_img) if original_img is not None else np.zeros((100, 100, 3), dtype=np.uint8)
    else:
        # Use API-provided boundary
        boundary_ring = st.session_state.boundary_ring_for_analysis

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

        # ------------------------------------------------------------
        # Highlighted color preview (PLAIN ORIGINAL IMAGE, no boundary/mask overlay)
        # ------------------------------------------------------------
        highlighted_color_idx = st.session_state.get('highlighted_color')
        working_colors_check = st.session_state.get("detected_colors_working", [])
        if (highlighted_color_idx is not None and
            st.session_state.pixel_classifications is not None and
            working_colors_check and
            0 <= highlighted_color_idx < len(working_colors_check)):

            color_to_highlight = working_colors_check[highlighted_color_idx].get('color')
            pixels = PixelHighlighter.get_pixels_for_color(
                st.session_state.pixel_classifications,
                color_to_highlight
            )

            if pixels and original_img is not None:
                st.markdown("### 🔍 Highlight on Original Image")
                try:
                    highlight_base = original_img.copy()  # plain original image (BGR)

                    # Use the pigment's actual display color for highlighting (not red).
                    # `working_colors_check[*]['rgb']` is in RGB, PixelHighlighter expects BGR.
                    rgb = working_colors_check[highlighted_color_idx].get('rgb')
                    if rgb and isinstance(rgb, (list, tuple)) and len(rgb) == 3:
                        r, g, b = [int(v) for v in rgb]
                        highlight_bgr = (b, g, r)
                    else:
                        highlight_bgr = (0, 0, 255)  # fallback (red)

                    highlighted_img = PixelHighlighter.highlight_pixels(
                        highlight_base,
                        pixels,
                        highlight_color=highlight_bgr,
                        fade_non_highlighted=True,    # dull background for contrast
                        fade_alpha=0.30
                    )
                    highlighted_display = ImageUtils.resize_for_display(highlighted_img)
                    if isinstance(highlighted_display, Image.Image):
                        highlighted_display = np.array(highlighted_display)
                    st.image(highlighted_display, channels="RGB")
                    st.caption(f"Highlighting: {color_to_highlight.replace('_', ' ').title()} ({len(pixels)} pixels)")
                except Exception as e:
                    st.warning(f"⚠️ Could not render highlight preview: {str(e)}")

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
                    
                    # Re-run analysis with new skin profile (auto-update via API)
                    # FIX: Don't clear boundary - just trigger reprocessing
                    if st.session_state.refined_mask is not None and st.session_state.use_api_processing:
                        st.session_state.mask_update_pending = True  # Trigger reprocessing with new skin profile
                        # Keep show_color_analysis True so button stays visible
                        if not st.session_state.get("show_color_analysis", False):
                            st.session_state.show_color_analysis = True
                    elif st.session_state.get("show_color_analysis", False):
                        st.session_state.detected_colors_working = None
                        # Trigger local reprocessing
                        st.session_state.mask_update_pending = True
            
            # Clear pending flag and exit selection mode
            st.session_state.pending_skin_profile = None
            st.session_state.skin_select_mode = False
            st.session_state.skin_select_canvas_key += 1
            # FIX: Only rerun once at the end - don't rerun twice
            # The mask_update_pending will trigger auto-update on next render
            st.rerun()

        st.markdown("---")
        
        # Color Analysis button - ALWAYS visible when boundary exists
        # Show button even if color analysis is active (allows re-analysis)
        boundary_available = st.session_state.boundary_ring_for_analysis is not None
        if boundary_available:
            try:
                has_content = np.any(st.session_state.boundary_ring_for_analysis > 0) if st.session_state.boundary_ring_for_analysis is not None else False
                boundary_available = has_content
            except:
                boundary_available = False
        
        if boundary_available:
            # Button is always visible when boundary exists
            if st.button("Perform Color Analysis", type="primary", use_container_width=True):
                st.session_state.show_color_analysis = True
                # If colors already exist, clear them to trigger re-analysis
                if st.session_state.detected_colors_working:
                    st.session_state.detected_colors_working = []
                st.rerun()
        else:
            st.warning("⚠️ No boundary detected - extract boundary first")
        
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
        
        # Show status and Generate Report button
        if st.session_state.get("show_color_analysis", False):
            if st.session_state.detected_colors_working and len(st.session_state.detected_colors_working) > 0:
                st.success("✅ Color analysis active!")
                
                # Generate Report button (only show when colors are available)
                st.markdown("---")
                if st.button("📄 Generate Report", type="primary", use_container_width=True):
                    try:
                        # Prepare images for report
                        original_img = st.session_state.orig_img if st.session_state.orig_img is not None else edited_img
                        segmented_img = None  # Will be created from mask
                        mask_for_report = st.session_state.refined_mask if st.session_state.refined_mask is not None else None
                        boundary_img = st.session_state.boundary_ring_for_analysis
                        color_data = st.session_state.detected_colors_working
                        
                        # Create temporary file for PDF
                        with tempfile.NamedTemporaryFile(delete=False, suffix='.pdf', dir=tempfile.gettempdir()) as tmp_file:
                            pdf_path = tmp_file.name
                        
                        # Generate PDF
                        with st.spinner("📄 Generating PDF report..."):
                            success = PDFReportGenerator.generate_report(
                                original_image=original_img,
                                segmented_image=None,  # Will be created from mask
                                mask=mask_for_report,
                                boundary_image=boundary_img,
                                color_data=color_data,
                                output_path=pdf_path
                            )
                        
                        if success:
                            # Read PDF file
                            with open(pdf_path, 'rb') as pdf_file:
                                pdf_bytes = pdf_file.read()
                            
                            # Generate filename with timestamp
                            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                            filename = f"tattoo_analysis_report_{timestamp}.pdf"
                            
                            # Provide download button
                            st.download_button(
                                label="📥 Download PDF Report",
                                data=pdf_bytes,
                                file_name=filename,
                                mime="application/pdf",
                                use_container_width=True
                            )
                            
                            # Clean up temp file
                            try:
                                os.unlink(pdf_path)
                            except:
                                pass
                            
                            st.success("✅ PDF report generated successfully!")
                        else:
                            st.error("❌ Failed to generate PDF report. Check console for errors.")
                            try:
                                os.unlink(pdf_path)
                            except:
                                pass
                    except Exception as e:
                        st.error(f"❌ Error generating report: {str(e)}")
                        logger.error(f"Report generation error: {str(e)}", exc_info=True)
            else:
                st.info("🔄 Color analysis in progress...")
        elif boundary_available:
            st.info("💡 Click button above to start color analysis")

    # ------------------------------------------------------------
    # COLOR ANALYSIS SECTION - COMPLETE FIX
    # ------------------------------------------------------------
    
    # Initialize color analysis if needed (only if not already done by API)
    if st.session_state.get("show_color_analysis", False):
        if (st.session_state.boundary_ring_for_analysis is not None and 
            (st.session_state.detected_colors_working is None or len(st.session_state.detected_colors_working) == 0)):
            
            # Try API first, fallback to local processing
            boundary_img = st.session_state.boundary_ring_for_analysis
            
            # Check if API is available
            try:
                if st.session_state.use_api_processing:
                    health = st.session_state.api_client.health_check()
                    api_available = True
                else:
                    api_available = False
            except:
                api_available = False
            
            if api_available:
                # Use API for color analysis (mask-aware)
                with st.spinner("🔄 Analyzing colors via API..."):
                    try:
                        # Prefer the mask-aware endpoint so we analyze ALL pixels in the segmentation mask,
                        # not just the boundary ring.
                        analysis_img = st.session_state.orig_img if st.session_state.orig_img is not None else None
                        if analysis_img is None:
                            analysis_img = st.session_state.working_img if st.session_state.working_img is not None else None
                        mask_for_analysis = st.session_state.get('refined_mask')

                        if analysis_img is None or mask_for_analysis is None or not np.any(mask_for_analysis > 0):
                            raise ValueError("Missing image or refined mask for mask-based color analysis")

                        result = st.session_state.api_client.process_mask(
                            mask_for_analysis,
                            analysis_img,
                            analyze_colors=True,
                            skin_profile=st.session_state.get('skin_profile')
                        )

                        # Update boundary too (keeps UI consistent if backend boundary logic changes)
                        boundary_img_from_api = result.get('boundary_image')
                        if boundary_img_from_api is not None:
                            st.session_state.boundary_ring_for_analysis = boundary_img_from_api
                            st.session_state.boundary_ring_working = boundary_img_from_api.copy()

                        color_analysis = result.get('color_analysis', {}) or {}
                        st.session_state.detected_colors_working = color_analysis.get('colors', [])
                        st.session_state.detected_colors_frozen = (color_analysis.get('colors', []) or []).copy()
                        st.session_state.pixel_classifications = color_analysis.get('pixel_map_tuples', {})
                        st.session_state.analysis_id = color_analysis.get('analysis_id')
                        st.success("✅ Color analysis complete!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"API color analysis failed: {str(e)}")
                        api_available = False  # Fall back to local
            
            if not api_available:
                # Fallback to local processing (original code)
                # Perform initial color analysis using click_color logic
                # Analyze ALL pixels inside the segmentation mask (full tattoo region)

                analysis_img = st.session_state.orig_img if st.session_state.orig_img is not None else None
                if analysis_img is None:
                    analysis_img = st.session_state.working_img if st.session_state.working_img is not None else None
                mask_for_analysis = st.session_state.get('refined_mask')

                if analysis_img is not None and mask_for_analysis is not None and np.any(mask_for_analysis > 0):
                    # Ensure mask matches image size
                    if mask_for_analysis.shape[:2] != analysis_img.shape[:2]:
                        mask_for_analysis = cv2.resize(
                            mask_for_analysis,
                            (analysis_img.shape[1], analysis_img.shape[0]),
                            interpolation=cv2.INTER_NEAREST
                        )

                    # Check image size and downsample if too large for faster processing
                    h, w = analysis_img.shape[:2]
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
                        analysis_img_resized = cv2.resize(analysis_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                        mask_resized = cv2.resize(mask_for_analysis, (new_w, new_h), interpolation=cv2.INTER_NEAREST)
                        status_text.info(f"🔄 Downsampling image from {w}x{h} to {new_w}x{new_h} for faster analysis...")
                        # Store scale factor for mapping results back to original coordinates
                        scale_factor_stored = scale_factor
                    else:
                        analysis_img_resized = analysis_img
                        mask_resized = mask_for_analysis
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
                        
                        # Analyze all pixels INSIDE the segmentation mask.
                        # Pass progress callback for updates.
                        distribution, pixel_classifications = analyze_masked_region_numpy(
                            analysis_img_resized,
                            mask_resized,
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
                        # FIX: Skip colors with 0.0% or very low percentages (< 0.05% rounds to 0.0%)
                        # Also skip colors with very few pixels (< 10 pixels is likely noise)
                        percentage = item.get('percentage', 0)
                        pixel_count = item.get('count', 0)
                        if percentage < 0.05 or pixel_count < 10 or pixel_count == 0:
                            continue
                        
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
                            
                            # FIX: Skip colors with 0.0% or very low percentages (< 0.05% rounds to 0.0%)
                            # Also skip colors with very few pixels (< 10 pixels is likely noise)
                            if percentage < 0.05 or count < 10 or count == 0:
                                continue
                            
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
