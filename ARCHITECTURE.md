# Modular Architecture Design

## Overview
This document outlines the architecture for breaking down the monolithic Streamlit app into a scalable, modular system with API-based communication.

## Key Design Principles

### 1. **Separation of Concerns**
- **UI Layer (Frontend)**: Handles all interactive features (canvas drawing, real-time highlighting)
- **API Layer (Backend)**: Handles heavy processing (segmentation, color analysis, mask processing)
- **WebSocket/SSE Layer**: Handles real-time bidirectional communication for interactive features

### 2. **Interactive Features Strategy**

#### Problem: Interactive features are difficult to API-ify
- Canvas drawing (add/remove strokes)
- Real-time pixel highlighting
- Color selection and visualization

#### Solution: Hybrid Architecture
- **Client-side**: Interactive features stay in the frontend (Streamlit or React/Vue)
- **Server-side APIs**: Heavy processing (ML inference, color analysis)
- **WebSocket/SSE**: Real-time updates and state synchronization

## Architecture Layers

```
┌─────────────────────────────────────────────────────────┐
│                    Frontend Layer                        │
│  (Streamlit UI / React/Vue for future migration)        │
│  - Canvas interactions (drawing, editing)               │
│  - Real-time pixel highlighting                         │
│  - User input handling                                  │
└─────────────────────────────────────────────────────────┘
                          ↕ WebSocket/SSE
┌─────────────────────────────────────────────────────────┐
│                  API Gateway Layer                       │
│  - Request routing                                       │
│  - Authentication                                        │
│  - Rate limiting                                         │
└─────────────────────────────────────────────────────────┘
                          ↕ HTTP REST APIs
┌─────────────────────────────────────────────────────────┐
│                  Service Layer                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ Segmentation │  │ Color Analysis│  │ Mask Process │  │
│  │   Service    │  │    Service    │  │   Service    │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                          ↕
┌─────────────────────────────────────────────────────────┐
│                  Data Layer                              │
│  - Image storage                                         │
│  - Cache (Redis)                                         │
│  - Session state                                         │
└─────────────────────────────────────────────────────────┘
```

## Module Breakdown

### 1. **Segmentation Service**
**Purpose**: Handle ML model inference and mask generation

**APIs**:
- `POST /api/v1/segmentation/infer` - Run segmentation on image
- `POST /api/v1/segmentation/roi` - Segment specific region
- `GET /api/v1/segmentation/status/{job_id}` - Check inference status

**Input**: Image (base64 or file upload)
**Output**: Mask data, detections, scores

### 2. **Color Analysis Service**
**Purpose**: Analyze boundary ring colors and classify pigments

**APIs**:
- `POST /api/v1/color/analyze` - Analyze boundary ring colors
- `POST /api/v1/color/classify-pixels` - Classify individual pixels
- `GET /api/v1/color/pixel-map/{analysis_id}` - Get pixel-to-color mapping

**Input**: Boundary ring image, skin profile (optional)
**Output**: Color distribution, pixel classifications, laser recommendations

### 3. **Mask Processing Service**
**Purpose**: Handle mask refinement, boundary extraction, post-processing

**APIs**:
- `POST /api/v1/mask/extract-boundary` - Extract boundary ring from mask
- `POST /api/v1/mask/refine` - Apply user edits to mask
- `POST /api/v1/mask/merge` - Merge multiple masks

**Input**: Mask data, edit operations
**Output**: Processed mask

### 4. **Interactive Features Service (WebSocket)**
**Purpose**: Real-time communication for interactive features

**WebSocket Events**:
- `pixel_highlight` - Send pixel coordinates to highlight
- `color_selected` - Notify when color is clicked
- `mask_edit` - Stream mask edit operations
- `analysis_progress` - Stream color analysis progress

## Pixel Highlighting Solution

### How It Works:

1. **Color Analysis Phase**:
   - User clicks "Perform Color Analysis"
   - Frontend sends boundary ring image to `/api/v1/color/analyze`
   - API returns:
     - Color distribution (list of colors with percentages)
     - Pixel classification map (pixel coordinates → color name)
   - Frontend stores pixel classification map in memory/session

2. **Highlighting Phase**:
   - User clicks on a color in the UI
   - Frontend looks up pixel coordinates from stored classification map
   - Frontend highlights pixels **client-side** (no API call needed)
   - Uses canvas overlay or image manipulation to show highlights

3. **Real-time Updates**:
   - If mask changes, frontend requests new analysis
   - WebSocket can stream progress updates during analysis

### Implementation Options:

**Option A: Client-side Highlighting (Recommended)**
- Pixel map stored in frontend after analysis
- Highlighting happens instantly (no API latency)
- Works well with Streamlit's session state

**Option B: Server-side Highlighting**
- Frontend sends color name to API
- API returns highlighted image
- More network overhead, but centralized logic

**Recommendation**: Use Option A for better UX and performance.

## API Communication Flow

### Example: Color Analysis with Highlighting

```
1. User clicks "Perform Color Analysis"
   Frontend → POST /api/v1/color/analyze
   {
     "boundary_image": "base64...",
     "skin_profile": {...}  // optional
   }

2. API processes and returns:
   {
     "analysis_id": "abc123",
     "colors": [
       {"color": "black", "percentage": 45.2, ...},
       {"color": "red", "percentage": 30.1, ...}
     ],
     "pixel_map": {
       "(100, 200)": "black",
       "(101, 200)": "black",
       "(150, 250)": "red",
       ...
     }
   }

3. Frontend stores pixel_map in session state

4. User clicks on "black" color
   Frontend → Looks up all pixels with color="black" from pixel_map
   Frontend → Highlights those pixels on canvas (client-side)

5. (Optional) Real-time updates via WebSocket
   WebSocket → "analysis_progress": {"progress": 0.75, "message": "Classifying pixels..."}
```

## Migration Strategy

### Phase 1: Extract Services (Current)
- Keep Streamlit UI
- Extract heavy processing to API services
- Use HTTP calls for segmentation and color analysis

### Phase 2: Add WebSocket Layer
- Add WebSocket server for real-time features
- Stream progress updates
- Handle interactive state synchronization

### Phase 3: Optional Frontend Migration
- Migrate to React/Vue for better interactivity
- Keep same API contracts
- Enhanced canvas and highlighting capabilities

## Benefits

1. **Scalability**: Each service can scale independently
2. **Maintainability**: Clear separation of concerns
3. **Testability**: Services can be tested independently
4. **Flexibility**: Easy to swap implementations (e.g., different ML models)
5. **Performance**: Heavy processing offloaded to backend, frontend stays responsive

## Interactive Features - Best Practices

### What Stays Client-Side:
- Canvas drawing (add/remove strokes)
- Pixel highlighting (after initial analysis)
- UI state management
- Real-time visual feedback

### What Goes to APIs:
- ML model inference
- Color analysis computation
- Mask post-processing
- Boundary extraction

### What Uses WebSocket/SSE:
- Progress updates during long operations
- Real-time collaboration (if needed)
- Live mask updates (optional)

## File Structure

```
clearit-python/
├── app.py                    # Streamlit UI (refactored)
├── services/
│   ├── __init__.py
│   ├── segmentation_service.py
│   ├── color_analysis_service.py
│   ├── mask_processing_service.py
│   └── websocket_service.py
├── api/
│   ├── __init__.py
│   ├── main.py              # FastAPI/Flask app
│   ├── routes/
│   │   ├── segmentation.py
│   │   ├── color_analysis.py
│   │   └── mask_processing.py
│   └── models/
│       └── schemas.py       # Pydantic models
├── core/
│   ├── config.py
│   └── exceptions.py
└── tests/
    ├── test_services.py
    └── test_api.py
```

