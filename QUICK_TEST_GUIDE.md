# Quick Test Guide: See API Working with Images

## 🚀 Easiest Way: Upload and Segment in One Step!

### Step 1: Restart API Server (to get new endpoint)

Stop the current server (Ctrl+C) and restart:
```bash
python -m api.main
```

### Step 2: Open FastAPI Docs

Go to: **http://localhost:8000/docs**

### Step 3: Find the Easy Endpoint

Look for: **`POST /api/v1/upload-and-segment`**

This endpoint lets you:
- ✅ Upload image file directly (no base64 needed!)
- ✅ See segmentation results immediately
- ✅ Perfect for testing!

### Step 4: Test It!

1. **Click** on `POST /api/v1/upload-and-segment`
2. **Click** the **"Try it out"** button
3. **Click** **"Choose File"** button
4. **Select** your image file (jpg, png, etc.)
5. **Click** **"Execute"** button
6. **See results** in the response section below!

### What You'll See:

```json
{
  "job_id": "abc123...",
  "masks": [...],
  "detections": [...],
  "status": "completed",
  "image_info": {
    "format": "image/jpeg",
    "size": 123456
  }
}
```

## 📸 Alternative: Upload First, Then Use Base64

### Method 1: Upload Endpoint

1. Go to: **`POST /api/v1/upload`**
2. Click **"Try it out"**
3. Upload your image file
4. **Copy the `image_base64`** value from response
5. Use it in other endpoints!

### Method 2: Use Helper Script

```bash
# Convert image to base64
python test_api_with_image.py your_image.jpg

# Copy the base64 string
# Paste it into FastAPI docs endpoints
```

## 🎯 Complete Workflow Example

### Test Segmentation with Upload:

1. **Open**: http://localhost:8000/docs
2. **Find**: `POST /api/v1/upload-and-segment`
3. **Click**: "Try it out"
4. **Upload**: Your image file
5. **Click**: "Execute"
6. **See**: Segmentation results!

### Test Color Analysis:

1. **First**, get a boundary image (from segmentation results or upload)
2. **Go to**: `POST /api/v1/color/analyze`
3. **Click**: "Try it out"
4. **Paste**: Base64 string (from upload endpoint or helper script)
5. **Click**: "Execute"
6. **See**: Color analysis results!

## 💡 Pro Tips

### Tip 1: Use the Upload Endpoint First
- Easiest way to get base64 string
- No need to run helper scripts
- Works directly in browser

### Tip 2: Use Upload-and-Segment for Quick Tests
- One step instead of two
- See results immediately
- Perfect for testing

### Tip 3: View Response Images
If response contains base64 image:
1. Copy the base64 string
2. Create HTML: `<img src="data:image/png;base64,PASTE_HERE" />`
3. Open in browser

## 🔍 What You'll See in FastAPI Docs

When you click "Execute", you'll see:

1. **Request URL**: The endpoint being called
2. **Response Code**: 200 = success, 4xx/5xx = error
3. **Response Headers**: Content type, etc.
4. **Response Body**: Your results (masks, detections, etc.)

## ⚠️ Troubleshooting

### "File upload not working"
- Make sure you clicked "Try it out" first
- Check file size (very large files might timeout)
- Try a smaller image first

### "No response"
- Check API server is still running
- Look at terminal for error messages
- Try health check endpoint first

### "Response is too large"
- FastAPI docs might truncate very large responses
- Use curl or Python client for full response
- Check browser console for errors

## 📋 Quick Reference

| Endpoint | What It Does | Easiest For |
|----------|--------------|-------------|
| `POST /api/v1/upload-and-segment` | Upload + Segment | **Quick testing** ⭐ |
| `POST /api/v1/upload` | Upload image, get base64 | Getting base64 string |
| `POST /api/v1/segmentation/infer` | Run segmentation | Using base64 string |
| `POST /api/v1/color/analyze` | Analyze colors | Color analysis |
| `GET /health` | Health check | Testing connection |

## 🎬 Try It Now!

1. **Make sure API server is running** ✅
2. **Open**: http://localhost:8000/docs
3. **Find**: `POST /api/v1/upload-and-segment`
4. **Upload**: Any image file
5. **See**: Results in real-time! 🎉

That's it! You'll see the API working as you upload images!

