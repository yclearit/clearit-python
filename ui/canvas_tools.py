import streamlit as st
import logging
from streamlit_drawable_canvas import st_canvas
from streamlit_cropper import st_cropper
from config import Config
from utils.image_utils import ImageUtils

# Suppress MediaFileHandler warnings for missing temporary files
class MediaFileHandlerFilter(logging.Filter):
    def filter(self, record):
        return "MediaFileHandler" not in record.getMessage() and "Missing file" not in record.getMessage()

streamlit_logger = logging.getLogger("streamlit")
streamlit_logger.addFilter(MediaFileHandlerFilter())


class CanvasTools:
    """Tools for canvas-based image editing."""
    
    @staticmethod
    def create_erase_canvas(background_image, brush_size, canvas_key, width=None, height=None):
        """
        Create canvas for erasing/drawing on image.
        
        Args:
            background_image: PIL Image to use as background
            brush_size (int): Brush size for drawing
            canvas_key: Unique key for canvas
            width (int, optional): Canvas width (defaults to Config.CANVAS_WIDTH)
            height (int, optional): Canvas height (defaults to Config.CANVAS_HEIGHT)
            
        Returns:
            Canvas result with image_data
        """
        canvas_width = width if width is not None else Config.CANVAS_WIDTH
        canvas_height = height if height is not None else Config.CANVAS_HEIGHT
        
        canvas_result = st_canvas(
            fill_color="rgba(0,0,0,0)",
            stroke_width=brush_size,
            stroke_color="#FFFFFF",
            background_image=background_image,
            update_streamlit=True,
            height=canvas_height,
            width=canvas_width,
            drawing_mode="freedraw",
            key=f"canvas_erase_{canvas_key}"
        )
        
        return canvas_result
    
    @staticmethod
    def create_cropper(image, key):
        """
        Create image cropper tool.
        
        Args:
            image: PIL Image to crop
            key: Unique key for cropper
            
        Returns:
            PIL Image: Cropped image
        """
        try:
            cropped_img = st_cropper(
                image,
                aspect_ratio=None,
                box_color="#00FF00",
                realtime_update=True,
                key=key
            )
            return cropped_img
        except Exception as e:
            # Handle missing file errors gracefully
            if "Missing file" in str(e) or "MediaFileHandler" in str(e):
                # Return original image if cropper fails
                return image
            raise