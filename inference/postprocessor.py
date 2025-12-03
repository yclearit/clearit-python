# inference/postprocessor.py
import cv2
import numpy as np
from config import Config


class MaskPostprocessor:
    """Handles mask postprocessing and visualization."""

    @staticmethod
    def resize_mask_to_original(mask, scale, orig_size, padded_size):
        """
        Resize mask from model output to original image dimensions
        (Matching the working inference code)
        
        Args:
            mask: Raw mask from model output
            scale: Scale factor used during preprocessing
            orig_size: (orig_h, orig_w) - original image dimensions
            padded_size: (pad_h, pad_w) - padded/resized dimensions before padding
        
        Returns:
            Resized mask matching original image dimensions
        """
        orig_h, orig_w = orig_size
        pad_h, pad_w = padded_size
        
        # Handle different mask shapes
        if len(mask.shape) == 3:
            mask = mask[0]  # Take first channel if 3D
        elif len(mask.shape) == 4:
            mask = mask[0, 0]  # Remove batch and channel dimensions
        
        # Step 1: Resize mask from model output size (usually smaller) to padded size (640x640)
        if mask.shape[0] != 640 or mask.shape[1] != 640:
            mask = cv2.resize(mask, (640, 640), interpolation=cv2.INTER_LINEAR)
        
        # Step 2: Crop the mask to remove padding (get only the scaled image part)
        mask_cropped = mask[:pad_h, :pad_w]
        
        # Step 3: Resize to original image dimensions
        mask_final = cv2.resize(mask_cropped, (orig_w, orig_h), interpolation=cv2.INTER_LINEAR)
        
        return mask_final

    @staticmethod
    def extract_boundary_ring_from_binary_mask(img, binary_mask_uint8, boundary_fraction=None):
        """
        Creates a colored boundary ring - just the edge pixels of the mask.
        Super simple: mask - eroded_mask = inner boundary ring.
        
        Args:
            img: Original BGR image
            binary_mask_uint8: (H, W) numpy array with values 0 or 255
            boundary_fraction: Fraction of image size for boundary width (default 0.05)
        
        Returns:
            ring_image: Black background with only boundary pixels colored from original img
        """
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION

        # Convert to binary (0 or 1)
        binary_mask = (binary_mask_uint8 > 0).astype(np.uint8)
        
        # Calculate how thick the boundary should be
        h, w = binary_mask.shape
        # boundary_fraction controls width: 0.01 = thin, 0.1 = thick
        # Make it a percentage of the mask width (not height which could be wrong orientation)
        boundary_width = max(3, int(min(h, w) * boundary_fraction))
        
        # Create boundary by eroding the mask and subtracting
        # This gives us a ring INSIDE the mask edge
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (boundary_width, boundary_width))
        eroded = cv2.erode(binary_mask, kernel, iterations=1)
        
        # Boundary = original - eroded (the ring just inside the edge)
        boundary_mask = binary_mask - eroded
        
        # Apply the original image colors to the boundary pixels
        ring_colored = np.zeros_like(img)
        ring_colored[boundary_mask > 0] = img[boundary_mask > 0]
        
        return ring_colored
    # ------------------------------------------------------------------
    # 1. Classic mask overlay (kept unchanged)
    # ------------------------------------------------------------------
    @staticmethod
    def apply_segmentation_mask(img, inference_result,
                                score_threshold=None,
                                boundary=False,
                                boundary_fraction=None):
        if score_threshold is None:
            score_threshold = Config.SCORE_THRESHOLD
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION

        img_vis = img.copy()
        dets = inference_result['detections']
        masks = inference_result['masks']
        orig_size = inference_result['orig_size']
        padded_size = inference_result['padded_size']
        scale = inference_result.get('scale', 1.0)  # Get scale from inference result

        orig_h, orig_w = orig_size
        pad_h, pad_w = padded_size

        if dets is None or len(dets) == 0:
            return img_vis

        for i in range(len(dets)):
            det = dets[i]
            if len(det) < 5 or det[4] < score_threshold:
                continue

            if masks is not None and i < len(masks):
                mask = masks[i]
                
                # Use the same mask resizing logic as the working inference code
                mask_resized = MaskPostprocessor.resize_mask_to_original(
                    mask, scale, orig_size, padded_size
                )
                
                # Convert to binary mask
                mask_binary = (mask_resized > 0.5).astype(np.uint8)

                # Fill tattoo region
                colored_mask = np.zeros_like(img_vis)
                colored_mask[:, :] = Config.TATTOO_MASK_COLOR
                img_vis = np.where(
                    mask_binary[:, :, None] == 1,
                    cv2.addWeighted(img_vis, 0.5, colored_mask, 0.5, 0),
                    img_vis
                )

                # Draw boundary if requested
                if boundary:
                    boundary_mask = MaskPostprocessor._compute_boundary_mask(
                        mask_binary, boundary_fraction
                    )
                    img_vis[boundary_mask == 1] = Config.BOUNDARY_COLOR

        return img_vis

    # ------------------------------------------------------------------
    # 2. Extract only the boundary ring (unchanged)
    # ------------------------------------------------------------------
    @staticmethod
    def extract_boundary_ring(img, inference_result,
                             score_threshold=None,
                             boundary_fraction=None):
        if score_threshold is None:
            score_threshold = Config.SCORE_THRESHOLD
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION

        ring_region = np.zeros_like(img)
        dets = inference_result['detections']
        masks = inference_result['masks']
        orig_size = inference_result['orig_size']
        padded_size = inference_result['padded_size']
        scale = inference_result.get('scale', 1.0)  # Get scale from inference result

        orig_h, orig_w = orig_size
        pad_h, pad_w = padded_size

        if dets is None or len(dets) == 0:
            return ring_region

        for i in range(len(dets)):
            det = dets[i]
            if len(det) < 5 or det[4] < score_threshold:
                continue

            if masks is not None and i < len(masks):
                mask = masks[i]
                if mask.size == 0:
                    continue
                
                # Use the same mask resizing logic as the working inference code
                mask_resized = MaskPostprocessor.resize_mask_to_original(
                    mask, scale, orig_size, padded_size
                )
                
                # Convert to binary mask
                mask_binary = (mask_resized > 0.5).astype(np.uint8)

                ring_mask = MaskPostprocessor._compute_boundary_mask(
                    mask_binary, boundary_fraction
                )
                ring_region[ring_mask == 1] = img[ring_mask == 1]

        return ring_region

    # ------------------------------------------------------------------
    # 3. NEW: Boundary ring with faded original image in background
    # ------------------------------------------------------------------
    @staticmethod
    def boundary_ring_with_context(original_img_bgr,
                                   inference_result,
                                   fade_alpha=0.25,
                                   score_threshold=None,
                                   boundary_fraction=None):
        """
        Returns a beautiful visualization:
        - Faded original image as background
        - Sharp, real-texture boundary ring on top

        Args:
            original_img_bgr: Full original image (BGR)
            inference_result: dict from SegmentationInference
            fade_alpha: 0.0 = fully transparent, 0.5 = half strength (0.2–0.3 looks best)
            score_threshold / boundary_fraction: same as above

        Returns:
            np.ndarray (BGR) ready for display
        """
        if score_threshold is None:
            score_threshold = Config.SCORE_THRESHOLD
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION

        # 1. Get pure boundary ring (black background)
        ring = MaskPostprocessor.extract_boundary_ring(
            original_img_bgr, inference_result,
            score_threshold=score_threshold,
            boundary_fraction=boundary_fraction
        )

        # 2. Create faded version of original image
        faded = cv2.addWeighted(original_img_bgr, fade_alpha, original_img_bgr, 0, 0)

        # 3. Overlay only the colored boundary pixels
        mask = np.any(ring > 30, axis=-1)  # avoid tiny noise
        result = faded.copy()
        result[mask] = ring[mask]

        return result

    # ------------------------------------------------------------------
    # 4. Internal helper (unchanged)
    # ------------------------------------------------------------------
    @staticmethod
    def _compute_boundary_mask(mask_binary, boundary_fraction):
        """
        Extract boundary ring from binary mask using simple erosion.
        
        Args:
            mask_binary: Binary mask (H, W) with values 0 or 1
            boundary_fraction: Fraction of image size for boundary width
            
        Returns:
            Boundary mask (H, W) with values 0 or 1
        """
        # Calculate kernel size
        kernel_size = max(3, min(15, int(mask_binary.shape[0] * boundary_fraction)))
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        
        # Simple boundary: original - eroded
        eroded = cv2.erode(mask_binary, kernel, iterations=1)
        boundary = mask_binary - eroded
        
        # If erosion removed everything, use gradient fallback
        if np.sum(boundary) == 0:
            kernel_small = np.ones((3, 3), np.uint8)
            boundary = cv2.morphologyEx(mask_binary, cv2.MORPH_GRADIENT, kernel_small)
            boundary = (boundary > 0).astype(np.uint8)
        
        return boundary