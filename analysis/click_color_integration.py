# analysis/click_color_integration.py
"""
Integration of click_color.py features into the Streamlit app
Contains laser database, color classification, and analysis functions
"""

import math
import numpy as np
from PIL import Image
import cv2

# ---------------------------
# Enhanced Laser database with shades
# ---------------------------
LASER_DATABASE = {
    "black_dense": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "2-4mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "6-7mm", "fluence": "High (5-8 J/cm²)",
        "notes": "Dense black ink - deepest penetration needed, safest for all skin types"
    },
    "black_medium": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "2-4mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "5-6mm", "fluence": "Medium (4-6 J/cm²)",
        "notes": "Medium density black - standard treatment parameters"
    },
    "black_light": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "1.5-3mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Excellent"},
        "spotSize": "4-5mm", "fluence": "Low-Medium (3-5 J/cm²)",
        "notes": "Light grey/faded black - lower energy to avoid over-treatment, Alexandrite very effective"
    },
    "blue_intense": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "2-4mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "5-6mm", "fluence": "Medium-High (4-7 J/cm²)",
        "notes": "Deep blue - clears similarly to black, especially with picosecond lasers"
    },
    "blue_medium": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "2-4mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "5-6mm", "fluence": "Medium (3-6 J/cm²)",
        "notes": "Medium blue - standard blue ink treatment"
    },
    "blue_light": {
        "primary": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Medium (3-5 J/cm²)",
        "notes": "Light blue - shallow pigment, often resistant, needs careful energy control"
    },
    "green_intense": {
        "primary": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 650, "type": "Dye/Diode", "depth": "1.0-1.5mm", "effectiveness": "Good"},
        "spotSize": "4-5mm", "fluence": "High (5-8 J/cm²)",
        "notes": "Deep green - one of hardest colors; multi-wavelength approach may be needed"
    },
    "green_medium": {
        "primary": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 650, "type": "Dye/Diode", "depth": "1.0-1.5mm", "effectiveness": "Moderate"},
        "spotSize": "4-5mm", "fluence": "Medium (4-6 J/cm²)",
        "notes": "Medium green - standard green treatment"
    },
    "green_light": {
        "primary": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Moderate"},
        "alternate": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "spotSize": "3-4mm", "fluence": "Low-Medium (3-5 J/cm²)",
        "notes": "Light green - may require multiple sessions"
    },
    "teal_intense": {
        "primary": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 650, "type": "Dye/Diode", "depth": "1.0-1.5mm", "effectiveness": "Moderate"},
        "spotSize": "4-5mm", "fluence": "Medium-High (4-7 J/cm²)",
        "notes": "Deep teal - mix of blue and green; multi-wavelength approach recommended"
    },
    "teal_medium": {
        "primary": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "spotSize": "4-5mm", "fluence": "Medium (3-5 J/cm²)",
        "notes": "Medium teal - standard teal treatment"
    },
    "teal_light": {
        "primary": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "alternate": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "spotSize": "3-4mm", "fluence": "Low-Medium (2-4 J/cm²)",
        "notes": "Light teal - may respond better to dye lasers"
    },
    "red_intense": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "spotSize": "3-4mm", "fluence": "Medium (2.5-4 J/cm²)",
        "notes": "Deep red - very responsive but higher risk of hypopigmentation on darker skin"
    },
    "red_medium": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "spotSize": "3-4mm", "fluence": "Medium (2-3.5 J/cm²)",
        "notes": "Medium red - standard red treatment"
    },
    "red_light": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Low (1.5-2.5 J/cm²)",
        "notes": "Light red/pink - lower energy to prevent skin damage"
    },
    "orange_intense": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "spotSize": "3-4mm", "fluence": "Medium (2.5-4 J/cm²)",
        "notes": "Deep orange - clears quickly but can darken if mixed with iron-based inks"
    },
    "orange_medium": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Excellent"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "spotSize": "3-4mm", "fluence": "Medium (2-3.5 J/cm²)",
        "notes": "Medium orange - standard orange treatment"
    },
    "orange_light": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Low (1.5-2.5 J/cm²)",
        "notes": "Light orange/peach - lower energy recommended"
    },
    "yellow_intense": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "High (4-6 J/cm²)",
        "notes": "Deep yellow - most resistant pigment; needs higher pulse energy or picosecond mode"
    },
    "yellow_medium": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Medium (3-5 J/cm²)",
        "notes": "Medium yellow - challenging pigment requiring multiple sessions"
    },
    "yellow_light": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "alternate": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Poor"},
        "spotSize": "3-4mm", "fluence": "Low (2-4 J/cm²)",
        "notes": "Light yellow - very difficult to remove, may require specialized approaches"
    },
    "purple_intense": {
        "primary": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Medium (3-5 J/cm²)",
        "notes": "Deep purple - multi-spectral; moderate difficulty"
    },
    "purple_medium": {
        "primary": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Moderate"},
        "spotSize": "3-4mm", "fluence": "Medium (2.5-4 J/cm²)",
        "notes": "Medium purple - standard purple treatment"
    },
    "purple_light": {
        "primary": {"wavelength": 585, "type": "Dye", "depth": "~1.0mm", "effectiveness": "Moderate"},
        "alternate": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "spotSize": "3-4mm", "fluence": "Low (2-3 J/cm²)",
        "notes": "Light purple/lavender - may require multiple treatments"
    },
    "brown_intense": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Moderate"},
        "alternate": {"wavelength": 1064, "type": "Nd:YAG (low fluence)", "depth": "2-4mm", "effectiveness": "Limited"},
        "spotSize": "4-5mm", "fluence": "Low-Medium (2-4 J/cm²)",
        "notes": "Dark brown - risk of paradoxical darkening due to ferric oxide reduction"
    },
    "brown_medium": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Moderate"},
        "alternate": {"wavelength": 1064, "type": "Nd:YAG (low fluence)", "depth": "2-4mm", "effectiveness": "Limited"},
        "spotSize": "4-5mm", "fluence": "Low (1.5-3 J/cm²)",
        "notes": "Medium brown - proceed with caution due to darkening risk"
    },
    "brown_light": {
        "primary": {"wavelength": 532, "type": "Nd:YAG (doubled)", "depth": "0.8-1.2mm", "effectiveness": "Limited"},
        "alternate": {"wavelength": 1064, "type": "Nd:YAG (low fluence)", "depth": "2-4mm", "effectiveness": "Poor"},
        "spotSize": "4-5mm", "fluence": "Low (1-2 J/cm²)",
        "notes": "Light brown/tan - high risk of darkening, test patch recommended"
    },
    "gray_light": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "1.5-3mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "4-5mm", "fluence": "Low-Medium (3-5 J/cm²)",
        "notes": "Light gray - treat similarly to faded black ink"
    },
    "gray_medium": {
        "primary": {"wavelength": 1064, "type": "Nd:YAG", "depth": "1.5-3mm", "effectiveness": "Good"},
        "alternate": {"wavelength": 755, "type": "Alexandrite", "depth": "1.5-2.5mm", "effectiveness": "Good"},
        "spotSize": "4-5mm", "fluence": "Medium (4-6 J/cm²)",
        "notes": "Medium gray - standard gray ink treatment"
    }
}

COLOR_DISPLAY_MAP = {
    "black_dense": "#000000",
    "black_medium": "#404040",
    "black_light": "#808080",
    "blue_intense": "#000080",
    "blue_medium": "#0000CD",
    "blue_light": "#87CEEB",
    "green_intense": "#006400",
    "green_medium": "#228B22",
    "green_light": "#32CD32",
    "teal_intense": "#008080",
    "teal_medium": "#20B2AA",
    "teal_light": "#48D1CC",
    "red_intense": "#8B0000",
    "red_medium": "#DC143C",
    "red_light": "#FF6B6B",
    "orange_intense": "#FF4500",
    "orange_medium": "#FF8C00",
    "orange_light": "#FFA500",
    "yellow_intense": "#FFD700",
    "yellow_medium": "#FFEC8B",
    "yellow_light": "#FFFACD",
    "purple_intense": "#4B0082",
    "purple_medium": "#8B008B",
    "purple_light": "#9370DB",
    "brown_intense": "#654321",
    "brown_medium": "#8B4513",
    "brown_light": "#A0522D",
    "gray_light": "#C0C0C0",
    "gray_medium": "#808080"
}

# ---------------------------
# Color conversion & classification logic
# ---------------------------
def rgb_to_hsv(r, g, b):
    r_f = r / 255.0
    g_f = g / 255.0
    b_f = b / 255.0
    mx = max(r_f, g_f, b_f)
    mn = min(r_f, g_f, b_f)
    d = mx - mn

    if d == 0:
        h = 0.0
    elif mx == r_f:
        h = ((g_f - b_f) / d) % 6
        h = h * 60.0
    elif mx == g_f:
        h = ((b_f - r_f) / d + 2.0) * 60.0
    else:
        h = ((r_f - g_f) / d + 4.0) * 60.0

    s = 0.0 if mx == 0 else (d / mx) * 100.0
    v = mx * 100.0
    h = h % 360.0
    return (h, s, v)

def hue_distance(a, b):
    """Shortest distance between two hues (degrees)"""
    d = abs(a - b) % 360
    if d > 180:
        d = 360 - d
    return d

def color_distance(r1, g1, b1, r2, g2, b2):
    """Calculate Euclidean distance between two RGB colors"""
    return math.sqrt((r1 - r2)**2 + (g1 - g2)**2 + (b1 - b2)**2)

def find_closest_color(r, g, b):
    """Find the closest color from our database for unrecognized colors"""
    min_distance = float('inf')
    closest_color = "other"
    
    reference_colors = {
        "black_dense": (0, 0, 0),
        "black_medium": (64, 64, 64),
        "black_light": (128, 128, 128),
        "blue_intense": (0, 0, 128),
        "blue_medium": (0, 0, 205),
        "blue_light": (135, 206, 235),
        "green_intense": (0, 100, 0),
        "green_medium": (34, 139, 34),
        "green_light": (50, 205, 50),
        "teal_intense": (0, 128, 128),
        "teal_medium": (32, 178, 170),
        "teal_light": (72, 209, 204),
        "red_intense": (139, 0, 0),
        "red_medium": (220, 20, 60),
        "red_light": (255, 107, 107),
        "orange_intense": (255, 69, 0),
        "orange_medium": (255, 140, 0),
        "orange_light": (255, 165, 0),
        "yellow_intense": (255, 215, 0),
        "yellow_medium": (255, 236, 139),
        "yellow_light": (255, 250, 205),
        "purple_intense": (75, 0, 130),
        "purple_medium": (139, 0, 139),
        "purple_light": (147, 112, 219),
        "brown_intense": (101, 67, 33),
        "brown_medium": (139, 69, 19),
        "brown_light": (160, 82, 45),
        "gray_light": (192, 192, 192),
        "gray_medium": (128, 128, 128)
    }
    
    for color_name, (ref_r, ref_g, ref_b) in reference_colors.items():
        dist = color_distance(r, g, b, ref_r, ref_g, ref_b)
        if dist < min_distance:
            min_distance = dist
            closest_color = color_name
    
    return closest_color

def is_skin_dynamic(r, g, b, skin_profile):
    """Return True if pixel matches user-defined skin_profile (if provided)."""
    if not skin_profile:
        return False
    # RGB distance
    sr, sg, sb = skin_profile["mean_rgb"]
    rt = skin_profile["tol_rgb"][0]
    gt = skin_profile["tol_rgb"][1]
    bt = skin_profile["tol_rgb"][2]
    if abs(int(r) - int(sr)) > rt or abs(int(g) - int(sg)) > gt or abs(int(b) - int(sb)) > bt:
        return False
    # HSV distance
    h, s, v = rgb_to_hsv(r, g, b)
    sh, ss, sv = skin_profile["mean_hsv"]
    ht, st, vt = skin_profile["tol_hsv"]
    if hue_distance(h, sh) > ht:
        return False
    if abs(s - ss) > st or abs(v - sv) > vt:
        return False
    return True

def is_skin_tone_generic(r, g, b):
    """Original heuristic — keep as fallback when no skin_profile is provided."""
    h, s, v = rgb_to_hsv(r, g, b)
    skin_hue = 0 <= h <= 50
    skin_sat = 10 <= s <= 60
    skin_val = 40 <= v <= 95
    rgb_pattern = (r > g) and (g > b)
    return skin_hue and skin_sat and skin_val and rgb_pattern

def classify_color(r, g, b, skin_profile=None):
    """
    Classify a pixel into exactly one color category with STRICT NO OVERLAP.
    Uses if-elif-else structure to ensure each pixel gets exactly ONE classification.
    Conditions are mutually exclusive and checked in priority order.
    """
    # === STEP 1: Check for skin (highest priority) ===
    if skin_profile and is_skin_dynamic(r, g, b, skin_profile):
        return "skin"
    elif not skin_profile and is_skin_tone_generic(r, g, b):
        return "skin"

    h, s, v = rgb_to_hsv(r, g, b)

    # === STEP 2: WHITE (very specific - must be very bright and desaturated) ===
    if v > 92 and s < 8:
        return "white"

    # === STEP 3: VERY LIGHT GRAY (light but not white) ===
    elif v > 85 and s < 15:
        return "gray_light"

    # === STEP 4: Low saturation = grayscale/black (s < 40) ===
    elif s < 40:
        if v < 25:
            return "black_dense"
        elif v < 40:
            return "black_medium"
        elif v < 55:
            return "black_light"
        elif v < 70:
            return "gray_medium"
        else:
            return "gray_light"

    # === STEP 5: Now we have s >= 40, check colored categories by hue ===
    # Use strict if-elif to ensure no overlap
    
    # RED range: 330-360 and 0-15 degrees (wraps around)
    elif ((330 <= h <= 360) or (0 <= h <= 15)) and s >= 40:
        if v < 60:
            return "red_intense"
        elif v < 80:
            return "red_medium"
        else:
            return "red_light"
    
    # ORANGE range: 15-30 degrees (exclusive of red)
    elif 15 < h <= 30 and s >= 40:
        if v < 60:
            return "orange_intense"
        elif v < 80:
            return "orange_medium"
        else:
            return "orange_light"
    
    # YELLOW range: 30-80 degrees (exclusive of orange, needs high sat and brightness)
    elif 30 < h <= 80 and s > 45 and v > 60:
        if v < 70:
            return "yellow_intense"
        elif v < 85:
            return "yellow_medium"
        else:
            return "yellow_light"
    
    # BROWN range: 10-50 degrees, moderate saturation, darker (only if not yellow/orange/red)
    # This catches browns that didn't match red/orange/yellow due to saturation/value constraints
    elif 10 <= h <= 50 and 40 <= s <= 70 and v <= 60:
        if v < 40:
            return "brown_intense"
        elif v < 65:
            return "brown_medium"
        else:
            return "brown_light"

    # GREEN range: 80-160 degrees (exclusive boundaries)
    elif 80 < h <= 160 and s >= 40:
        if v < 40:
            return "green_intense"
        elif v < 70:
            return "green_medium"
        else:
            return "green_light"

    # TEAL range: 160-190 degrees (exclusive boundaries)
    elif 160 < h <= 190 and s >= 40:
        if v < 40:
            return "teal_intense"
        elif v < 70:
            return "teal_medium"
        else:
            return "teal_light"

    # BLUE range: 190-260 degrees (exclusive boundaries)
    elif 190 < h <= 260 and s >= 40:
        if v < 40:
            return "blue_intense"
        elif v < 70:
            return "blue_medium"
        else:
            return "blue_light"

    # PURPLE range: 260-330 degrees (exclusive boundaries, doesn't overlap with red)
    elif 260 < h < 330 and s >= 40:
        if v < 40:
            return "purple_intense"
        elif v < 70:
            return "purple_medium"
        else:
            return "purple_light"

    # === FALLBACK: High saturation but no hue match (shouldn't happen, but ensure coverage) ===
    elif s >= 40:
        if v < 30:
            return "black_dense"
        elif v < 45:
            return "black_medium"
        elif v < 60:
            return "black_light"
        elif v < 75:
            return "gray_medium"
        else:
            return "gray_light"

    # === FINAL FALLBACK: Should never reach here, but ensures every pixel gets classified ===
    else:
        if v < 30:
            return "black_dense"
        elif v < 45:
            return "black_medium"
        elif v < 60:
            return "black_light"
        elif v < 75:
            return "gray_medium"
        else:
            return "gray_light"

# ---------------------------
# Enhanced analysis function that stores pixel data
# ---------------------------
def analyze_image_pil_with_pixels(pil_image, sampling_rate=1, skin_profile=None, progress_callback=None):
    """
    Analyze PIL image and return both distribution results and pixel classifications.
    sampling_rate: 1 = analyze every pixel (for accurate highlighting)
    Returns: (distribution_list, pixel_classifications_dict)
    
    ENSURE: Each pixel is classified to exactly ONE color category with NO OVERLAP.
    
    Args:
        pil_image: PIL Image to analyze
        sampling_rate: Sampling rate - use adaptive sampling for large images
        skin_profile: Optional skin profile for classification
        progress_callback: Optional function(progress, message) for progress updates
    """
    img = pil_image.convert("RGBA")
    arr = np.array(img)  # shape (H, W, 4)
    h, w, _ = arr.shape
    
    if progress_callback:
        try:
            progress_callback(0.1, f"🔄 Processing image ({w}x{h} pixels)...")
        except:
            pass  # Ignore callback errors
    
    counts = {}
    pixel_classifications = {}
    
    # Optimize: Extract all valid pixels at once using numpy
    # Get alpha channel to find valid pixels
    alpha = arr[:, :, 3]
    valid_mask = alpha >= 128  # Valid pixels (not transparent)
    
    if progress_callback:
        try:
            valid_count = np.sum(valid_mask)
            progress_callback(0.2, f"🔄 Found {valid_count:,} valid pixels to analyze...")
        except:
            pass
    
    # Adaptive sampling: For very large images, sample pixels instead of processing all
    # This dramatically speeds up processing on slower systems
    total_valid = np.sum(valid_mask)
    max_pixels_to_process = 500000  # Process max 500K pixels for reasonable speed
    
    if total_valid > max_pixels_to_process:
        # Sample pixels uniformly
        sampling_rate_adaptive = max(1, total_valid // max_pixels_to_process)
        if progress_callback:
            try:
                progress_callback(0.25, f"🔄 Large image detected. Sampling 1 in {sampling_rate_adaptive} pixels for faster analysis...")
            except:
                pass
    else:
        sampling_rate_adaptive = 1
    
    # Extract RGB values for valid pixels only
    valid_pixels = arr[valid_mask, :3]  # Shape: (N, 3) where N = number of valid pixels
    valid_coords = np.column_stack(np.where(valid_mask))  # Shape: (N, 2) - (y, x) coordinates
    
    # Apply sampling if needed
    if sampling_rate_adaptive > 1:
        indices = np.arange(0, len(valid_pixels), sampling_rate_adaptive)
        valid_pixels = valid_pixels[indices]
        valid_coords = valid_coords[indices]
    
    if progress_callback:
        try:
            progress_callback(0.3, f"🔄 Classifying {len(valid_pixels):,} pixels...")
        except:
            pass
    
    # Process pixels in batches for progress updates
    batch_size = max(5000, len(valid_pixels) // 20)  # Larger batches, at least 20 progress updates
    total_pixels = len(valid_pixels)
    
    for batch_start in range(0, total_pixels, batch_size):
        batch_end = min(batch_start + batch_size, total_pixels)
        batch_pixels = valid_pixels[batch_start:batch_end]
        batch_coords = valid_coords[batch_start:batch_end]
        
        # Process batch - vectorize where possible
        for idx, (r, g, b) in enumerate(batch_pixels):
            y, x = batch_coords[idx]

            # NOTE:
            # We intentionally do NOT skip pure (0,0,0) pixels here.
            # True tattoo ink can legitimately be pure/near-pure black.
            # Background exclusion should be done via the alpha channel (transparent outside ROI),
            # which is how both boundary-ring and mask-based analyzers should gate "valid" pixels.
            
            # Classify pixel - this function uses if-elif-else to ensure exactly one result
            cls = classify_color(int(r), int(g), int(b), skin_profile=skin_profile)
            
            # Store pixel classification - each pixel appears exactly once in this dict
            pixel_classifications[(x, y)] = cls
            
            # Count for distribution (skip skin/white/other)
            if cls in ("white", "other", "skin"):
                continue
            counts[cls] = counts.get(cls, 0) + 1
        
        # Update progress more frequently for large images
        if progress_callback:
            try:
                progress = 0.3 + 0.5 * (batch_end / total_pixels)  # 30-80% for classification
                if batch_end % (batch_size * 2) == 0 or batch_end == total_pixels:
                    progress_callback(progress, f"🔄 Classified {batch_end:,}/{total_pixels:,} pixels...")
            except:
                pass
    
    if progress_callback:
        try:
            progress_callback(0.8, "🔄 Processing results...")
        except:
            pass
    
    # === ENFORCE NO OVERLAP: Verify and fix any pixel that appears in multiple categories ===
    # Build reverse mapping: color -> set of pixels
    color_to_pixels = {}
    for (x, y), color in pixel_classifications.items():
        if color not in color_to_pixels:
            color_to_pixels[color] = set()
        color_to_pixels[color].add((x, y))
    
    # Check for overlaps and resolve them by keeping the first classification
    all_pixels_seen = {}
    overlapping_pixels = []
    
    for (x, y), color in pixel_classifications.items():
        if (x, y) in all_pixels_seen:
            # This pixel was already classified - this should never happen with if-elif
            overlapping_pixels.append(((x, y), all_pixels_seen[(x, y)], color))
            # Remove from current color's set
            if color in color_to_pixels:
                color_to_pixels[color].discard((x, y))
            # Keep the first classification
            continue
        all_pixels_seen[(x, y)] = color
    
    # If overlaps were found, rebuild pixel_classifications and counts
    if overlapping_pixels:
        print(f"WARNING: Found {len(overlapping_pixels)} overlapping pixels - removing duplicates")
        # Rebuild pixel_classifications with only unique pixels
        pixel_classifications = all_pixels_seen.copy()
        # Rebuild counts
        counts = {}
        for (x, y), color in pixel_classifications.items():
            if color in ("white", "other", "skin"):
                continue
            counts[color] = counts.get(color, 0) + 1
    
    # === MERGE SIMILAR SHADES: Group shades of the same base color together ===
    # This prevents overlapping colors (e.g., black_dense, black_medium, black_light -> black)
    def get_base_color(color_name):
        """Extract base color name from shade (e.g., 'black_dense' -> 'black')"""
        if '_' in color_name:
            return color_name.split('_')[0]
        return color_name
    
    # Group colors by base color
    base_color_groups = {}
    for color, count in counts.items():
        base = get_base_color(color)
        if base not in base_color_groups:
            base_color_groups[base] = []
        base_color_groups[base].append((color, count))
    
    # Merge shades: keep the shade with the most pixels, merge others into it
    merged_counts = {}
    color_mapping = {}  # Maps old color names to merged color names
    
    for base, shades in base_color_groups.items():
        if len(shades) == 1:
            # Only one shade, keep as is
            color_name, count = shades[0]
            merged_counts[color_name] = count
            color_mapping[color_name] = color_name
        else:
            # Multiple shades - merge into the one with most pixels
            shades_sorted = sorted(shades, key=lambda x: x[1], reverse=True)
            dominant_color, dominant_count = shades_sorted[0]
            
            # Sum all counts for this base color
            total_count = sum(count for _, count in shades)
            merged_counts[dominant_color] = total_count
            
            # Map all shades to the dominant one
            for shade_color, _ in shades:
                color_mapping[shade_color] = dominant_color
    
    # Update pixel_classifications to use merged color names
    merged_pixel_classifications = {}
    for (x, y), color in pixel_classifications.items():
        if color in ("white", "other", "skin"):
            merged_pixel_classifications[(x, y)] = color
        else:
            # Map to merged color
            merged_color = color_mapping.get(color, color)
            merged_pixel_classifications[(x, y)] = merged_color
    
    # Recalculate percentages based on merged counts
    total = sum(merged_counts.values()) or 1
    distribution = []
    for color, count in sorted(merged_counts.items(), key=lambda kv: kv[1], reverse=True):
        percentage = (count / total) * 100.0
        laser = LASER_DATABASE.get(color, None)
        distribution.append({
            "color": color,
            "count": int(count),
            "percentage": percentage,
            "laser": laser
        })
    
    # Final verification: ensure sum of all pixel counts matches total pixels analyzed
    total_classified_pixels = len([p for p, c in merged_pixel_classifications.items() if c not in ("white", "other", "skin")])
    total_in_distribution = sum(item['count'] for item in distribution)
    
    if total_classified_pixels != total_in_distribution:
        print(f"WARNING: Pixel count mismatch - classified: {total_classified_pixels}, in distribution: {total_in_distribution}")
    
    if progress_callback:
        try:
            progress_callback(1.0, f"✅ Analysis complete! Found {len(distribution)} color(s).")
        except:
            pass
    
    return distribution, merged_pixel_classifications

def analyze_boundary_ring_numpy(boundary_ring_bgr, skin_profile=None, progress_callback=None):
    """
    Analyze boundary ring image (numpy array in BGR format) using click_color logic.
    Returns same format as analyze_image_pil_with_pixels
    
    Args:
        boundary_ring_bgr: Boundary ring image in BGR format
        skin_profile: Optional skin profile for classification
        progress_callback: Optional function(progress, message) for progress updates
    """
    # Convert BGR to RGB
    rgb_image = cv2.cvtColor(boundary_ring_bgr, cv2.COLOR_BGR2RGB)

    # Boundary rings are typically rendered on a black background. Exclude background via alpha,
    # instead of relying on brittle "skip pure black" heuristics (which would break true black ink).
    #
    # Heuristic: any pixel with at least one channel > 10 counts as "ink" for boundary extraction.
    not_background = np.any(rgb_image > 10, axis=-1)

    h, w = rgb_image.shape[:2]
    rgba_image = np.zeros((h, w, 4), dtype=np.uint8)
    rgba_image[:, :, :3] = rgb_image
    rgba_image[:, :, 3] = np.where(not_background, 255, 0).astype(np.uint8)

    # Convert to PIL for compatibility (RGBA so analyze_image_pil_with_pixels can use alpha gating)
    pil_image = Image.fromarray(rgba_image)

    # Use the same analysis function
    return analyze_image_pil_with_pixels(
        pil_image,
        sampling_rate=1,
        skin_profile=skin_profile,
        progress_callback=progress_callback
    )

def analyze_masked_region_numpy(image_bgr, binary_mask, skin_profile=None, progress_callback=None):
    """
    Analyze only pixels inside the mask (tattoo area) from the image.
    
    Args:
        image_bgr: Original image in BGR format (numpy array)
        binary_mask: Binary mask (0 or 255) indicating tattoo region (numpy array, shape: H, W)
        skin_profile: Optional skin profile for better classification
    
    Returns:
        (distribution_list, pixel_classifications_dict) - same format as analyze_image_pil_with_pixels
    """
    # Convert BGR to RGB
    rgb_image = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2RGB)
    
    # Ensure mask is binary (0 or 255)
    if len(binary_mask.shape) == 3:
        # If mask has channels, take first channel or convert to grayscale
        binary_mask = binary_mask[:, :, 0] if binary_mask.shape[2] > 0 else cv2.cvtColor(binary_mask, cv2.COLOR_BGR2GRAY)
    
    # Normalize mask to 0-255 range and threshold
    if binary_mask.max() <= 1:
        binary_mask = (binary_mask * 255).astype(np.uint8)
    else:
        binary_mask = binary_mask.astype(np.uint8)
    
    # Create mask where pixels are inside the tattoo (mask > 127)
    mask_bool = binary_mask > 127
    
    # Create RGBA image with mask as alpha channel
    h, w = rgb_image.shape[:2]
    rgba_image = np.zeros((h, w, 4), dtype=np.uint8)
    rgba_image[:, :, :3] = rgb_image  # RGB channels
    rgba_image[:, :, 3] = np.where(mask_bool, 255, 0).astype(np.uint8)  # Alpha channel (255 inside mask, 0 outside)
    
    # Convert to PIL for compatibility with existing analysis function
    pil_image = Image.fromarray(rgba_image)
    
    # Use the same analysis function (it will skip transparent pixels automatically)
    return analyze_image_pil_with_pixels(
        pil_image,
        sampling_rate=1,
        skin_profile=skin_profile,
        progress_callback=progress_callback
    )

