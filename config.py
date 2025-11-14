class Config:
    # Model Configuration
    ONNX_MODEL_PATH = r"C:\Users\devsp\Downloads\onnx\end2end.onnx"
    EXECUTION_PROVIDERS = ["CPUExecutionProvider"]
    
    # Input Configuration
    INPUT_SIZE = (640, 640)
    NORMALIZATION_MEAN = [103.53, 116.28, 123.675]
    NORMALIZATION_STD = [57.375, 57.12, 58.395]
    
    # UI Configuration
    CANVAS_WIDTH = 600
    CANVAS_HEIGHT = 400
    CROP_PREVIEW_HEIGHT = 400
    
    # Segmentation Configuration
    SCORE_THRESHOLD = 0.3
    BOUNDARY_FRACTION = 0.05
    
    # Drawing Configuration
    MIN_BRUSH_SIZE = 5
    MAX_BRUSH_SIZE = 80
    DEFAULT_BRUSH_SIZE = 30
    
    # Colors
    TATTOO_MASK_COLOR = (60, 20, 220)  # BGR
    BOUNDARY_COLOR = (0, 255, 255)  # Yellow in BGR
    ERASE_COLOR = (255, 255, 255)  # White
