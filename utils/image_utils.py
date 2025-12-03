import cv2
import numpy as np
from PIL import Image
from config import Config


class ImageUtils:
    """General image utility functions."""
    
    @staticmethod
    def resize_for_display(img, height=None, width=None):
        """
        Resize image for display to FIXED dimensions.
        All images resized to Config.DISPLAY_WIDTH x Config.DISPLAY_HEIGHT.
        
        Args:
            img: Image (np.ndarray or PIL.Image) - BGR format if numpy
            height (int): Target height (default: Config.DISPLAY_HEIGHT)
            width (int): Target width (default: Config.DISPLAY_WIDTH)
            
        Returns:
            PIL.Image: Resized RGB image ready for display
        """
        # Convert numpy BGR to PIL RGB
        if isinstance(img, np.ndarray):
            img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        
        # Use fixed display dimensions if none specified
        if height is None and width is None:
            width = Config.DISPLAY_WIDTH
            height = Config.DISPLAY_HEIGHT
        
        # Resize to exact dimensions (may distort aspect ratio slightly)
        if width is not None and height is not None:
            return img.resize((width, height), Image.Resampling.LANCZOS)
        
        # Legacy support for aspect-ratio-based resizing
        w, h = img.size
        if height is not None:
            new_w = int(w * (height / h))
            return img.resize((new_w, height), Image.Resampling.LANCZOS)
        
        if width is not None:
            new_h = int(h * (width / w))
            return img.resize((width, new_h), Image.Resampling.LANCZOS)
        
        return img
    
    @staticmethod
    def apply_erase_mask(img, canvas_data):
        """
        Apply erase mask from canvas to image.
        
        Args:
            img (np.ndarray): Input image in BGR format
            canvas_data (np.ndarray): Canvas data from st_canvas
            
        Returns:
            np.ndarray: Image with erase mask applied
        """
        # Convert canvas to BGR and extract white pixels
        erased_img = cv2.cvtColor(
            canvas_data.astype(np.uint8), 
            cv2.COLOR_RGBA2BGR
        )
        mask = cv2.inRange(erased_img, (250, 250, 250), (255, 255, 255))
        
        # Resize mask if necessary
        canvas_h, canvas_w = mask.shape[:2]
        work_h, work_w = img.shape[:2]
        if (canvas_h != work_h) or (canvas_w != work_w):
            mask = cv2.resize(
                mask, 
                (work_w, work_h), 
                interpolation=cv2.INTER_NEAREST
            )
        
        # Apply mask
        edited_img = img.copy()
        edited_img[mask > 0] = (255, 255, 255)
        
        return edited_img
