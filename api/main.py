"""
FastAPI application for Tattoo Segmentation & Color Analysis
Main API gateway for all backend services
"""
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict
import uvicorn
import numpy as np
import cv2
import base64
import io
from PIL import Image
import uuid
import logging
import tempfile

from services.segmentation_service import SegmentationService
from services.color_analysis_service import ColorAnalysisService
from services.mask_processing_service import MaskProcessingService

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Tattoo Segmentation & Color Analysis API",
    description="API for tattoo segmentation, mask processing, and color analysis",
    version="1.0.0"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize services
segmentation_service = SegmentationService()
color_analysis_service = ColorAnalysisService()
mask_processing_service = MaskProcessingService()

# In-memory job storage
job_storage = {}


# ============================================================================
# Pydantic Models
# ============================================================================

class SegmentationRequest(BaseModel):
    image_base64: str
    image_format: str = "png"


class SegmentationResponse(BaseModel):
    job_id: str
    masks: Optional[List] = None
    detections: Optional[List] = None
    status: str = "completed"


class ColorAnalysisRequest(BaseModel):
    boundary_image_base64: str
    skin_profile: Optional[Dict] = None


class ColorAnalysisResponse(BaseModel):
    analysis_id: str
    colors: List[Dict]
    pixel_map: Dict[str, str]
    status: str = "completed"


class BoundaryExtractionRequest(BaseModel):
    mask_base64: str
    image_base64: str
    boundary_fraction: float = 0.075


class ProcessMaskRequest(BaseModel):
    """Request to process a mask (extract boundary and optionally analyze colors)"""
    mask_base64: str
    image_base64: str
    boundary_fraction: float = 0.075
    analyze_colors: bool = False
    skin_profile: Optional[Dict] = None


class UploadToStreamlitRequest(BaseModel):
    """Request to upload image to Streamlit via base64"""
    image_base64: str
    auto_process: bool = True
    image_format: str = "png"  # png, jpg, jpeg


# ============================================================================
# Utility Functions
# ============================================================================

def base64_to_image(base64_str: str) -> np.ndarray:
    """Convert base64 string to numpy image array"""
    try:
        if not base64_str or not isinstance(base64_str, str):
            raise ValueError("Base64 string is empty or not a string")
        
        if ',' in base64_str:
            base64_str = base64_str.split(',')[1]
        
        base64_str = base64_str.strip().replace('\n', '').replace('\r', '').replace(' ', '')
        
        import re
        if not re.match(r'^[A-Za-z0-9+/=]+$', base64_str):
            raise ValueError("Invalid base64 characters")
        
        if len(base64_str) < 100:
            raise ValueError(f"Base64 string too short ({len(base64_str)} chars)")
        
        missing_padding = len(base64_str) % 4
        if missing_padding:
            base64_str += '=' * (4 - missing_padding)
        
        try:
            image_data = base64.b64decode(base64_str, validate=True)
        except Exception as e:
            raise ValueError(f"Invalid base64 encoding: {str(e)}")
        
        if len(image_data) < 100:
            raise ValueError(f"Decoded image data too small ({len(image_data)} bytes)")
        
        try:
            image = Image.open(io.BytesIO(image_data))
            image.verify()
        except Exception as e:
            raise ValueError(f"Cannot identify image format: {str(e)}")
        
        image = Image.open(io.BytesIO(image_data))
        if image.mode != 'RGB':
            image = image.convert('RGB')
        
        return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    except ValueError as e:
        logger.error(f"Error decoding base64 image: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")
    except Exception as e:
        logger.error(f"Error decoding base64 image: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Invalid image data: {str(e)}")


def image_to_base64(image: np.ndarray, format: str = "png") -> str:
    """Convert numpy image array to base64 string"""
    try:
        if len(image.shape) == 3:
            image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        else:
            image_rgb = image
        
        pil_image = Image.fromarray(image_rgb)
        buffer = io.BytesIO()
        pil_image.save(buffer, format=format.upper())
        return base64.b64encode(buffer.getvalue()).decode()
    except Exception as e:
        logger.error(f"Error encoding image: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error encoding image: {str(e)}")


# ============================================================================
# API Routes
# ============================================================================

@app.get("/")
async def root():
    return {"status": "healthy", "service": "Tattoo Segmentation & Color Analysis API", "version": "1.0.0"}


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "services": {
            "segmentation": "operational",
            "color_analysis": "operational",
            "mask_processing": "operational"
        }
    }


@app.post("/api/v1/segmentation/infer", response_model=SegmentationResponse)
async def run_segmentation(request: SegmentationRequest):
    """Run segmentation inference on an image"""
    try:
        image = base64_to_image(request.image_base64)
        result = segmentation_service.run_inference(image)
        
        masks_serializable = None
        if result.get('masks') is not None:
            masks_serializable = [
                mask.tolist() if isinstance(mask, np.ndarray) else mask
                for mask in result['masks']
            ]
        
        detections_serializable = []
        if result.get('detections') is not None:
            for det in result['detections']:
                if isinstance(det, np.ndarray):
                    detections_serializable.append(det.tolist())
                elif isinstance(det, (list, tuple)):
                    detections_serializable.append([float(x) if isinstance(x, (int, float, np.number)) else x for x in det])
                else:
                    detections_serializable.append(det)
        
        job_id = str(uuid.uuid4())
        job_storage[job_id] = {"status": "completed", "result": result}
        
        return SegmentationResponse(
            job_id=job_id,
            masks=masks_serializable,
            detections=detections_serializable,
            status="completed"
        )
    except Exception as e:
        logger.error(f"Segmentation error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Segmentation failed: {str(e)}")


@app.post("/api/v1/color/analyze", response_model=ColorAnalysisResponse)
async def analyze_colors(request: ColorAnalysisRequest):
    """Analyze colors in a boundary ring image"""
    try:
        boundary_image = base64_to_image(request.boundary_image_base64)
        result = color_analysis_service.analyze_boundary_ring(
            boundary_image,
            skin_profile=request.skin_profile
        )
        
        analysis_id = str(uuid.uuid4())
        job_storage[analysis_id] = {"status": "completed", "result": result}
        
        return ColorAnalysisResponse(
            analysis_id=analysis_id,
            colors=result['colors'],
            pixel_map=result['pixel_map'],
            status="completed"
        )
    except Exception as e:
        logger.error(f"Color analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Color analysis failed: {str(e)}")


@app.post("/api/v1/mask/extract-boundary")
async def extract_boundary(request: BoundaryExtractionRequest):
    """Extract boundary ring from a mask"""
    try:
        mask = base64_to_image(request.mask_base64)
        image = base64_to_image(request.image_base64)
        
        if len(mask.shape) == 3:
            mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
        
        boundary_ring = mask_processing_service.extract_boundary_ring(
            image, mask, boundary_fraction=request.boundary_fraction
        )
        
        return {
            "boundary_image_base64": image_to_base64(boundary_ring),
            "status": "completed"
        }
    except Exception as e:
        logger.error(f"Boundary extraction error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Boundary extraction failed: {str(e)}")


@app.post("/api/v1/mask/process")
async def process_mask(request: ProcessMaskRequest):
    """
    Process a mask: extract boundary and optionally analyze colors
    
    This is the key endpoint for the interactive workflow:
    1. User uploads image → gets segmentation mask
    2. User edits mask (add/remove regions)
    3. User calls this endpoint with edited mask → gets boundary + color analysis
    """
    try:
        mask = base64_to_image(request.mask_base64)
        image = base64_to_image(request.image_base64)
        
        if len(mask.shape) == 3:
            mask = cv2.cvtColor(mask, cv2.COLOR_BGR2GRAY)
        
        logger.info("Extracting boundary from mask...")
        boundary_ring = mask_processing_service.extract_boundary_ring(
            image, mask, boundary_fraction=request.boundary_fraction
        )
        
        response_data = {
            "boundary_image_base64": image_to_base64(boundary_ring),
            "status": "completed"
        }
        
        if request.analyze_colors:
            logger.info("Analyzing colors in FULL mask region...")
            try:
                # IMPORTANT: Analyze the full segmentation mask area (not just the boundary ring)
                color_result = color_analysis_service.analyze_mask_region(
                    image,
                    mask,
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


@app.post("/api/v1/upload")
async def upload_image(file: UploadFile = File(...)):
    """Upload image file and return base64 representation"""
    try:
        contents = await file.read()
        pil_image = Image.open(io.BytesIO(contents))
        if pil_image.mode != 'RGB':
            pil_image = pil_image.convert('RGB')
        image_array_rgb = np.array(pil_image)
        image_array_bgr = cv2.cvtColor(image_array_rgb, cv2.COLOR_RGB2BGR)
        
        return {
            "image_base64": image_to_base64(image_array_bgr),
            "format": file.content_type,
            "size": len(contents),
            "message": "Use the 'image_base64' value in other endpoints"
        }
    except Exception as e:
        logger.error(f"Upload error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/api/v1/upload-and-segment")
async def upload_and_segment(
    file: UploadFile = File(...),
    extract_boundary: bool = False,
    boundary_fraction: float = 0.075
):
    """
    Upload image and run segmentation
    
    Boundary extraction is optional to allow users to edit the mask first.
    Use /api/v1/mask/process after editing mask to get boundary + color analysis.
    """
    try:
        contents = await file.read()
        pil_image = Image.open(io.BytesIO(contents))
        if pil_image.mode != 'RGB':
            pil_image = pil_image.convert('RGB')
        image_array_rgb = np.array(pil_image)
        image_array_bgr = cv2.cvtColor(image_array_rgb, cv2.COLOR_RGB2BGR)
        
        logger.info(f"Processing image: {image_array_bgr.shape}, format: {file.content_type}")
        
        h, w = image_array_bgr.shape[:2]
        max_dimension = 2000
        scale_factor = 1.0
        original_size = (w, h)
        
        if max(h, w) > max_dimension:
            scale_factor = max_dimension / max(h, w)
            new_w = int(w * scale_factor)
            new_h = int(h * scale_factor)
            logger.info(f"Downsampling image from {w}x{h} to {new_w}x{new_h}")
            image_array_bgr = cv2.resize(image_array_bgr, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        logger.info("Running segmentation inference...")
        result = segmentation_service.run_inference(image_array_bgr)
        logger.info(f"Segmentation complete: {len(result.get('detections', []))} detections")
        
        job_id = str(uuid.uuid4())
        
        masks_serializable = None
        mask_count = 0
        if result.get('masks') is not None:
            mask_count = len(result['masks'])
            h, w = image_array_bgr.shape[:2]
            total_pixels = h * w
            
            if total_pixels > 1000000:
                logger.info(f"Skipping full mask arrays (image too large: {total_pixels} pixels)")
                masks_serializable = None
            else:
                logger.info("Converting masks to serializable format...")
                masks_serializable = []
                for i, mask in enumerate(result['masks']):
                    if isinstance(mask, np.ndarray):
                        masks_serializable.append(mask.tolist())
                logger.info("Masks converted")
        
        detections_serializable = []
        logger.info("Converting detections to serializable format...")
        if result.get('detections') is not None:
            for det in result['detections']:
                if isinstance(det, np.ndarray):
                    detections_serializable.append(det.tolist())
                elif isinstance(det, (list, tuple)):
                    detections_serializable.append([float(x) if isinstance(x, (int, float, np.number)) else x for x in det])
                else:
                    detections_serializable.append(det)
        
        job_storage[job_id] = {
            "status": "completed",
            "result": result,
            "original_image": image_array_bgr,
            "original_size": original_size
        }
        
        logger.info("Preparing response...")
        response_data = {
            "job_id": job_id,
            "masks": masks_serializable,
            "mask_count": mask_count,
            "detections": detections_serializable,
            "status": "completed",
            "image_info": {
                "format": file.content_type,
                "size": len(contents),
                "dimensions": f"{image_array_bgr.shape[1]}x{image_array_bgr.shape[0]}",
                "original_dimensions": f"{original_size[0]}x{original_size[1]}",
                "scale_factor": scale_factor
            }
        }
        
        if extract_boundary and result.get('masks') is not None and len(result['masks']) > 0:
            try:
                logger.info("Extracting boundary ring...")
                scores = [d[4] if len(d) > 4 else 0 for d in result.get('detections', [])]
                best_idx = np.argmax(scores) if scores else 0
                raw_mask = result['masks'][best_idx]
                
                from inference.postprocessor import MaskPostprocessor
                orig_size = result.get('orig_size')
                padded_size = result.get('padded_size')
                scale = result.get('scale', 1.0)
                
                mask_resized = MaskPostprocessor.resize_mask_to_original(
                    raw_mask, scale, orig_size, padded_size
                )
                binary_mask = (mask_resized > 0.5).astype(np.uint8) * 255
                
                boundary_ring = mask_processing_service.extract_boundary_ring(
                    image_array_bgr, binary_mask, boundary_fraction=boundary_fraction
                )
                
                boundary_ring_base64 = image_to_base64(boundary_ring)
                response_data["boundary_ring_base64"] = boundary_ring_base64
                logger.info("Boundary ring extracted successfully")
            except Exception as e:
                logger.error(f"Failed to extract boundary ring: {str(e)}", exc_info=True)
                response_data["boundary_extraction_error"] = str(e)
        
        if masks_serializable is None and mask_count > 0:
            response_data["message"] = f"Masks not included (image too large). {mask_count} mask(s) available."
        
        logger.info("Sending response...")
        return response_data
    except Exception as e:
        logger.error(f"Upload and segment error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload and segment failed: {str(e)}")


@app.post("/api/v1/mask/extract-boundary-from-job/{job_id}")
async def extract_boundary_from_job(
    job_id: str,
    boundary_fraction: float = 0.075,
    mask_index: int = 0
):
    """Extract boundary ring from a segmentation job"""
    try:
        if job_id not in job_storage:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        job_data = job_storage[job_id]
        result = job_data.get('result')
        
        if not result:
            raise HTTPException(status_code=404, detail=f"No result found for job {job_id}")
        
        masks = result.get('masks')
        if masks is None or (isinstance(masks, (list, tuple)) and len(masks) == 0):
            raise HTTPException(status_code=400, detail=f"No masks found in job {job_id}")
        
        if mask_index >= len(masks):
            raise HTTPException(status_code=400, detail=f"Mask index {mask_index} out of range")
        
        raw_mask = masks[mask_index]
        
        from inference.postprocessor import MaskPostprocessor
        orig_size = result.get('orig_size')
        padded_size = result.get('padded_size')
        scale = result.get('scale', 1.0)
        
        mask_resized = MaskPostprocessor.resize_mask_to_original(
            raw_mask, scale, orig_size, padded_size
        )
        binary_mask = (mask_resized > 0.5).astype(np.uint8) * 255
        
        original_image = job_data.get('original_image')
        if original_image is None:
            h, w = binary_mask.shape[:2]
            original_image = np.ones((h, w, 3), dtype=np.uint8) * 255
            logger.warning(f"Original image not found for job {job_id}, using placeholder")
        
        if binary_mask.shape[:2] != original_image.shape[:2]:
            binary_mask = cv2.resize(binary_mask, (original_image.shape[1], original_image.shape[0]), interpolation=cv2.INTER_NEAREST)
        
        boundary_ring = mask_processing_service.extract_boundary_ring(
            original_image, binary_mask, boundary_fraction=boundary_fraction
        )
        
        return {
            "boundary_image_base64": image_to_base64(boundary_ring),
            "mask_base64": image_to_base64(binary_mask),
            "status": "completed"
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Boundary extraction from job error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Boundary extraction failed: {str(e)}")


@app.post("/api/v1/upload-to-streamlit")
async def upload_to_streamlit_base64(request: UploadToStreamlitRequest):
    """
    Upload image to Streamlit via base64 and automatically start processing
    
    This endpoint accepts a base64-encoded image and saves it to a shared directory 
    that Streamlit watches. When Streamlit detects a new image, it automatically 
    loads and processes it.
    
    Args:
        request: UploadToStreamlitRequest with image_base64, auto_process, and image_format
    
    Returns:
        Dictionary with status, file path, and processing instructions
    """
    try:
        import pathlib
        import json
        from datetime import datetime
        
        # Decode base64 image
        image = base64_to_image(request.image_base64)
        
        # Create shared directory for Streamlit to watch
        shared_dir = pathlib.Path(tempfile.gettempdir()) / "streamlit_uploads"
        shared_dir.mkdir(exist_ok=True)
        
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        
        # Determine file extension from format
        format_to_ext = {
            "png": ".png",
            "jpg": ".jpg",
            "jpeg": ".jpg",
            "bmp": ".bmp"
        }
        file_extension = format_to_ext.get(request.image_format.lower(), ".png")
        
        filename = f"upload_{timestamp}{file_extension}"
        file_path = shared_dir / filename
        
        # Save image file (convert BGR to RGB for PIL, then save)
        image_rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_image = Image.fromarray(image_rgb)
        pil_image.save(file_path, format=request.image_format.upper())
        
        # Create metadata file to signal Streamlit
        metadata = {
            "filename": filename,
            "file_path": str(file_path),
            "timestamp": timestamp,
            "auto_process": request.auto_process,
            "status": "pending"
        }
        metadata_path = shared_dir / f"{filename}.meta"
        with open(metadata_path, "w") as f:
            json.dump(metadata, f)
        
        logger.info(f"Image saved to {file_path} for Streamlit processing")
        
        return {
            "status": "success",
            "message": "Image uploaded successfully. Streamlit will automatically load and process it.",
            "file_path": str(file_path),
            "filename": filename,
            "auto_process": request.auto_process,
            "instructions": "The image has been saved and Streamlit will detect it on the next page refresh."
        }
    except Exception as e:
        logger.error(f"Upload to Streamlit error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


@app.post("/api/v1/upload-to-streamlit-file")
async def upload_to_streamlit_file(
    file: UploadFile = File(...),
    auto_process: bool = True
):
    """
    Upload image file to Streamlit and automatically start processing (legacy endpoint)
    
    This endpoint accepts a file upload and saves it to a shared directory that Streamlit watches.
    When Streamlit detects a new image, it automatically loads and processes it.
    
    Args:
        file: Image file to upload
        auto_process: If True, automatically trigger processing (default: True)
    
    Returns:
        Dictionary with status, file path, and processing instructions
    """
    try:
        import pathlib
        import json
        from datetime import datetime
        
        # Create shared directory for Streamlit to watch
        shared_dir = pathlib.Path(tempfile.gettempdir()) / "streamlit_uploads"
        shared_dir.mkdir(exist_ok=True)
        
        # Generate unique filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        file_extension = pathlib.Path(file.filename).suffix if file.filename else ".png"
        if not file_extension or file_extension not in [".jpg", ".jpeg", ".png", ".bmp"]:
            file_extension = ".png"
        
        filename = f"upload_{timestamp}{file_extension}"
        file_path = shared_dir / filename
        
        # Save image file
        contents = await file.read()
        with open(file_path, "wb") as f:
            f.write(contents)
        
        # Create metadata file to signal Streamlit
        metadata = {
            "filename": filename,
            "file_path": str(file_path),
            "timestamp": timestamp,
            "auto_process": auto_process,
            "status": "pending"
        }
        metadata_path = shared_dir / f"{filename}.meta"
        with open(metadata_path, "w") as f:
            json.dump(metadata, f)
        
        logger.info(f"Image saved to {file_path} for Streamlit processing")
        
        return {
            "status": "success",
            "message": "Image uploaded successfully. Streamlit will automatically load and process it.",
            "file_path": str(file_path),
            "filename": filename,
            "auto_process": auto_process,
            "instructions": "The image has been saved and Streamlit will detect it on the next page refresh."
        }
    except Exception as e:
        logger.error(f"Upload to Streamlit error: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
