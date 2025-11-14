import streamlit as st
from utils.image_utils import ImageUtils


class DisplayUtils:
    """Utilities for displaying images in Streamlit."""
    
    @staticmethod
    def display_side_by_side(images, captions, height=None):
        """
        Display multiple images side by side.
        
        Args:
            images (list): List of images to display
            captions (list): List of captions
            height (int): Display height
        """
        cols = st.columns(len(images))
        
        for col, img, caption in zip(cols, images, captions):
            with col:
                if height is not None:
                    img = ImageUtils.resize_for_display(img, height=height)
                st.image(img, caption=caption, use_container_width=True)
    
    @staticmethod
    def display_segmentation_results(img, inference_result, 
                                     postprocessor, height=None):
        """
        Display full overlay and boundary ring side by side.
        
        Args:
            img (np.ndarray): Input image
            inference_result (dict): Inference results
            postprocessor: MaskPostprocessor instance
            height (int): Display height
        """
        # Generate visualizations
        full_overlay = postprocessor.apply_segmentation_mask(
            img, inference_result, boundary=True
        )
        boundary_ring = postprocessor.extract_boundary_ring(
            img, inference_result
        )
        
        # Display
        DisplayUtils.display_side_by_side(
            [full_overlay, boundary_ring],
            ["Full Overlay (Yellow Ring)", "Boundary Ring Only (Real Texture)"],
            height=height
        )