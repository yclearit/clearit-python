import cv2
import numpy as np
from PIL import Image


class ImageUtils:
    """General image utility functions."""
    
    @staticmethod
    def resize_for_display(img, height=None, width=None):
        """
        Resize image for display while maintaining aspect ratio.
        
        Args:
            img: Image (np.ndarray or PIL.Image)
            height (int): Target height
            width (int): Target width
            
        Returns:
            PIL.Image: Resized image
        """
        if isinstance(img, np.ndarray):
            img = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        
        w, h = img.size
        
        if height is not None:
            new_w = int(w * (height / h))
            return img.resize((new_w, height))
        
        if width is not None:
            new_h = int(h * (width / w))
            return img.resize((width, new_h))
        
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
