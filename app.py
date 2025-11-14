import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

import streamlit as st
import cv2
import numpy as np
import tempfile
from PIL import Image

from config import Config
from models.model_loader import ModelLoader
from inference.segmentation import SegmentationInference
from inference.postprocessor import MaskPostprocessor
from ui.canvas_tools import CanvasTools
from ui.display_utils import DisplayUtils
from utils.image_utils import ImageUtils

# -----------------------------
# STREAMLIT CONFIG
# -----------------------------
st.set_page_config(
    page_title="Tattoo Segmentation, Erase & Zoom Tool", 
    layout="wide"
)
st.title("Tattoo Segmentation, Erase & Zoom Tool")
st.write("Upload an image, erase unwanted parts, run segmentation, and zoom/crop regions for focused inference.")

# -----------------------------
# LOAD MODEL
# -----------------------------
session, input_name, output_names = ModelLoader.load_model()
inference_engine = SegmentationInference(session, input_name, output_names)
postprocessor = MaskPostprocessor()

# -----------------------------
# SESSION STATE
# -----------------------------
if "working_img" not in st.session_state:
    st.session_state.working_img = None
if "orig_img" not in st.session_state:
    st.session_state.orig_img = None
if "cropper_img" not in st.session_state:
    st.session_state.cropper_img = None
if "canvas_key" not in st.session_state:
    st.session_state.canvas_key = 0

# -----------------------------
# UPLOAD IMAGE
# -----------------------------
uploaded_file = st.file_uploader(
    "Choose an image...", 
    type=["jpg", "jpeg", "png", "bmp"]
)

if uploaded_file is not None:
    with tempfile.NamedTemporaryFile(delete=False) as tmp:
        tmp.write(uploaded_file.read())
        tmp_path = tmp.name
    
    orig_img = cv2.imread(tmp_path)
    st.session_state.orig_img = orig_img
    st.session_state.working_img = orig_img.copy()
    st.session_state.cropper_img = Image.fromarray(
        cv2.cvtColor(st.session_state.working_img, cv2.COLOR_BGR2RGB)
    )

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
            st.session_state.cropper_img = Image.fromarray(
                cv2.cvtColor(st.session_state.working_img, cv2.COLOR_BGR2RGB)
            )
            st.session_state.canvas_key += 1
            st.rerun()

    display_img = ImageUtils.resize_for_display(
        st.session_state.working_img, 
        height=Config.CANVAS_HEIGHT
    )

    # -----------------------------
    # SIDE-BY-SIDE: ERASE + SEGMENTATION
    # -----------------------------
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Erase / Edit Image")
        canvas_result = CanvasTools.create_erase_canvas(
            display_img, 
            brush_size, 
            st.session_state.canvas_key
        )

    with col2:
        st.subheader("Segmentation Result (After Erase)")

        if canvas_result.image_data is not None:
            # Apply erase mask
            edited_img = ImageUtils.apply_erase_mask(
                st.session_state.working_img, 
                canvas_result.image_data
            )
            st.session_state.working_img = edited_img
            st.session_state.cropper_img = Image.fromarray(
                cv2.cvtColor(edited_img, cv2.COLOR_BGR2RGB)
            )

            # Run inference
            inference_result = inference_engine.run_inference(edited_img)

            # Display results
            DisplayUtils.display_segmentation_results(
                edited_img,
                inference_result,
                postprocessor,
                height=Config.CANVAS_HEIGHT
            )

    # -----------------------------
    # CROP / ZOOM SEGMENTATION
    # -----------------------------
    st.subheader("Step 2: Crop / Zoom & Re-run Segmentation on Updated Image")

    cropper_key = f"cropper_updated_{hash(st.session_state.working_img.tobytes())}"
    cropped_img_pil = CanvasTools.create_cropper(
        st.session_state.cropper_img,
        cropper_key
    )

    # Convert cropped image
    crop_np = np.array(cropped_img_pil)
    crop_bgr = cv2.cvtColor(crop_np, cv2.COLOR_RGB2BGR)

    # Display cropped preview
    col_crops = st.columns([1, 2])
    with col_crops[0]:
        crop_resized = ImageUtils.resize_for_display(
            crop_bgr, 
            height=Config.CROP_PREVIEW_HEIGHT
        )
        st.image(
            crop_resized, 
            caption="Cropped Region Preview", 
            use_container_width=True
        )

    # Run segmentation on crop
    if st.button("Run Segmentation on Cropped Area"):
        # Run inference on cropped region
        crop_inference_result = inference_engine.run_inference(crop_bgr)

        # Display results
        with col_crops[1]:
            DisplayUtils.display_segmentation_results(
                crop_bgr,
                crop_inference_result,
                postprocessor,
                height=Config.CROP_PREVIEW_HEIGHT
            )