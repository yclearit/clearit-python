# 🚀 Quick Start: Testing API Integration

## ✅ What's Ready

Your `app.py` is now fully integrated with the API! Here's what will work:

### ✅ **Will Work:**
1. **API Client Initialization** - Automatically connects to API on startup
2. **Auto-Update on Mask Edit** - When you edit mask, calls `process_mask()` API
3. **Color Analysis via API** - Uses `analyze_colors()` endpoint
4. **Health Check** - Shows connection status in sidebar
5. **Fallback to Local** - If API unavailable, uses local processing

### ⚠️ **Requirements:**
- API server must be running separately
- API must be accessible at `http://localhost:8000`

## 📋 Step-by-Step Testing

### Step 1: Start the API Server

Open a **separate terminal** and run:

```bash
cd c:\Users\devsp\Downloads\cursor\clearit-python
python -m api.main
```

You should see:
```
INFO:     Started server process [...]
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### Step 2: Start Streamlit App

Open **another terminal** and run:

```bash
cd c:\Users\devsp\Downloads\cursor\clearit-python
streamlit run app.py
```

### Step 3: Check Connection Status

When the app loads, check the **sidebar**:
- ✅ **"API Connected"** = Everything ready!
- ⚠️ **"API Not Connected"** = API server not running (will use local processing)

### Step 4: Test the Workflow

1. **Upload an image**
   - App will use local segmentation (existing code)

2. **Edit the mask** (add/remove regions)
   - Watch for: **"🔄 Updating boundary and color analysis..."**
   - Should see: **"✅ Boundary and color analysis updated automatically!"**
   - This means the API `process_mask()` endpoint was called successfully!

3. **Select skin profile** (optional)
   - Should trigger another auto-update

4. **Click colors to highlight**
   - Should work instantly (client-side)

## 🔍 Verification Checklist

### ✅ API Endpoints Available:
- [x] `GET /health` - Health check
- [x] `POST /api/v1/mask/process` - Process mask (boundary + colors)
- [x] `POST /api/v1/color/analyze` - Color analysis
- [x] `POST /api/v1/upload-and-segment` - Upload and segment

### ✅ API Client Methods:
- [x] `health_check()` - Check API status
- [x] `process_mask()` - Process edited mask
- [x] `analyze_colors()` - Analyze boundary colors

### ✅ App Integration:
- [x] API client initialized on startup
- [x] Auto-update on mask edit
- [x] Fallback to local processing
- [x] Error handling

## 🐛 Troubleshooting

### Problem: "API Not Connected" in sidebar

**Solution:**
1. Make sure API server is running: `python -m api.main`
2. Check API is accessible: Open `http://localhost:8000/health` in browser
3. Should return: `{"status": "healthy"}`

### Problem: Auto-update not working

**Check:**
1. Is `use_api_processing = True`? (Check sidebar or code)
2. Is mask actually changing? (Check console for hash changes)
3. Check browser console for API errors

### Problem: "Connection refused" errors

**Solution:**
1. API server not running - start it with `python -m api.main`
2. Wrong port - check API is on port 8000
3. Firewall blocking - check Windows firewall settings

### Problem: API works but colors not updating

**Check:**
1. API response includes `color_analysis` field
2. `pixel_map_tuples` is being stored correctly
3. Check browser console for errors

## 🎯 Expected Behavior

### With API Running:
1. Upload image → Local segmentation (existing)
2. Edit mask → **API call** → Auto-update boundary + colors
3. Select skin profile → **API call** → Reprocess colors
4. Click colors → **Client-side** (instant, no API call)

### Without API Running:
1. Upload image → Local segmentation
2. Edit mask → **Local processing** → Boundary + colors
3. Select skin profile → **Local processing** → Reprocess colors
4. Click colors → **Client-side** (instant)

## 📊 API Response Format

### `process_mask()` Response:
```json
{
  "boundary_image_base64": "...",
  "status": "completed",
  "color_analysis": {
    "colors": [...],
    "pixel_map": {...},
    "analysis_id": "..."
  }
}
```

### `analyze_colors()` Response:
```json
{
  "colors": [...],
  "pixel_map": {...},
  "analysis_id": "..."
}
```

## ✅ Success Indicators

You'll know it's working when:
1. ✅ Sidebar shows "API Connected"
2. ✅ Mask edit triggers spinner: "🔄 Updating boundary and color analysis..."
3. ✅ Success message: "✅ Boundary and color analysis updated automatically!"
4. ✅ Colors appear in the color list
5. ✅ Clicking colors highlights pixels instantly

---

**Ready to test!** Start the API server first, then run the Streamlit app. 🚀

