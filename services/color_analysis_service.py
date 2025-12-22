"""
Color Analysis Service
Handles color analysis of boundary rings and pixel classification
"""
import logging
import numpy as np
import cv2
from typing import Dict, Optional, List, Tuple, Callable
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from analysis.click_color_integration import (
    analyze_boundary_ring_numpy,
    analyze_masked_region_numpy,
    COLOR_DISPLAY_MAP,
    rgb_to_hsv
)

logger = logging.getLogger(__name__)


class ColorAnalysisService:
    """Service for analyzing colors in boundary rings"""
    
    def __init__(self):
        """Initialize the color analysis service"""
        logger.info("Color analysis service initialized")
    
    def analyze_boundary_ring(
        self,
        boundary_image: np.ndarray,
        skin_profile: Optional[Dict] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> Dict:
        """
        Analyze colors in a boundary ring image
        
        Args:
            boundary_image: Boundary ring image as numpy array (BGR format)
            skin_profile: Optional skin profile for better classification
            progress_callback: Optional callback for progress updates (progress, message)
        
        Returns:
            Dictionary containing:
            - colors: List of detected colors with percentages and laser info
            - pixel_map: Dictionary mapping "(x, y)" to color name
        """
        try:
            # FIX: analyze_boundary_ring_numpy expects BGR format and converts internally
            # The boundary ring from extract_boundary_ring_from_binary_mask is already BGR
            # So we should NOT convert it - pass BGR directly
            boundary_bgr = boundary_image  # Already in BGR format from OpenCV
            
            # Downsample large images for faster processing
            h, w = boundary_bgr.shape[:2]
            max_dimension = 1000
            scale_factor = 1.0
            
            if max(h, w) > max_dimension:
                scale_factor = max_dimension / max(h, w)
                new_w = int(w * scale_factor)
                new_h = int(h * scale_factor)
                boundary_bgr = cv2.resize(
                    boundary_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR
                )
                logger.info(f"Downsampled image from {w}x{h} to {new_w}x{new_h}")
            
            # Run analysis
            if progress_callback:
                progress_callback(0.1, "Starting color analysis...")
            
            # analyze_boundary_ring_numpy expects BGR format and converts to RGB internally
            distribution, pixel_classifications = analyze_boundary_ring_numpy(
                boundary_bgr,  # Pass BGR format (function converts internally to RGB)
                skin_profile=skin_profile,
                progress_callback=progress_callback
            )
            
            # Scale pixel classifications back to original coordinates if downsampled
            if scale_factor != 1.0:
                pixel_classifications_scaled = {}
                for (x, y), color in pixel_classifications.items():
                    orig_x = int(x / scale_factor)
                    orig_y = int(y / scale_factor)
                    pixel_classifications_scaled[(orig_x, orig_y)] = color
                pixel_classifications = pixel_classifications_scaled
            
            if progress_callback:
                progress_callback(0.9, "Formatting results...")
            
            # Convert to API response format
            colors_data = []
            for item in distribution:
                # FIX: Skip colors with 0.0% or very low percentages (< 0.05% rounds to 0.0%)
                # Also skip colors with very few pixels (< 10 pixels is likely noise)
                percentage = item.get('percentage', 0)
                pixel_count = item.get('count', 0)
                if percentage < 0.05 or pixel_count < 10 or pixel_count == 0:
                    continue
                
                color_name = item['color']
                laser_info = item.get('laser', {})
                primary = laser_info.get('primary', {})
                
                # Get color hex from display map
                color_hex = COLOR_DISPLAY_MAP.get(color_name, "#999999")
                hex_clean = color_hex.lstrip('#')
                r, g, b = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4))
                
                # Calculate HSV
                h, s, v = rgb_to_hsv(r, g, b)
                
                colors_data.append({
                    'color': color_name,
                    'rgb': (r, g, b),
                    'hsv': (h, s, v),
                    'pixel_count': item['count'],
                    'percentage': item['percentage'],
                    'laser': {
                        'wavelength': primary.get('wavelength', 'N/A'),
                        'type': primary.get('type', 'N/A'),
                        'effectiveness': primary.get('effectiveness', 'Unknown'),
                        'spot_size': laser_info.get('spotSize', 'N/A'),
                        'fluence': laser_info.get('fluence', 'N/A'),
                        'notes': laser_info.get('notes', ''),
                        'alternate': laser_info.get('alternate')
                    },
                    'category': color_name.replace('_', ' ').title()
                })
            
            # Convert pixel_classifications to string keys for JSON serialization
            pixel_map = {f"({x}, {y})": color for (x, y), color in pixel_classifications.items()}
            
            if progress_callback:
                progress_callback(1.0, "Analysis complete!")
            
            return {
                'colors': colors_data,
                'pixel_map': pixel_map,
                'pixel_classifications': pixel_classifications  # Keep tuple keys for internal use
            }
        except Exception as e:
            logger.error(f"Color analysis error: {str(e)}")
            raise

    def analyze_mask_region(
        self,
        image_bgr: np.ndarray,
        mask: np.ndarray,
        skin_profile: Optional[Dict] = None,
        progress_callback: Optional[Callable[[float, str], None]] = None
    ) -> Dict:
        """
        Analyze colors for ALL pixels inside a segmentation mask (full tattoo region).

        Args:
            image_bgr: Original image (BGR)
            mask: Binary mask (0/255) or grayscale mask (will be thresholded)
            skin_profile: Optional skin profile for better classification
            progress_callback: Optional callback for progress updates (progress, message)

        Returns:
            Dictionary containing:
            - colors: List of detected colors with percentages and laser info
            - pixel_map: Dictionary mapping "(x, y)" to color name
        """
        try:
            if image_bgr is None:
                raise ValueError("image_bgr is required for mask color analysis")
            if mask is None:
                raise ValueError("mask is required for mask color analysis")

            # Ensure mask is single-channel and binary
            if len(mask.shape) == 3:
                mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
            binary_mask = ((mask > 127) * 255).astype(np.uint8)

            # Ensure mask matches image size
            if binary_mask.shape[:2] != image_bgr.shape[:2]:
                binary_mask = cv2.resize(
                    binary_mask,
                    (image_bgr.shape[1], image_bgr.shape[0]),
                    interpolation=cv2.INTER_NEAREST
                )

            # Downsample large images for faster processing
            h, w = image_bgr.shape[:2]
            max_dimension = 1000
            scale_factor = 1.0

            analysis_img = image_bgr
            analysis_mask = binary_mask
            if max(h, w) > max_dimension:
                scale_factor = max_dimension / max(h, w)
                new_w = int(w * scale_factor)
                new_h = int(h * scale_factor)
                analysis_img = cv2.resize(analysis_img, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
                analysis_mask = cv2.resize(analysis_mask, (new_w, new_h), interpolation=cv2.INTER_NEAREST)
                logger.info(f"Downsampled image/mask from {w}x{h} to {new_w}x{new_h}")

            if progress_callback:
                progress_callback(0.1, "Starting mask color analysis...")

            distribution, pixel_classifications = analyze_masked_region_numpy(
                analysis_img,
                analysis_mask,
                skin_profile=skin_profile,
                progress_callback=progress_callback
            )

            # Scale pixel classifications back to original coordinates if downsampled
            if scale_factor != 1.0:
                pixel_classifications_scaled = {}
                for (x, y), color in pixel_classifications.items():
                    orig_x = int(x / scale_factor)
                    orig_y = int(y / scale_factor)
                    pixel_classifications_scaled[(orig_x, orig_y)] = color
                pixel_classifications = pixel_classifications_scaled

            if progress_callback:
                progress_callback(0.9, "Formatting results...")

            # Convert to API response format
            colors_data = []
            for item in distribution:
                percentage = item.get('percentage', 0)
                pixel_count = item.get('count', 0)
                if percentage < 0.05 or pixel_count < 10 or pixel_count == 0:
                    continue

                color_name = item['color']
                laser_info = item.get('laser', {}) or {}
                primary = laser_info.get('primary', {}) or {}

                color_hex = COLOR_DISPLAY_MAP.get(color_name, "#999999")
                hex_clean = color_hex.lstrip('#')
                r, g, b = tuple(int(hex_clean[i:i+2], 16) for i in (0, 2, 4))

                h_val, s_val, v_val = rgb_to_hsv(r, g, b)

                colors_data.append({
                    'color': color_name,
                    'rgb': (r, g, b),
                    'hsv': (h_val, s_val, v_val),
                    'pixel_count': item['count'],
                    'percentage': item['percentage'],
                    'laser': {
                        'wavelength': primary.get('wavelength', 'N/A'),
                        'type': primary.get('type', 'N/A'),
                        'effectiveness': primary.get('effectiveness', 'Unknown'),
                        'spot_size': laser_info.get('spotSize', 'N/A'),
                        'fluence': laser_info.get('fluence', 'N/A'),
                        'notes': laser_info.get('notes', ''),
                        'alternate': laser_info.get('alternate')
                    },
                    'category': color_name.replace('_', ' ').title()
                })

            pixel_map = {f"({x}, {y})": color for (x, y), color in pixel_classifications.items()}

            if progress_callback:
                progress_callback(1.0, "Analysis complete!")

            return {
                'colors': colors_data,
                'pixel_map': pixel_map,
                'pixel_classifications': pixel_classifications
            }
        except Exception as e:
            logger.error(f"Mask color analysis error: {str(e)}")
            raise
    
    def get_pixels_for_color(
        self,
        pixel_map: Dict[str, str],
        color_name: str
    ) -> List[Tuple[int, int]]:
        """
        Get all pixel coordinates for a specific color
        
        Args:
            pixel_map: Dictionary mapping "(x, y)" to color name
            color_name: Name of the color to find
        
        Returns:
            List of (x, y) tuples for pixels of that color
        """
        pixels = []
        for key, color in pixel_map.items():
            if color == color_name:
                # Parse "(x, y)" string back to tuple
                try:
                    key_clean = key.strip('()')
                    x, y = map(int, key_clean.split(','))
                    pixels.append((x, y))
                except:
                    continue
            return pixels

