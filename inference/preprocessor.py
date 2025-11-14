import cv2
import numpy as np
from config import Config


class ImagePreprocessor:
    """Handles image preprocessing for model inference."""
    
    @staticmethod
    def preprocess_image(img, input_size=None):
        """
        Preprocess image for model inference.
        
        Args:
            img (np.ndarray): Input image in BGR format
            input_size (tuple): Target input size (height, width)
            
        Returns:
            tuple: (input_tensor, scale, orig_size, padded_size)
        """
        if input_size is None:
            input_size = Config.INPUT_SIZE
            
        # Convert to RGB
        img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        orig_h, orig_w = img.shape[:2]
        
        # Calculate scale and resize
        scale = min(input_size[0] / orig_h, input_size[1] / orig_w)
        new_h, new_w = int(orig_h * scale), int(orig_w * scale)
        resized = cv2.resize(img_rgb, (new_w, new_h))
        
        # Pad to input size
        padded = np.full((input_size[0], input_size[1], 3), 114, dtype=np.uint8)
        padded[:new_h, :new_w] = resized
        
        # Normalize
        mean = np.array(Config.NORMALIZATION_MEAN)
        std = np.array(Config.NORMALIZATION_STD)
        normalized = (padded - mean) / std
        
        # Transpose and add batch dimension
        input_tensor = normalized.transpose(2, 0, 1).astype(np.float32)
        input_tensor = np.expand_dims(input_tensor, axis=0)
        
        return input_tensor, scale, (orig_h, orig_w), (new_h, new_w)
        