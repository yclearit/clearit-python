"""
PDF Report Generator
Creates professional PDF reports with images and color analysis data
"""
import numpy as np
import cv2
from PIL import Image
import io
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import logging

# FIX: Workaround for reportlab compatibility issue with newer Python/OpenSSL
# The 'usedforsecurity' parameter is not supported by OpenSSL's md5
# Patch hashlib.md5 BEFORE importing reportlab
import hashlib
_original_md5 = hashlib.md5

def _patched_md5(data=None, *, usedforsecurity=True):
    """
    Patched md5 that ignores usedforsecurity parameter for compatibility with reportlab
    """
    # Ignore usedforsecurity parameter and call original md5
    if data is not None:
        return _original_md5(data)
    return _original_md5()

# Apply patch
hashlib.md5 = _patched_md5

logger = logging.getLogger(__name__)

try:
    from reportlab.lib.pagesizes import letter, A4
    from reportlab.lib.units import inch
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage, PageBreak, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False
    logger.warning("reportlab not installed. PDF generation will not work. Install with: pip install reportlab")


class PDFReportGenerator:
    """Generate PDF reports for tattoo color analysis"""
    
    @staticmethod
    def numpy_to_pil_image(img: np.ndarray) -> Image.Image:
        """Convert numpy array (BGR) to PIL Image (RGB)"""
        if len(img.shape) == 3:
            if img.shape[2] == 3:
                # BGR to RGB
                img_rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            else:
                img_rgb = img
        else:
            # Grayscale to RGB
            img_rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB)
        
        return Image.fromarray(img_rgb)
    
    @staticmethod
    def resize_image_for_pdf(img: np.ndarray, max_width: float = 2.3, max_height: float = 2.8) -> Tuple[Image.Image, float, float]:
        """
        Resize image to fit PDF page while maintaining aspect ratio
        
        Args:
            img: Input image (numpy array)
            max_width: Maximum width in inches
            max_height: Maximum height in inches
        
        Returns:
            (PIL Image, width_inches, height_inches)
        """
        pil_img = PDFReportGenerator.numpy_to_pil_image(img)
        
        # Get original dimensions
        orig_width, orig_height = pil_img.size
        aspect_ratio = orig_width / orig_height
        
        # Calculate new dimensions
        if aspect_ratio > (max_width / max_height):
            # Width is limiting factor
            new_width = max_width * inch
            new_height = (max_width / aspect_ratio) * inch
        else:
            # Height is limiting factor
            new_height = max_height * inch
            new_width = (max_height * aspect_ratio) * inch
        
        # Resize image
        pil_img_resized = pil_img.resize((int(new_width), int(new_height)), Image.Resampling.LANCZOS)
        
        return pil_img_resized, new_width, new_height
    
    @staticmethod
    def create_segmented_image(original_img: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """Create segmented image with mask overlay"""
        if mask is None:
            return original_img
        
        # Ensure mask is binary
        if len(mask.shape) == 3:
            mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
        binary_mask = ((mask > 127) * 255).astype(np.uint8)
        
        # Ensure original_img and mask have same dimensions
        if original_img.shape[:2] != binary_mask.shape[:2]:
            # Resize mask to match image
            binary_mask = cv2.resize(binary_mask, (original_img.shape[1], original_img.shape[0]), interpolation=cv2.INTER_NEAREST)
        
        # Create overlay
        overlay = original_img.copy()
        mask_color = np.array([220, 50, 80], dtype=np.uint8)  # Red-purple in BGR
        
        # Apply mask overlay - FIX: Use proper broadcasting
        mask_bool = binary_mask > 0
        
        # Create mask color image with same shape as overlay
        mask_color_img = np.zeros_like(overlay)
        mask_color_img[mask_bool] = mask_color  # Broadcast color to all masked pixels
        
        # Blend using addWeighted on the entire image
        overlay = cv2.addWeighted(overlay, 0.5, mask_color_img, 0.5, 0)
        
        return overlay
    
    @staticmethod
    def generate_report(
        original_image: np.ndarray,
        segmented_image: Optional[np.ndarray],
        mask: Optional[np.ndarray],
        boundary_image: Optional[np.ndarray],
        color_data: List[Dict],
        output_path: str
    ) -> bool:
        """
        Generate PDF report with images and color analysis
        
        Args:
            original_image: Original image (numpy array, BGR)
            segmented_image: Segmented image with mask overlay (optional)
            mask: Binary mask (optional, used to create segmented image if not provided)
            boundary_image: Boundary ring image (optional)
            color_data: List of color dictionaries with analysis data
            output_path: Path to save PDF file
        
        Returns:
            True if successful, False otherwise
        """
        if not REPORTLAB_AVAILABLE:
            logger.error("reportlab not available. Cannot generate PDF.")
            return False
        
        try:
            # Create PDF document
            doc = SimpleDocTemplate(output_path, pagesize=letter,
                                  leftMargin=0.5*inch, rightMargin=0.5*inch,
                                  topMargin=0.5*inch, bottomMargin=0.5*inch)
            story = []
            styles = getSampleStyleSheet()
            
            # Custom styles
            title_style = ParagraphStyle(
                'CustomTitle',
                parent=styles['Heading1'],
                fontSize=20,
                textColor=colors.HexColor('#1e6fde'),
                spaceAfter=12,
                alignment=TA_CENTER
            )
            
            heading_style = ParagraphStyle(
                'CustomHeading',
                parent=styles['Heading2'],
                fontSize=14,
                textColor=colors.HexColor('#333'),
                spaceAfter=8,
                spaceBefore=12
            )
            
            color_header_style = ParagraphStyle(
                'ColorHeader',
                parent=styles['Normal'],
                fontSize=12,
                textColor=colors.HexColor('#333'),
                spaceAfter=4,
                fontName='Helvetica-Bold'
            )
            
            color_text_style = ParagraphStyle(
                'ColorText',
                parent=styles['Normal'],
                fontSize=9,
                textColor=colors.HexColor('#555'),
                spaceAfter=8,
                leading=11
            )
            
            # Title
            story.append(Paragraph("Tattoo Color Analysis Report", title_style))
            story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", styles['Normal']))
            story.append(Spacer(1, 0.2 * inch))
            
            # Prepare images
            images_data = []
            
            # Original image
            orig_pil, orig_w, orig_h = PDFReportGenerator.resize_image_for_pdf(original_image)
            orig_buffer = io.BytesIO()
            orig_pil.save(orig_buffer, format='PNG')
            orig_buffer.seek(0)
            images_data.append(("Original Image", orig_buffer, orig_w, orig_h))
            
            # Segmented image
            if segmented_image is not None:
                seg_pil, seg_w, seg_h = PDFReportGenerator.resize_image_for_pdf(segmented_image)
            elif mask is not None:
                seg_img = PDFReportGenerator.create_segmented_image(original_image, mask)
                seg_pil, seg_w, seg_h = PDFReportGenerator.resize_image_for_pdf(seg_img)
            else:
                seg_pil, seg_w, seg_h = None, None, None
            
            if seg_pil is not None:
                seg_buffer = io.BytesIO()
                seg_pil.save(seg_buffer, format='PNG')
                seg_buffer.seek(0)
                images_data.append(("Segmented Image", seg_buffer, seg_w, seg_h))
            
            # Boundary image
            if boundary_image is not None:
                bound_pil, bound_w, bound_h = PDFReportGenerator.resize_image_for_pdf(boundary_image)
                bound_buffer = io.BytesIO()
                bound_pil.save(bound_buffer, format='PNG')
                bound_buffer.seek(0)
                images_data.append(("Boundary Ring", bound_buffer, bound_w, bound_h))
            
            # Create image table (3 columns horizontally)
            if len(images_data) > 0:
                available_width = 7.5 * inch
                col_width = available_width / len(images_data)
                
                # Create table data with images
                image_table_data = []
                for label, buffer, img_w, img_h in images_data:
                    buffer.seek(0)
                    img = RLImage(buffer, width=img_w, height=img_h)
                    # Each cell: label + image
                    cell_content = [
                        Paragraph(f"<b>{label}</b>", styles['Normal']),
                        Spacer(1, 0.05 * inch),
                        img
                    ]
                    image_table_data.append(cell_content)
                
                # Create table row
                image_table = Table([image_table_data], colWidths=[col_width] * len(images_data))
                image_table.setStyle(TableStyle([
                    ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 4),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                    ('TOPPADDING', (0, 0), (-1, -1), 4),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                ]))
                
                story.append(image_table)
                story.append(Spacer(1, 0.3 * inch))
            
            # Color Analysis Section
            if color_data and len(color_data) > 0:
                story.append(Paragraph("Color Analysis Results", heading_style))
                story.append(Spacer(1, 0.1 * inch))
                
                # Organize colors into 3 columns
                colors_per_column = (len(color_data) + 2) // 3
                columns = [[], [], []]
                
                for idx, color_info in enumerate(color_data):
                    col_idx = idx // colors_per_column
                    if col_idx < 3:
                        columns[col_idx].append(color_info)
                
                # Build color information for each column
                color_column_elements = []
                for col_colors in columns:
                    col_elements = []
                    for color_info in col_colors:
                        color_name = color_info.get('color', 'Unknown').replace('_', ' ').title()
                        percentage = color_info.get('percentage', 0)
                        pixel_count = color_info.get('pixel_count', 0)
                        laser = color_info.get('laser', {})
                        
                        # Color header
                        header = Paragraph(f"<b>{color_name}</b> ({percentage:.1f}%)", color_header_style)
                        col_elements.append(header)
                        
                        # Laser info
                        wavelength = laser.get('wavelength', 'N/A')
                        laser_type = laser.get('type', 'N/A')
                        effectiveness = laser.get('effectiveness', 'Unknown')
                        spot_size = laser.get('spot_size', 'N/A')
                        fluence = laser.get('fluence', 'N/A')
                        notes = laser.get('notes', '')
                        alternate = laser.get('alternate')
                        
                        info_lines = [
                            f"<b>Primary:</b> {wavelength} nm {laser_type}",
                            f"<b>Effectiveness:</b> {effectiveness}",
                            f"<b>Spot Size:</b> {spot_size}",
                            f"<b>Fluence:</b> {fluence}",
                        ]
                        
                        if alternate:
                            alt_wavelength = alternate.get('wavelength', 'N/A')
                            alt_type = alternate.get('type', '')
                            alt_effectiveness = alternate.get('effectiveness', 'N/A')
                            info_lines.append(f"<b>Alternate:</b> {alt_wavelength} nm {alt_type} ({alt_effectiveness})")
                        
                        info_lines.append(f"<b>Pixels:</b> {pixel_count:,}")
                        if notes:
                            info_lines.append(f"<i>{notes}</i>")
                        
                        info_text = "<br/>".join(info_lines)
                        col_elements.append(Paragraph(info_text, color_text_style))
                        col_elements.append(Spacer(1, 0.2 * inch))
                    
                    color_column_elements.append(col_elements)
                
                # Create 3-column table for colors
                # Find max length to pad columns
                max_elements = max(len(col) for col in color_column_elements) if color_column_elements else 0
                
                # Pad columns to same length
                for col in color_column_elements:
                    while len(col) < max_elements:
                        col.append(Spacer(1, 0.1 * inch))
                
                # Create table rows
                if len(color_column_elements) == 3:
                    color_rows = []
                    for i in range(max_elements):
                        row = [
                            color_column_elements[0][i] if i < len(color_column_elements[0]) else Spacer(1, 0.1 * inch),
                            color_column_elements[1][i] if i < len(color_column_elements[1]) else Spacer(1, 0.1 * inch),
                            color_column_elements[2][i] if i < len(color_column_elements[2]) else Spacer(1, 0.1 * inch)
                        ]
                        color_rows.append(row)
                    
                    colors_table = Table(color_rows, colWidths=[2.4 * inch, 2.4 * inch, 2.4 * inch])
                elif len(color_column_elements) == 2:
                    color_rows = []
                    for i in range(max_elements):
                        row = [
                            color_column_elements[0][i] if i < len(color_column_elements[0]) else Spacer(1, 0.1 * inch),
                            color_column_elements[1][i] if i < len(color_column_elements[1]) else Spacer(1, 0.1 * inch)
                        ]
                        color_rows.append(row)
                    colors_table = Table(color_rows, colWidths=[3.6 * inch, 3.6 * inch])
                else:
                    # Single column
                    color_rows = [[elem] for elem in color_column_elements[0]] if color_column_elements[0] else []
                    colors_table = Table(color_rows, colWidths=[7.2 * inch]) if color_rows else None
                
                if colors_table:
                    colors_table.setStyle(TableStyle([
                        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                        ('LEFTPADDING', (0, 0), (-1, -1), 6),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                        ('TOPPADDING', (0, 0), (-1, -1), 4),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
                        ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#fafafa')),
                        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
                    ]))
                    story.append(colors_table)
            
            # Build PDF
            doc.build(story)
            logger.info(f"PDF report generated successfully: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error generating PDF report: {str(e)}", exc_info=True)
            return False
