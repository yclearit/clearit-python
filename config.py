# config.py
import onnxruntime as ort
from pathlib import Path

class Config:
    # ==================== MODEL ====================
    ONNX_MODEL_PATH = Path(r"C:\Users\devsp\Downloads\onnx\app_1\end2end_m.onnx")
    
    # Auto-detect GPU (this works perfectly)
    EXECUTION_PROVIDERS = (
        ['CUDAExecutionProvider', 'CPUExecutionProvider']
        if 'CUDAExecutionProvider' in ort.get_available_providers()
        else ['CPUExecutionProvider']
    )

    # ==================== INPUT ====================
    INPUT_SIZE = (640, 640)
    DYNAMIC_INPUT_SIZE = True

    NORMALIZATION_MEAN = [103.53, 116.28, 123.675]
    NORMALIZATION_STD = [57.375, 57.12, 58.395]

    # ==================== UI ====================
    # FIXED canvas sizes - all viewers are 450×300
    CANVAS_WIDTH = 450        # ← Erase canvas
    CANVAS_HEIGHT = 300       # ← REQUIRED by canvas_tools.py
    CROP_PREVIEW_HEIGHT = 300
    
    # Mask refiner canvas size (same as erase canvas)
    MASK_CANVAS_WIDTH = 450
    MASK_CANVAS_HEIGHT = 300
    
    # Global display size for all image viewers
    DISPLAY_HEIGHT = 300      # All images displayed at this height (fixed)
    DISPLAY_WIDTH = 450       # Fixed width for all viewers

    MIN_BRUSH_SIZE = 5
    MAX_BRUSH_SIZE = 100
    DEFAULT_BRUSH_SIZE = 35

    # ==================== SEGMENTATION ====================
    SCORE_THRESHOLD = 0.2
    BOUNDARY_FRACTION = 0.05

    # ==================== COLORS (BGR) ====================
    TATTOO_MASK_COLOR = (60, 20, 220)     # Reddish-purple
    BOUNDARY_COLOR = (0, 255, 255)        # Yellow
    ERASE_COLOR = (255, 255, 255)         # White

    # ==================== PERFORMANCE ====================
    INFERENCE_CACHE_TTL = 3600
    JPEG_QUALITY_FOR_HASH = 95