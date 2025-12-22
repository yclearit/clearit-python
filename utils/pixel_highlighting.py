"""
Pixel Highlighting Utility
Handles client-side pixel highlighting for color visualization
"""
import numpy as np
import cv2
from typing import Dict, List, Tuple, Optional
import logging

logger = logging.getLogger(__name__)


class PixelHighlighter:
    """Utility class for highlighting pixels on images"""
    
    @staticmethod
    def highlight_pixels(
        image: np.ndarray,
        pixel_coordinates: List[Tuple[int, int]],
        highlight_color: Tuple[int, int, int] = (0, 0, 255),  # Red in BGR
        highlight_radius: int = 3,
        fade_non_highlighted: bool = True,
        fade_alpha: float = 0.4
    ) -> np.ndarray:
        """
        Highlight specific pixels on an image
        
        Args:
            image: Input image (BGR format)
            pixel_coordinates: List of (x, y) tuples to highlight
            highlight_color: Color for highlights (BGR format)
            highlight_radius: Radius of highlight circles
            fade_non_highlighted: Whether to fade non-highlighted areas
            fade_alpha: Alpha value for fading (0.0 = fully faded, 1.0 = no fade)
        
        Returns:
            Image with highlighted pixels
        """
        try:
            highlighted = image.copy()
            h, w = highlighted.shape[:2]
            
            # Create highlight overlay
            highlight_overlay = np.zeros((h, w, 3), dtype=np.uint8)
            # Create uint8 mask first (can't draw on boolean array)
            highlight_mask_uint8 = np.zeros((h, w), dtype=np.uint8)

            # Fast path for large pixel sets: build a mask via vectorized indexing,
            # then optionally dilate to achieve "radius" without per-pixel cv2.circle calls.
            coords_len = len(pixel_coordinates) if pixel_coordinates is not None else 0
            large_threshold = 25000  # heuristic: above this, Python loops get slow

            if coords_len == 0:
                return highlighted

            if coords_len >= large_threshold:
                coords = np.asarray(pixel_coordinates, dtype=np.int32)
                # coords is (N, 2) of (x, y)
                xs = coords[:, 0]
                ys = coords[:, 1]
                in_bounds = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
                xs = xs[in_bounds]
                ys = ys[in_bounds]

                if xs.size == 0:
                    return highlighted

                highlight_mask_uint8[ys, xs] = 1

                if highlight_radius and highlight_radius > 0:
                    k = int(highlight_radius) * 2 + 1
                    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
                    highlight_mask_uint8 = cv2.dilate(highlight_mask_uint8, kernel, iterations=1)

                # Build overlay by painting masked pixels directly
                highlight_overlay[highlight_mask_uint8.astype(bool)] = highlight_color
            else:
                # Small/medium sets: draw circles (gives nicer round highlights)
                for x, y in pixel_coordinates:
                    if 0 <= y < h and 0 <= x < w:
                        cv2.circle(highlight_overlay, (x, y), highlight_radius, highlight_color, -1)
                        cv2.circle(highlight_mask_uint8, (x, y), highlight_radius, 1, -1)

            highlight_mask = highlight_mask_uint8.astype(bool)
            
            if np.sum(highlight_mask) == 0:
                # No pixels to highlight, return original
                return highlighted
            
            # Apply highlights
            if fade_non_highlighted:
                # Fade non-highlighted areas
                highlighted[~highlight_mask] = (highlighted[~highlight_mask] * fade_alpha).astype(np.uint8)
                
                # Blend highlighted areas with overlay
                highlighted[highlight_mask] = cv2.addWeighted(
                    highlighted[highlight_mask], 0.6,
                    highlight_overlay[highlight_mask], 0.4, 0
                )
            else:
                # Just overlay highlights without fading
                highlighted[highlight_mask] = cv2.addWeighted(
                    highlighted[highlight_mask], 0.7,
                    highlight_overlay[highlight_mask], 0.3, 0
                )
            
            return highlighted
        except Exception as e:
            logger.error(f"Pixel highlighting error: {str(e)}")
            return image
    
    @staticmethod
    def get_pixels_for_color(
        pixel_map: Dict[Tuple[int, int], str],
        color_name: str
    ) -> List[Tuple[int, int]]:
        """
        Get all pixel coordinates for a specific color from pixel map
        
        Args:
            pixel_map: Dictionary mapping (x, y) tuples to color names
            color_name: Name of the color to find
        
        Returns:
            List of (x, y) tuples for pixels of that color
        """
        pixels = []
        for (x, y), color in pixel_map.items():
            if color == color_name:
                pixels.append((x, y))
        return pixels
    
    @staticmethod
    def create_highlight_overlay(
        image_shape: Tuple[int, int],
        pixel_coordinates: List[Tuple[int, int]],
        highlight_color: Tuple[int, int, int] = (0, 0, 255),
        highlight_radius: int = 3
    ) -> np.ndarray:
        """
        Create a highlight overlay image (for compositing)
        
        Args:
            image_shape: (height, width) of the image
            pixel_coordinates: List of (x, y) tuples to highlight
            highlight_color: Color for highlights (BGR format)
            highlight_radius: Radius of highlight circles
        
        Returns:
            Overlay image with highlights
        """
        h, w = image_shape[:2]
        overlay = np.zeros((h, w, 3), dtype=np.uint8)
        
        for x, y in pixel_coordinates:
            if 0 <= y < h and 0 <= x < w:
                cv2.circle(overlay, (x, y), highlight_radius, highlight_color, -1)
        
        return overlay
    
    @staticmethod
    def count_pixels_by_color(
        pixel_map: Dict[Tuple[int, int], str]
    ) -> Dict[str, int]:
        """
        Count pixels for each color
        
        Args:
            pixel_map: Dictionary mapping (x, y) tuples to color names
        
        Returns:
            Dictionary mapping color names to pixel counts
        """
        counts = {}
        for (x, y), color in pixel_map.items():
            counts[color] = counts.get(color, 0) + 1
        return counts

