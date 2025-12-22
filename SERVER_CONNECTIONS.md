# Server Connections - Quick Reference

## Current Setup: Single API Server

```
┌─────────────────────────────────────────────────────────────┐
│                    YOUR COMPUTER                            │
│                                                              │
│  ┌──────────────────────┐         ┌──────────────────────┐  │
│  │  Streamlit App       │         │  FastAPI Server      │  │
│  │  (Port 8501)         │  HTTP   │  (Port 8000)         │  │
│  │                      │ ──────► │                      │  │
│  │  - Frontend UI       │         │  - API Endpoints     │  │
│  │  - User Interface    │         │  - Service Layer     │  │
│  │                      │         │                      │  │
│  │  Uses: APIClient     │         │  Contains:          │  │
│  │  Connects to:        │         │  - Segmentation      │  │
│  │  localhost:8000     │         │  - Color Analysis   │  │
│  └──────────────────────┘         │  - Mask Processing  │  │
│                                    └──────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Connection Details

### 1. Streamlit → API Server
- **Type**: HTTP Client → HTTP Server
- **Protocol**: HTTP (REST API)
- **URL**: `http://localhost:8000` (default)
- **Direction**: Streamlit sends requests, API responds
- **Connection**: Same machine (localhost)

### 2. API Server → Services
- **Type**: In-process Python modules
- **Not separate servers** - all run in same process
- **No network connection** - direct Python imports

## What's NOT Connected (Yet)

❌ **No separate service servers** - Services are in-process  
❌ **No database server** - Uses in-memory storage  
❌ **No Redis server** - Uses Python dictionaries  
❌ **No WebSocket server** - Code exists but not active  
❌ **No external APIs** - Everything is local  

## Network Ports

| Service | Port | Protocol | Status |
|---------|------|----------|--------|
| FastAPI Server | 8000 | HTTP | Active |
| Streamlit App | 8501 | HTTP | Active |
| Services | N/A | In-process | Active |

## How to Change Server URL

### In Streamlit App:
```python
from utils.api_client import APIClient
import os

# Option 1: Environment variable
api_url = os.getenv("API_BASE_URL", "http://localhost:8000")
client = APIClient(base_url=api_url)

# Option 2: Direct configuration
client = APIClient(base_url="http://192.168.1.100:8000")  # Different machine
```

### In API Server:
```python
# api/main.py
if __name__ == "__main__":
    # Change host/port here
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

## Testing Connections

### Check if API server is running:
```bash
curl http://localhost:8000/health
```

### Test from Python:
```python
from utils.api_client import APIClient

client = APIClient()
health = client.health_check()
print(health)  # Should show {"status": "healthy"}
```

## Summary

**Current Architecture**: 
- **1 HTTP Server** (FastAPI on port 8000)
- **1 HTTP Client** (Streamlit connecting to API)
- **0 External Servers** (everything is local/in-process)

**All services run in the same process** - they're not separate servers, just Python modules imported by the API server.

