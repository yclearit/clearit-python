"""
Mask Processing Service
Handles mask refinement, boundary extraction, and post-processing
"""
import logging
import numpy as np
from typing import Dict, Optional, List, Tuple
import sys
from pathlib import Path
import cv2

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from inference.postprocessor import MaskPostprocessor

logger = logging.getLogger(__name__)


class MaskProcessingService:
    """Service for processing and refining masks"""
    
    def __init__(self):
        """Initialize the mask processing service"""
        logger.info("Mask processing service initialized")
    
    def extract_boundary_ring(
        self,
        image: np.ndarray,
        mask: np.ndarray,
        boundary_fraction: float = 0.075
    ) -> np.ndarray:
        """
        Extract boundary ring from a binary mask
        
        Args:
            image: Original image (for context)
            mask: Binary mask (0 or 255)
            boundary_fraction: Fraction of mask width to use for boundary (default 7.5%)
        
        Returns:
            Boundary ring image (same size as input image)
        """
        try:
            # Ensure mask is binary
            if len(mask.shape) == 3:
                mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
            
            binary_mask = ((mask > 127) * 255).astype(np.uint8)
            
            # Extract boundary ring
            boundary_ring = MaskPostprocessor.extract_boundary_ring_from_binary_mask(
                image, binary_mask, boundary_fraction=boundary_fraction
            )
            
            if boundary_ring is None:
                # Return empty boundary if extraction fails
                boundary_ring = np.zeros_like(image)
            
            return boundary_ring
        except Exception as e:
            logger.error(f"Boundary extraction error: {str(e)}")
            raise
    
    def apply_operations(
        self,
        mask: np.ndarray,
        operations: List[Dict]
    ) -> np.ndarray:
        """
        Apply a series of edit operations to a mask
        
        Args:
            mask: Base mask
            operations: List of operations, each with:
                - type: "add" or "remove"
                - coordinates: List of (x, y) tuples or mask array
        
        Returns:
            Refined mask
        """
        try:
            refined_mask = mask.copy()
            
            for op in operations:
                op_type = op.get('type')
                coordinates = op.get('coordinates', [])
                
                if op_type == "add":
                    # Add pixels to mask
                    if isinstance(coordinates, list):
                        for x, y in coordinates:
                            if 0 <= y < refined_mask.shape[0] and 0 <= x < refined_mask.shape[1]:
                                refined_mask[y, x] = 255
                    elif isinstance(coordinates, np.ndarray):
                        # Merge mask array
                        refined_mask = np.maximum(refined_mask, coordinates)
                
                elif op_type == "remove":
                    # Remove pixels from mask
                    if isinstance(coordinates, list):
                        for x, y in coordinates:
                            if 0 <= y < refined_mask.shape[0] and 0 <= x < refined_mask.shape[1]:
                                refined_mask[y, x] = 0
                    elif isinstance(coordinates, np.ndarray):
                        # Subtract mask array
                        refined_mask = np.where(coordinates > 0, 0, refined_mask)
            
            return refined_mask
        except Exception as e:
            logger.error(f"Mask operation error: {str(e)}")
            raise
    
    def merge_masks(self, masks: List[np.ndarray]) -> np.ndarray:
        """
        Merge multiple masks together using OR operation
        
        Args:
            masks: List of mask arrays
        
        Returns:
            Merged mask
        """
        try:
            if not masks:
                raise ValueError("No masks provided")
            
            # Ensure all masks are same size
            h, w = masks[0].shape[:2]
            merged = np.zeros((h, w), dtype=np.uint8)
            
            for mask in masks:
                # Resize if needed
                if mask.shape[:2] != (h, w):
                    mask = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
                
                # Convert to binary if needed
                if len(mask.shape) == 3:
                    mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
                
                binary_mask = ((mask > 127) * 255).astype(np.uint8)
                
                # Merge using OR operation
                merged = np.maximum(merged, binary_mask)
            
            return merged
        except Exception as e:
            logger.error(f"Mask merge error: {str(e)}")
            raise
    
    def resize_mask(
        self,
        mask: np.ndarray,
        target_size: Tuple[int, int]
    ) -> np.ndarray:
        """
        Resize a mask to target size
        
        Args:
            mask: Input mask
            target_size: (width, height) tuple
        
        Returns:
            Resized mask
        """
        try:
            w, h = target_size
            resized = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
            return resized
        except Exception as e:
            logger.error(f"Mask resize error: {str(e)}")
            raise

