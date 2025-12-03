# inference/preprocessor.py
import cv2
import numpy as np

class ImagePreprocessor:
    INPUT_SIZE = (640, 640)
    PAD_VALUE = 114  # Changed from 0 to match working inference code
    MEAN = np.array([103.53, 116.28, 123.675], dtype=np.float32)
    STD  = np.array([57.375, 57.12, 58.395],   dtype=np.float32)

    @staticmethod
    def preprocess_image(img_bgr):
        # Convert BGR to RGB first (matching working inference code)
        img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        
        # Store original dimensions
        orig_h, orig_w = img_rgb.shape[:2]
        
        # Resize keeping aspect ratio
        h, w = img_rgb.shape[:2]
        scale = min(640 / h, 640 / w)
        new_h, new_w = int(h * scale), int(w * scale)
        resized = cv2.resize(img_rgb, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # Pad to 640x640 with value 114 (matching working inference code)
        padded = np.full((640, 640, 3), 114, dtype=np.uint8)
        padded[:new_h, :new_w] = resized
        
        # Normalize
        normalized = (padded.astype(np.float32) - ImagePreprocessor.MEAN) / ImagePreprocessor.STD
        
        # Transpose to CHW and add batch dimension
        tensor = normalized.transpose(2, 0, 1).astype(np.float32)
        tensor = np.expand_dims(tensor, axis=0)

        return {
            'tensor': tensor,
            'scale': scale,
            'orig_size': (orig_h, orig_w),
            'padded_size': (new_h, new_w),
        }