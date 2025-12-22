# Server Architecture & Connections

## Current Architecture (Single Server)

Currently, the system uses a **monolithic API server** where all services run in the same process:

```
┌─────────────────────────────────────────────────┐
│         FastAPI Server (Port 8000)              │
│  ┌──────────────────────────────────────────┐   │
│  │  Segmentation Service (in-process)       │   │
│  │  Color Analysis Service (in-process)     │   │
│  │  Mask Processing Service (in-process)    │   │
│  └──────────────────────────────────────────┘   │
└─────────────────────────────────────────────────┘
                    ↕ HTTP
┌─────────────────────────────────────────────────┐
│         Streamlit App (Port 8501)               │
│  - Frontend UI                                   │
│  - API Client connects to localhost:8000         │
└─────────────────────────────────────────────────┘
```

## Server Connections

### 1. **Streamlit → API Server**
- **Connection Type**: HTTP REST API
- **Protocol**: HTTP/HTTPS
- **Default URL**: `http://localhost:8000`
- **Client**: `APIClient` in `utils/api_client.py`
- **Endpoints Used**:
  - `POST /api/v1/segmentation/infer`
  - `POST /api/v1/color/analyze`
  - `POST /api/v1/mask/extract-boundary`
  - `GET /api/v1/color/pixel-map/{analysis_id}`

### 2. **API Server → Services**
- **Connection Type**: In-process Python imports
- **Not separate servers** - all services run in the same process
- **Services**:
  - `SegmentationService` - Loads ML model
  - `ColorAnalysisService` - Processes colors
  - `MaskProcessingService` - Processes masks

### 3. **No External Servers Currently**
- ❌ No database server (uses in-memory storage)
- ❌ No Redis server (uses Python dicts)
- ❌ No separate service servers (all in one process)
- ❌ No WebSocket server (code exists but not integrated)

## Current Server Configuration

### API Server (FastAPI)
```python
# api/main.py
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

**Default**: `http://localhost:8000` or `http://0.0.0.0:8000`

### Streamlit App
```python
# utils/api_client.py
def __init__(self, base_url: str = "http://localhost:8000"):
    self.base_url = base_url
```

**Default**: Connects to `http://localhost:8000`

## How to Configure Server URLs

### Option 1: Environment Variables (Recommended)

**In Streamlit app (`app.py`):**
```python
import os
from utils.api_client import APIClient

# Get API URL from environment, fallback to localhost
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
st.session_state.api_client = APIClient(base_url=API_BASE_URL)
```

**Set environment variable:**
```bash
# Windows
set API_BASE_URL=http://192.168.1.100:8000

# Linux/Mac
export API_BASE_URL=http://192.168.1.100:8000
```

### Option 2: Configuration File

Create `config/api_config.py`:
```python
import os

API_CONFIG = {
    "base_url": os.getenv("API_BASE_URL", "http://localhost:8000"),
    "timeout": int(os.getenv("API_TIMEOUT", "30")),
    "retry_count": int(os.getenv("API_RETRY_COUNT", "3"))
}
```

### Option 3: Streamlit Config

In `.streamlit/config.toml`:
```toml
[api]
base_url = "http://localhost:8000"
```

## Distributed Architecture (Future)

If you want to split services into separate servers:

```
┌─────────────────────────────────────────────────┐
│         Streamlit App (Port 8501)               │
│  - Frontend UI                                   │
└─────────────────────────────────────────────────┘
                    ↕ HTTP
┌─────────────────────────────────────────────────┐
│         API Gateway (Port 8000)                 │
│  - Routes requests to services                  │
└─────────────────────────────────────────────────┘
        ↕ HTTP              ↕ HTTP          ↕ HTTP
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Segmentation │  │ Color        │  │ Mask         │
│   Service    │  │ Analysis     │  │ Processing   │
│  (Port 8001) │  │ Service      │  │ Service      │
│              │  │ (Port 8002)  │  │ (Port 8003)  │
└──────────────┘  └──────────────┘  └──────────────┘
        ↕                  ↕                  ↕
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│   Redis      │  │   Database   │  │   Model      │
│  (Port 6379) │  │  (Port 5432) │  │   Storage    │
└──────────────┘  └──────────────┘  └──────────────┘
```

## Adding External Server Connections

### 1. Add Redis for Job Storage

**Install Redis:**
```bash
pip install redis
```

**Update `api/main.py`:**
```python
import redis

# Connect to Redis server
redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST", "localhost"),
    port=int(os.getenv("REDIS_PORT", 6379)),
    db=0
)

# Replace in-memory storage
job_storage = redis_client  # Use Redis instead of dict
```

### 2. Add Database Connection

**Install database driver:**
```bash
pip install sqlalchemy psycopg2  # For PostgreSQL
```

**Create database service:**
```python
# services/database_service.py
from sqlalchemy import create_engine

engine = create_engine(
    f"postgresql://user:pass@localhost:5432/tattoo_db"
)
```

### 3. Separate Service Servers

**Create separate FastAPI apps for each service:**

`services/segmentation_server.py`:
```python
from fastapi import FastAPI
from services.segmentation_service import SegmentationService

app = FastAPI()
service = SegmentationService()

@app.post("/segment")
async def segment(request: SegmentationRequest):
    return service.run_inference(request.image)
```

**Run each service:**
```bash
# Terminal 1: Segmentation Service
uvicorn services.segmentation_server:app --port 8001

# Terminal 2: Color Analysis Service
uvicorn services.color_analysis_server:app --port 8002

# Terminal 3: API Gateway (routes to services)
uvicorn api.main:app --port 8000
```

## Network Configuration

### Local Development
- **API Server**: `http://localhost:8000`
- **Streamlit**: `http://localhost:8501`
- **Connection**: Same machine, loopback interface

### Same Network
- **API Server**: `http://192.168.1.100:8000` (server IP)
- **Streamlit**: `http://192.168.1.101:8501` (client IP)
- **Connection**: Local network, HTTP

### Production
- **API Server**: `https://api.yourdomain.com`
- **Streamlit**: `https://app.yourdomain.com`
- **Connection**: Internet, HTTPS with SSL/TLS

## Connection Testing

### Test API Server Connection
```python
from utils.api_client import APIClient

client = APIClient(base_url="http://localhost:8000")
health = client.health_check()
print(health)
```

### Test from Command Line
```bash
# Health check
curl http://localhost:8000/health

# Test segmentation (with image file)
curl -X POST http://localhost:8000/api/v1/segmentation/infer \
  -H "Content-Type: application/json" \
  -d '{"image_base64": "...", "image_format": "png"}'
```

## Current Status Summary

| Component | Type | Port | Connection |
|-----------|------|------|------------|
| FastAPI Server | HTTP Server | 8000 | Listens for requests |
| Streamlit App | HTTP Client | 8501 | Connects to API (8000) |
| Services | In-process | N/A | Python imports |
| Storage | In-memory | N/A | Python dicts |
| WebSocket | Not active | N/A | Code exists but unused |

## Troubleshooting Connections

### Issue: "Connection refused"
**Cause**: API server not running
**Solution**: Start API server: `python -m api.main`

### Issue: "Connection timeout"
**Cause**: Firewall blocking or wrong IP
**Solution**: Check firewall, verify IP address

### Issue: "CORS error"
**Cause**: API server not allowing frontend origin
**Solution**: Update CORS settings in `api/main.py`

### Issue: "Module not found"
**Cause**: Services not in Python path
**Solution**: Ensure services are importable from API server

## Next Steps

1. **Keep current architecture** (single server) - Simple, works well
2. **Add Redis** - For job storage and caching
3. **Add Database** - For persistent storage
4. **Split services** - If you need independent scaling
5. **Add Load Balancer** - For multiple API workers

The current architecture is **single-server** with in-process services. All connections are HTTP between Streamlit and the API server.

