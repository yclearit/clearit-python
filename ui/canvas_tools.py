import streamlit as st
from streamlit_drawable_canvas import st_canvas
from streamlit_cropper import st_cropper
from config import Config
from utils.image_utils import ImageUtils


class CanvasTools:
    """Tools for canvas-based image editing."""
    
    @staticmethod
    def create_erase_canvas(background_image, brush_size, canvas_key):
        """
        Create canvas for erasing/drawing on image.
        
        Args:
            background_image: PIL Image to use as background
            brush_size (int): Brush size for drawing
            canvas_key: Unique key for canvas
            
        Returns:
            Canvas result with image_data
        """
        canvas_result = st_canvas(
            fill_color="rgba(0,0,0,0)",
            stroke_width=brush_size,
            stroke_color="#FFFFFF",
            background_image=background_image,
            update_streamlit=True,
            height=Config.CANVAS_HEIGHT,
            width=Config.CANVAS_WIDTH,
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
        cropped_img = st_cropper(
            image,
            aspect_ratio=None,
            box_color="#00FF00",
            realtime_update=True,
            key=key
        )
        
        return cropped_img