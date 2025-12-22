"""
Segmentation Service
Handles ML model inference for tattoo segmentation
"""
import logging
import numpy as np
from typing import Dict, Optional, List
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from models.model_loader import ModelLoader
from inference.segmentation import SegmentationInference

logger = logging.getLogger(__name__)


class SegmentationService:
    """Service for running segmentation inference"""
    
    def __init__(self):
        """Initialize the segmentation service with loaded model"""
        try:
            session, input_name, output_names = ModelLoader.load_model()
            self.inference_engine = SegmentationInference(session, input_name, output_names)
            logger.info("Segmentation service initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize segmentation service: {str(e)}")
            raise
    
    def run_inference(self, image: np.ndarray) -> Dict:
        """
        Run segmentation inference on an image
        
        Args:
            image: Input image as numpy array (BGR format)
        
        Returns:
            Dictionary containing:
            - masks: List of mask arrays
            - detections: List of detection boxes with scores
            - orig_size: Original image size
            - padded_size: Padded image size
            - scale: Scale factor used
        """
        try:
            result = self.inference_engine.run_inference(image)
            return result
        except Exception as e:
            logger.error(f"Inference error: {str(e)}")
            raise
    
    def get_best_mask(self, inference_result: Dict) -> Optional[np.ndarray]:
        """
        Extract the best mask from inference results
        
        Args:
            inference_result: Result from run_inference()
        
        Returns:
            Best mask as numpy array, or None if no masks found
        """
        if inference_result.get('masks') is None or len(inference_result['masks']) == 0:
            return None
        
        scores = [d[4] if len(d) > 4 else 0 for d in inference_result.get('detections', [])]
        if not scores:
            return None
        
        best_idx = np.argmax(scores)
        raw_mask = inference_result['masks'][best_idx]
        
        # Resize mask to original size
        from inference.postprocessor import MaskPostprocessor
        orig_size = inference_result.get('orig_size')
        padded_size = inference_result.get('padded_size')
        scale = inference_result.get('scale', 1.0)
        
        mask_resized = MaskPostprocessor.resize_mask_to_original(
            raw_mask, scale, orig_size, padded_size
        )
        
        # Convert to binary mask
        binary_mask = (mask_resized > 0.5).astype(np.uint8) * 255
        
        return binary_mask

