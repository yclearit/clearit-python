# ============================================================================
# ADD THIS TO api/main.py
# ============================================================================

# 1. Add this Request model after BoundaryExtractionRequest (around line 110):

class ProcessMaskRequest(BaseModel):
    """Request to process a mask (extract boundary and optionally analyze colors)"""
    mask_base64: str
    image_base64: str
    boundary_fraction: float = 0.075
    analyze_colors: bool = False
    skin_profile: Optional[Dict] = None


# 2. Add this endpoint after extract_boundary endpoint (around line 460):

@app.post("/api/v1/mask/process")
async def process_mask(request: ProcessMaskRequest):
    """
    Process a mask: extract boundary and optionally analyze colors
    
    This is the key endpoint for the interactive workflow:
    1. User uploads image → gets segmentation mask
    2. User edits mask (add/remove regions)
    3. User calls this endpoint with edited mask → gets boundary + color analysis
    
    Args:
        mask_base64: Base64 encoded mask (can be edited/refined)
        image_base64: Base64 encoded original image
        boundary_fraction: Fraction of mask width for boundary (default: 0.075)
        analyze_colors: If True, also perform color analysis (default: False)
        skin_profile: Optional skin profile for color analysis
    
    Returns:
        - boundary_image_base64: Boundary ring image (always included)
        - color_analysis: Color analysis results (if analyze_colors=True)
        - status: "completed"
    """
    try:
        # Decode images
        mask = base64_to_image(request.mask_base64)
        image = base64_to_image(request.image_base64)
        
        # Convert mask to grayscale if needed
        if len(mask.shape) == 3:
            mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
        
        # Extract boundary (always)
        logger.info("Extracting boundary from mask...")
        boundary_ring = mask_processing_service.extract_boundary_ring(
            image, mask, boundary_fraction=request.boundary_fraction
        )
        
        response_data = {
            "boundary_image_base64": image_to_base64(boundary_ring),
            "status": "completed"
        }
        
        # Optionally analyze colors
        if request.analyze_colors:
            logger.info("Analyzing colors in boundary ring...")
            try:
                color_result = color_analysis_service.analyze_boundary_ring(
                    boundary_ring,
                    skin_profile=request.skin_profile
                )
                
                response_data["color_analysis"] = {
                    "colors": color_result['colors'],
                    "pixel_map": color_result['pixel_map'],
                    "analysis_id": str(uuid.uuid4())
                }
                logger.info("Color analysis complete")
            except Exception as e:
                logger.error(f"Color analysis failed: {str(e)}")
                response_data["color_analysis_error"] = str(e)
        
        return response_data
    except Exception as e:
        logger.error(f"Process mask error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Process mask failed: {str(e)}")


# 3. Update upload_and_segment to make extract_boundary optional again:

# Change the function signature from:
# async def upload_and_segment(file: UploadFile = File(...), boundary_fraction: float = 0.075):
# To:
# async def upload_and_segment(file: UploadFile = File(...), extract_boundary: bool = False, boundary_fraction: float = 0.075):

# And change the boundary extraction from always-on to conditional:
# if extract_boundary and result.get('masks') is not None and len(result['masks']) > 0:

