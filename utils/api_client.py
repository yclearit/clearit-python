"""
API Client for communicating with backend services
Handles HTTP requests and response parsing
"""
import requests
import base64
import numpy as np
import cv2
from PIL import Image
import io
from typing import Dict, Optional, List, Tuple
import logging

logger = logging.getLogger(__name__)


class APIClient:
    """Client for communicating with the Tattoo Segmentation API"""
    
    def __init__(self, base_url: str = "http://localhost:8000"):
        """
        Initialize API client
        
        Args:
            base_url: Base URL of the API server
        """
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json'
        })
    
    def _image_to_base64(self, image: np.ndarray, format: str = "png") -> str:
        """Convert numpy image to base64 string"""
        try:
            # Convert BGR to RGB for PIL
            if len(image.shape) == 3:
                image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            else:
                image_rgb = image
            
            pil_image = Image.fromarray(image_rgb)
            buffer = io.BytesIO()
            pil_image.save(buffer, format=format.upper())
            img_str = base64.b64encode(buffer.getvalue()).decode()
            return img_str
        except Exception as e:
            logger.error(f"Error encoding image: {str(e)}")
            raise
    
    def _base64_to_image(self, base64_str: str) -> np.ndarray:
        """Convert base64 string to numpy image"""
        try:
            if ',' in base64_str:
                base64_str = base64_str.split(',')[1]
            
            image_data = base64.b64decode(base64_str)
            image = Image.open(io.BytesIO(image_data))
            return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.error(f"Error decoding image: {str(e)}")
            raise
    
    def health_check(self) -> Dict:
        """Check API health"""
        try:
            response = self.session.get(f"{self.base_url}/health")
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Health check failed: {str(e)}")
            raise
    
    # ========================================================================
    # Segmentation Methods
    # ========================================================================
    
    def run_segmentation(self, image: np.ndarray) -> Dict:
        """
        Run segmentation inference on an image
        
        Args:
            image: Input image as numpy array (BGR format)
        
        Returns:
            Dictionary with masks, detections, and job_id
        """
        try:
            image_base64 = self._image_to_base64(image)
            
            payload = {
                "image_base64": image_base64,
                "image_format": "png"
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/segmentation/infer",
                json=payload
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Segmentation request failed: {str(e)}")
            raise
    
    def segment_roi(
        self,
        image: np.ndarray,
        x1: int, y1: int, x2: int, y2: int
    ) -> Dict:
        """
        Segment a region of interest
        
        Args:
            image: Input image
            x1, y1, x2, y2: ROI coordinates
        
        Returns:
            Dictionary with mask and detections
        """
        try:
            image_base64 = self._image_to_base64(image)
            
            payload = {
                "image_base64": image_base64,
                "x1": x1, "y1": y1, "x2": x2, "y2": y2
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/segmentation/roi",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            # Decode mask if present
            if result.get('mask_base64'):
                result['mask'] = self._base64_to_image(result['mask_base64'])
            
            return result
        except Exception as e:
            logger.error(f"ROI segmentation failed: {str(e)}")
            raise
    
    # ========================================================================
    # Color Analysis Methods
    # ========================================================================
    
    def analyze_colors(
        self,
        boundary_image: np.ndarray,
        skin_profile: Optional[Dict] = None
    ) -> Dict:
        """
        Analyze colors in a boundary ring
        
        Args:
            boundary_image: Boundary ring image
            skin_profile: Optional skin profile
        
        Returns:
            Dictionary with colors, pixel_map, and analysis_id
        """
        try:
            boundary_base64 = self._image_to_base64(boundary_image)
            
            payload = {
                "boundary_image_base64": boundary_base64,
                "skin_profile": skin_profile
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/color/analyze",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            # Convert pixel_map string keys back to tuple keys for easier use
            pixel_map_tuples = {}
            for key, color in result.get('pixel_map', {}).items():
                try:
                    # Parse "(x, y)" string
                    key_clean = key.strip('()')
                    x, y = map(int, key_clean.split(','))
                    pixel_map_tuples[(x, y)] = color
                except:
                    continue
            
            result['pixel_map_tuples'] = pixel_map_tuples
            return result
        except Exception as e:
            logger.error(f"Color analysis failed: {str(e)}")
            raise
    
    def get_pixel_map(self, analysis_id: str) -> Dict:
        """Get pixel map for an analysis"""
        try:
            response = self.session.get(
                f"{self.base_url}/api/v1/color/pixel-map/{analysis_id}"
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Get pixel map failed: {str(e)}")
            raise
    
    # ========================================================================
    # Mask Processing Methods
    # ========================================================================
    
    def extract_boundary(
        self,
        mask: np.ndarray,
        image: np.ndarray,
        boundary_fraction: float = 0.075
    ) -> np.ndarray:
        """
        Extract boundary ring from mask
        
        Args:
            mask: Binary mask
            image: Original image
            boundary_fraction: Boundary width fraction
        
        Returns:
            Boundary ring image
        """
        try:
            mask_base64 = self._image_to_base64(mask)
            image_base64 = self._image_to_base64(image)
            
            payload = {
                "mask_base64": mask_base64,
                "image_base64": image_base64,
                "boundary_fraction": boundary_fraction
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/mask/extract-boundary",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            return self._base64_to_image(result['boundary_image_base64'])
        except Exception as e:
            logger.error(f"Boundary extraction failed: {str(e)}")
            raise
    
    def refine_mask(
        self,
        mask: np.ndarray,
        operations: List[Dict]
    ) -> np.ndarray:
        """
        Apply refinement operations to mask
        
        Args:
            mask: Base mask
            operations: List of edit operations
        
        Returns:
            Refined mask
        """
        try:
            mask_base64 = self._image_to_base64(mask)
            
            payload = {
                "mask_base64": mask_base64,
                "edit_operations": operations
            }
            
            response = self.session.post(
                f"{self.base_url}/api/v1/mask/refine",
                json=payload
            )
            response.raise_for_status()
            result = response.json()
            
            return self._base64_to_image(result['refined_mask_base64'])
        except Exception as e:
            logger.error(f"Mask refinement failed: {str(e)}")
            raise
    
    def process_mask(
        self,
        mask: np.ndarray,
        image: np.ndarray,
        analyze_colors: bool = True,
        boundary_fraction: float = 0.075,
        skin_profile: Optional[Dict] = None
    ) -> Dict:
        """
        Process a mask: extract boundary and optionally analyze colors
        
        This is called whenever the user edits the mask to update
        boundary and color analysis automatically.
        
        Args:
            mask: Edited/refined mask (numpy array)
            image: Original image (numpy array)
            analyze_colors: If True, also perform color analysis (default: True)
            boundary_fraction: Boundary width fraction (default: 0.075)
            skin_profile: Optional skin profile for color analysis
        
        Returns:
            Dictionary with:
            - boundary_image: Boundary ring as numpy array
            - boundary_image_base64: Boundary ring as base64
            - color_analysis: Color analysis results (if analyze_colors=True)
        """
        try:
            mask_base64 = self._image_to_base64(mask)
            image_base64 = self._image_to_base64(image)
            
            response = self.session.post(
                f"{self.base_url}/api/v1/mask/process",
                json={
                    "mask_base64": mask_base64,
                    "image_base64": image_base64,
                    "boundary_fraction": boundary_fraction,
                    "analyze_colors": analyze_colors,
                    "skin_profile": skin_profile
                },
                timeout=60
            )
            response.raise_for_status()
            result = response.json()
            
            # Convert boundary back to image
            if result.get('boundary_image_base64'):
                result['boundary_image'] = self._base64_to_image(result['boundary_image_base64'])
            
            # Convert pixel_map to tuple keys for easier use
            if result.get('color_analysis', {}).get('pixel_map'):
                pixel_map = result['color_analysis']['pixel_map']
                pixel_map_tuples = {}
                for key, color in pixel_map.items():
                    try:
                        # Parse "(x, y)" string
                        key_clean = key.strip('()')
                        x, y = map(int, key_clean.split(','))
                        pixel_map_tuples[(x, y)] = color
                    except:
                        continue
                result['color_analysis']['pixel_map_tuples'] = pixel_map_tuples
            
            return result
        except Exception as e:
            logger.error(f"Process mask failed: {str(e)}")
            raise
    
    # ========================================================================
    # Convenience Methods for Complete Workflow
    # ========================================================================
    
    def upload_and_segment(
        self,
        image: np.ndarray,
        boundary_fraction: float = 0.075
    ) -> Dict:
        """
        Upload image and run segmentation (convenience method)
        
        Boundary extraction is ALWAYS performed automatically (required for color analysis).
        
        Args:
            image: numpy array (H, W, 3) in BGR format
            boundary_fraction: Boundary width fraction (default: 0.075 = 7.5%)
        
        Returns:
            Dictionary with:
            - job_id: Unique identifier
            - detections: Detection boxes and scores
            - mask_count: Number of masks found
            - boundary_ring_base64: Boundary ring image (always included)
        """
        try:
            # Convert numpy array to bytes for multipart upload
            _, buffer = cv2.imencode('.png', image)
            image_bytes = buffer.tobytes()
            
            # Create multipart form data
            files = {
                'file': ('image.png', image_bytes, 'image/png')
            }
            
            # Make request (boundary extraction is automatic)
            response = self.session.post(
                f"{self.base_url}/api/v1/upload-and-segment",
                files=files,
                params={
                    'boundary_fraction': boundary_fraction
                },
                timeout=60
            )
            response.raise_for_status()
            
            return response.json()
        except Exception as e:
            logger.error(f"Upload and segment failed: {str(e)}")
            raise
    
    def extract_boundary_from_job(
        self,
        job_id: str,
        boundary_fraction: float = 0.075,
        mask_index: int = 0
    ) -> Dict:
        """
        Extract boundary ring from a segmentation job
        
        Args:
            job_id: Job ID from upload_and_segment
            boundary_fraction: Boundary width (default 0.075 = 7.5%)
            mask_index: Which mask to use (default 0 = best)
        
        Returns:
            Dictionary with boundary_image_base64 and mask_base64
        """
        try:
            response = self.session.post(
                f"{self.base_url}/api/v1/mask/extract-boundary-from-job/{job_id}",
                params={
                    'boundary_fraction': boundary_fraction,
                    'mask_index': mask_index
                },
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error(f"Extract boundary failed: {str(e)}")
            raise

