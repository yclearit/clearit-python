import cv2
import numpy as np
from fastapi import FastAPI, UploadFile, File
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorGridFSBucket
import asyncio
from typing import List, Dict

# MongoDB setup with Motor (async)
client = AsyncIOMotorClient("mongodb+srv://admin:BdF15ixbCGoQJUCH@dev.miwahj6.mongodb.net/")
db = client["tattoo_analyzer_db"]  # Database name
collection = db["color_results"]  # Collection for analysis results
fs = AsyncIOMotorGridFSBucket(db)  # Async GridFS instance for storing images

# INK_INFO dictionary with the provided color list
INK_INFO = {
    "Black-Amateur": {"532nm": "Very Good", "1064nm": "Excellent", "Preferred Wavelength": "1064nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Black-Professional": {"532nm": "Very Good", "1064nm": "Excellent", "Preferred Wavelength": "1064nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Blue/Black": {"532nm": "Very Good", "1064nm": "Excellent", "Preferred Wavelength": "1064nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Dark Blue": {"532nm": "Good", "1064nm": "Good", "Preferred Wavelength": "1064nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Dark Green": {"532nm": "Good", "1064nm": "Good", "Preferred Wavelength": "1064nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Brown": {"532nm": "Fair", "1064nm": "Fair", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Red": {"532nm": "Excellent", "1064nm": "Poor", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Purple": {"532nm": "Good", "1064nm": "Good", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Orange": {"532nm": "Good", "1064nm": "Good", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Tan": {"532nm": "Good", "1064nm": "Poor", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Yellow": {"532nm": "Poor", "1064nm": "Poor", "Preferred Wavelength": "532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Bright Green": {"532nm": "Poor", "1064nm": "Poor", "Preferred Wavelength": "1064/532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
    "Sky Blue": {"532nm": "Poor", "1064nm": "Poor", "Preferred Wavelength": "1064/532nm", "Spot Size": "1.5-4mm", "Energy": "400-1000mj", "Hertz Rate": "1-5 Hz"},
}

# Updated reference colors for duller, lighter tattoo inks on skin
REFERENCE_COLORS = {
    "Black-Amateur": {"rgb": (60, 60, 60), "hsv": (0, 0, 24)},
    "Black-Professional": {"rgb": (30, 30, 30), "hsv": (0, 0, 12)},
    "Blue/Black": {"rgb": (50, 60, 70), "hsv": (210, 29, 27)},
    "Dark Blue": {"rgb": (40, 70, 100), "hsv": (210, 60, 39)},
    "Dark Green": {"rgb": (40, 80, 60), "hsv": (150, 50, 31)},
    "Brown": {"rgb": (90, 60, 40), "hsv": (25, 56, 35)},
    "Red": {"rgb": (120, 40, 40), "hsv": (0, 67, 47)},
    "Purple": {"rgb": (80, 50, 100), "hsv": (140, 50, 39)},
    "Orange": {"rgb": (140, 80, 40), "hsv": (25, 71, 55)},
    "Tan": {"rgb": (150, 120, 90), "hsv": (30, 40, 59)},
    "Yellow": {"rgb": (140, 140, 60), "hsv": (60, 57, 55)},
    "Bright Green": {"rgb": (60, 100, 60), "hsv": (120, 40, 39)},
    "Sky Blue": {"rgb": (60, 120, 140), "hsv": (195, 57, 55)},
}

def classify_color(rgb):
    r, g, b = rgb
    
    hsv = cv2.cvtColor(np.uint8([[rgb]]), cv2.COLOR_RGB2HSV)[0][0]
    h, s, v = hsv.astype(float)
    
    if s < 15:
        if v < 20:
            return "Black-Professional"
        elif v < 40:
            return "Black-Amateur"
        elif v >= 40 and 20 <= h <= 40:
            return "Tan"
    
    if v < 50 and 180 <= h <= 240 and s >= 15:
        return "Blue/Black"
    
    if r > 80 and (h <= 20 or h >= 160) and s >= 20:
        if v < 50:
            return "Brown"
        else:
            return "Red"
    
    if r > 70 and g > 40 and b < 80 and 10 <= h <= 40 and 20 <= s <= 70:
        return "Brown"
    
    if r > 100 and g > 60 and b < 80 and 5 <= h <= 30 and s > 30:
        return "Orange"
    
    if r > 100 and g > 100 and b < 80 and 25 <= h <= 60 and s > 20:
        return "Yellow"
    
    if r > 60 and b > 60 and g < 80 and 130 <= h <= 170 and s > 20:
        return "Purple"
    
    if b > 60 and 100 <= h <= 140:
        if v < 80:
            return "Dark Blue"
        else:
            return "Sky Blue"
    
    if g > 60 and 35 <= h <= 100:
        if v > 80 or s > 50:
            return "Bright Green"
        else:
            return "Dark Green"
    
    min_dist = float('inf')
    closest_color = "Black-Amateur"
    for color_name, ref in REFERENCE_COLORS.items():
        ref_hsv = np.array(ref["hsv"], dtype=float)
        hue_weight = 0.5 if s > 15 else 0.1
        sat_weight = 0.3 if s > 15 else 0.4
        val_weight = 0.2 if s > 15 else 0.5
        dist = np.sqrt(
            (h - ref_hsv[0])**2 * hue_weight +
            (s - ref_hsv[1])**2 * sat_weight +
            (v - ref_hsv[2])**2 * val_weight
        )
        if dist < min_dist:
            min_dist = dist
            closest_color = color_name
    
    print(f"Fallback used: RGB={rgb}, HSV=({h},{s},{v}), Closest Color={closest_color}, Distance={min_dist}")
    return closest_color

def extract_colors_advanced(img_bgr, k=50, merge_thresh=60):
    img_lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB)
    pixels = img_lab.reshape((-1, 3)).astype(np.float32)

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 25, 1.0)
    _, labels, centers = cv2.kmeans(pixels, k, None, criteria, 10, cv2.KMEANS_PP_CENTERS)
    centers = np.uint8(centers)

    merged = []
    cluster_mapping = {}
    original_to_merged = {}
    
    for idx, c in enumerate(centers):
        if not merged:
            merged.append(c)
            cluster_mapping[0] = [idx]
            original_to_merged[idx] = 0
            continue
        
        dists = [np.linalg.norm(c.astype(float) - m.astype(float)) for m in merged]
        min_dist_idx = np.argmin(dists)
        
        if dists[min_dist_idx] <= merge_thresh:
            cluster_mapping[min_dist_idx].append(idx)
            original_to_merged[idx] = min_dist_idx
        else:
            new_idx = len(merged)
            merged.append(c)
            cluster_mapping[new_idx] = [idx]
            original_to_merged[idx] = new_idx

    remapped_labels = np.array([original_to_merged[label] for label in labels.flatten()])
    
    merged_centers = np.array(merged)
    colors_bgr = cv2.cvtColor(merged_centers.reshape(1, -1, 3), cv2.COLOR_LAB2BGR).reshape(-1, 3)
    
    for i, color in enumerate(colors_bgr):
        rgb = cv2.cvtColor(np.uint8([[color]]), cv2.COLOR_BGR2RGB)[0][0]
        hex_color = "#%02x%02x%02x" % tuple(rgb)
        print(f"Merged Color {i}: BGR={color}, RGB={rgb}, Hex={hex_color}, Clusters={cluster_mapping[i]}")
    
    return np.uint8(colors_bgr), remapped_labels, cluster_mapping

async def save_to_mongodb(result, image_id):
    result["image_id"] = str(image_id)
    try:
        await collection.insert_one(result)
        print(f"Inserted document: {result['name']} ({result['hex']}) with image_id {image_id}")
    except Exception as e:
        print(f"Failed to insert document: {e}")

async def process_image(img_bgr: np.ndarray, image_id: str, merge_thresh: int = 60) -> List[Dict]:
    colors_bgr, labels, cluster_mapping = extract_colors_advanced(img_bgr, k=50, merge_thresh=merge_thresh)
    
    results = []
    for i, color_bgr in enumerate(colors_bgr):
        rgb = tuple(cv2.cvtColor(np.uint8([[color_bgr]]), cv2.COLOR_BGR2RGB)[0][0].tolist())
        hex_color = "#%02x%02x%02x" % rgb
        color_name = classify_color(rgb)
        info = INK_INFO.get(color_name, {})
        num_merged = len(cluster_mapping.get(i, []))
        
        result = {
            "index": i,
            "hex": hex_color.upper(),
            "rgb": rgb,
            "name": color_name,
            "num_shades": num_merged,
            "info": info
        }
        results.append(result)
        asyncio.create_task(save_to_mongodb(result, image_id))
    
    print("Results before return:", results)
    results.sort(key=lambda x: x["num_shades"], reverse=True)
    return results

app = FastAPI(
    title="Tattoo Ink Analyzer API",
    description="Backend API for processing tattoo images and analyzing ink colors.",
    version="1.0.0"
)

@app.post("/analyze")
async def analyze_image(
    file: UploadFile = File(..., description="The image file to analyze (JPG, PNG, etc.)"),
    merge_thresh: int = 60
):
    if merge_thresh < 5 or merge_thresh > 100:
        merge_thresh = 60
    
    contents = await file.read()
    nparr = np.frombuffer(contents, np.uint8)
    img_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if img_bgr is None:
        raise ValueError("Invalid image file.")
    
    # Store the image in GridFS asynchronously
    stream = fs.open_upload_stream(file.filename, chunk_size_bytes=255 * 1024)
    await stream.write(contents)
    await stream.close()
    image_id = stream._id  # Retrieve the generated image_id after closing
    print(f"Stored image with ID: {image_id}")
    
    results = await process_image(img_bgr, str(image_id), merge_thresh)
    
    return {"results": results}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)