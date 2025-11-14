import cv2
import numpy as np
from config import Config


class MaskPostprocessor:
    """Handles mask postprocessing and visualization."""
    
    @staticmethod
    def apply_segmentation_mask(img, inference_result, 
                                score_threshold=None,
                                boundary=False, 
                                boundary_fraction=None):
        """
        Apply segmentation mask overlay to image.
        
        Args:
            img (np.ndarray): Input image in BGR format
            inference_result (dict): Inference results from SegmentationInference
            score_threshold (float): Detection score threshold
            boundary (bool): Whether to draw boundaries
            boundary_fraction (float): Boundary width as fraction of image size
            
        Returns:
            np.ndarray: Image with mask overlay
        """
        if score_threshold is None:
            score_threshold = Config.SCORE_THRESHOLD
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION
            
        img_vis = img.copy()
        dets = inference_result['detections']
        masks = inference_result['masks']
        orig_size = inference_result['orig_size']
        padded_size = inference_result['padded_size']
        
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
                if mask.size == 0:
                    continue
                if len(mask.shape) == 3:
                    mask = mask[0]

                # Resize mask to original image size
                mask_cropped = mask[:pad_h, :pad_w]
                mask_resized = cv2.resize(
                    mask_cropped, 
                    (orig_w, orig_h), 
                    interpolation=cv2.INTER_NEAREST
                )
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
    
    @staticmethod
    def extract_boundary_ring(img, inference_result,
                             score_threshold=None,
                             boundary_fraction=None):
        """
        Extract only the boundary ring with real texture.
        
        Args:
            img (np.ndarray): Input image in BGR format
            inference_result (dict): Inference results from SegmentationInference
            score_threshold (float): Detection score threshold
            boundary_fraction (float): Boundary width as fraction of image size
            
        Returns:
            np.ndarray: Image showing only boundary ring
        """
        if score_threshold is None:
            score_threshold = Config.SCORE_THRESHOLD
        if boundary_fraction is None:
            boundary_fraction = Config.BOUNDARY_FRACTION
            
        ring_region = np.zeros_like(img)
        dets = inference_result['detections']
        masks = inference_result['masks']
        orig_size = inference_result['orig_size']
        padded_size = inference_result['padded_size']
        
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
                if len(mask.shape) == 3:
                    mask = mask[0]
                    
                # Resize mask to original image size
                mask_cropped = mask[:pad_h, :pad_w]
                mask_resized = cv2.resize(
                    mask_cropped, 
                    (orig_w, orig_h), 
                    interpolation=cv2.INTER_NEAREST
                )
                mask_binary = (mask_resized > 0.5).astype(np.uint8)
                
                # Compute boundary
                ring_mask = MaskPostprocessor._compute_boundary_mask(
                    mask_binary, boundary_fraction
                )
                ring_region[ring_mask == 1] = img[ring_mask == 1]

        return ring_region
    
    @staticmethod
    def _compute_boundary_mask(mask_binary, boundary_fraction):
        """
        Compute boundary mask using erosion.
        
        Args:
            mask_binary (np.ndarray): Binary mask
            boundary_fraction (float): Boundary width as fraction
            
        Returns:
            np.ndarray: Boundary mask
        """
        kernel_size = max(1, int(mask_binary.shape[0] * boundary_fraction))
        kernel = cv2.getStructuringElement(
            cv2.MORPH_ELLIPSE, 
            (kernel_size * 2 + 1, kernel_size * 2 + 1)
        )
        
        # Pad, erode, then crop back
        pad = kernel_size + 5
        padded_mask = cv2.copyMakeBorder(
            mask_binary, pad, pad, pad, pad,
            cv2.BORDER_CONSTANT, value=0
        )
        eroded_padded = cv2.erode(padded_mask, kernel, iterations=1)
        eroded = eroded_padded[pad:-pad, pad:-pad]
        
        # Compute ring
        ring_mask = mask_binary.astype(np.int32) - eroded.astype(np.int32)
        ring_mask = (ring_mask > 0).astype(np.uint8)
        
        return ring_mask