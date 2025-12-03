# analysis/improved_color_clustering.py
import cv2
import numpy as np
from sklearn.cluster import KMeans
from scipy.spatial.distance import cdist
import colorsys


class ImprovedColorAnalyzer:
    """Advanced tattoo color detection with laser treatment mapping"""
    
    # Define tattoo ink color ranges in HSV (more accurate than RGB clustering)
    TATTOO_COLOR_RANGES = {
        'black': {'h': (0, 180), 's': (0, 50), 'v': (0, 80)},
        'red': {'h': (0, 10), 's': (100, 255), 'v': (80, 255)},
        'red2': {'h': (170, 180), 's': (100, 255), 'v': (80, 255)},  # Red wraps around
        'orange': {'h': (11, 25), 's': (100, 255), 'v': (100, 255)},
        'yellow': {'h': (26, 35), 's': (100, 255), 'v': (100, 255)},
        'green': {'h': (36, 85), 's': (50, 255), 'v': (50, 255)},
        'cyan': {'h': (86, 100), 's': (50, 255), 'v': (50, 255)},
        'blue': {'h': (101, 130), 's': (50, 255), 'v': (50, 255)},
        'purple': {'h': (131, 160), 's': (50, 255), 'v': (50, 255)},
        'brown': {'h': (10, 25), 's': (50, 150), 'v': (40, 120)},
    }
    
    @staticmethod
    def preprocess_boundary_ring(boundary_ring_bgr):
        """Remove background and prepare for color analysis"""
        # Convert to RGB and HSV
        rgb = cv2.cvtColor(boundary_ring_bgr, cv2.COLOR_BGR2RGB)
        hsv = cv2.cvtColor(boundary_ring_bgr, cv2.COLOR_BGR2HSV)
        
        # Create mask for valid tattoo pixels (not background)
        # Remove pure black (background)
        not_black = np.any(rgb > 10, axis=-1)
        
        # Remove very dark shadows (V < 30 in HSV)
        not_shadow = hsv[:, :, 2] > 30
        
        # Combine masks
        valid_mask = not_black & not_shadow
        
        return rgb, hsv, valid_mask
    
    @staticmethod
    def detect_colors_by_hue_clustering(hsv_image, valid_mask, min_pixels=150):
        """
        Detect colors using HSV-based clustering (more accurate for tattoos)
        Returns list of representative RGB colors with their masks
        """
        # Extract valid pixels
        valid_hsv = hsv_image[valid_mask]
        valid_positions = np.argwhere(valid_mask)
        
        if len(valid_hsv) < min_pixels:
            return []
        
        # Separate by saturation first (grayscale vs colored)
        low_sat_mask = valid_hsv[:, 1] < 40  # Grayscale/black
        high_sat_mask = ~low_sat_mask  # Colored
        
        detected_colors = []
        
        # Process grayscale colors (black, gray)
        if np.sum(low_sat_mask) >= min_pixels:
            gray_pixels = valid_hsv[low_sat_mask]
            gray_positions = valid_positions[low_sat_mask]
            
            # Cluster by value (brightness) only
            n_gray_clusters = min(3, max(1, len(gray_pixels) // 500))
            kmeans_gray = KMeans(n_clusters=n_gray_clusters, n_init=10, random_state=42)
            gray_labels = kmeans_gray.fit_predict(gray_pixels[:, 2].reshape(-1, 1))
            
            for i in range(n_gray_clusters):
                cluster_pixels = gray_pixels[gray_labels == i]
                cluster_positions = gray_positions[gray_labels == i]
                
                if len(cluster_pixels) < min_pixels:
                    continue
                
                # Use median for representative color
                median_hsv = np.median(cluster_pixels, axis=0).astype(int)
                median_rgb = cv2.cvtColor(
                    np.uint8([[median_hsv]]), 
                    cv2.COLOR_HSV2RGB
                )[0][0]
                
                # Create mask
                mask = np.zeros(hsv_image.shape[:2], dtype=np.uint8)
                mask[cluster_positions[:, 0], cluster_positions[:, 1]] = 255
                
                detected_colors.append({
                    'rgb': tuple(median_rgb),
                    'hsv': tuple(median_hsv),
                    'mask': mask,
                    'pixel_count': len(cluster_pixels),
                    'category': 'black/gray'
                })
        
        # Process colored tattoos
        if np.sum(high_sat_mask) >= min_pixels:
            color_pixels = valid_hsv[high_sat_mask]
            color_positions = valid_positions[high_sat_mask]
            
            # Cluster by HUE (with circular distance)
            hue_values = color_pixels[:, 0].reshape(-1, 1).astype(float)
            
            # Convert hue to circular coordinates for proper clustering
            hue_sin = np.sin(hue_values * np.pi / 90)
            hue_cos = np.cos(hue_values * np.pi / 90)
            hue_circular = np.hstack([hue_sin, hue_cos])
            
            # Adaptive number of clusters
            n_color_clusters = min(6, max(2, len(color_pixels) // 400))
            kmeans_color = KMeans(n_clusters=n_color_clusters, n_init=10, random_state=42)
            color_labels = kmeans_color.fit_predict(hue_circular)
            
            for i in range(n_color_clusters):
                cluster_pixels = color_pixels[color_labels == i]
                cluster_positions = color_positions[color_labels == i]
                
                if len(cluster_pixels) < min_pixels:
                    continue
                
                # Use median for representative color
                median_hsv = np.median(cluster_pixels, axis=0).astype(int)
                median_rgb = cv2.cvtColor(
                    np.uint8([[median_hsv]]), 
                    cv2.COLOR_HSV2RGB
                )[0][0]
                
                # Create mask
                mask = np.zeros(hsv_image.shape[:2], dtype=np.uint8)
                mask[cluster_positions[:, 0], cluster_positions[:, 1]] = 255
                
                # Determine color category
                category = ImprovedColorAnalyzer._classify_color(median_hsv)
                
                detected_colors.append({
                    'rgb': tuple(median_rgb),
                    'hsv': tuple(median_hsv),
                    'mask': mask,
                    'pixel_count': len(cluster_pixels),
                    'category': category
                })
        
        # Sort by pixel count (most dominant first)
        detected_colors.sort(key=lambda x: x['pixel_count'], reverse=True)
        
        return detected_colors
    
    @staticmethod
    def _classify_color(hsv):
        """Classify HSV color into tattoo ink category"""
        h, s, v = hsv
        
        # Check each color range
        for color_name, ranges in ImprovedColorAnalyzer.TATTOO_COLOR_RANGES.items():
            h_min, h_max = ranges['h']
            s_min, s_max = ranges['s']
            v_min, v_max = ranges['v']
            
            if (h_min <= h <= h_max and 
                s_min <= s <= s_max and 
                v_min <= v <= v_max):
                return color_name.replace('2', '')  # Remove '2' suffix from red2
        
        return 'unknown'
    
    @staticmethod
    def get_laser_recommendation(color_category, hsv_values):
        """Get laser treatment parameters based on color"""
        h, s, v = hsv_values
        
        recommendations = {
            'black': {
                'wavelength': '1064 nm',
                'spot_size': '5-8 mm',
                'notes': 'Deepest penetration, safest for all skin types',
                'effectiveness': 'Excellent'
            },
            'red': {
                'wavelength': '532 nm',
                'spot_size': '3-6 mm' if v > 150 else '6-8 mm',
                'notes': 'Highly responsive' if v > 150 else 'Use larger spot for faded red',
                'effectiveness': 'Excellent'
            },
            'orange': {
                'wavelength': '532 nm',
                'spot_size': '3-5 mm',
                'notes': 'Fast clearance, watch for darkening with iron-based inks',
                'effectiveness': 'Very Good'
            },
            'yellow': {
                'wavelength': '532 nm',
                'spot_size': '3-5 mm',
                'notes': 'Most resistant pigment, needs higher energy',
                'effectiveness': 'Moderate'
            },
            'green': {
                'wavelength': '755 nm',
                'spot_size': '4-6 mm',
                'notes': 'Alexandrite most effective, one of hardest colors',
                'effectiveness': 'Good'
            },
            'cyan': {
                'wavelength': '755 nm',
                'spot_size': '4-6 mm',
                'notes': 'Mix of blue and green, may need multi-wavelength',
                'effectiveness': 'Good'
            },
            'blue': {
                'wavelength': '755 nm' if s > 127 else '1064 nm',
                'spot_size': '4-6 mm',
                'notes': 'Blue responds well, light blue may need 585nm',
                'effectiveness': 'Very Good'
            },
            'purple': {
                'wavelength': '585 nm',
                'spot_size': '4-6 mm',
                'notes': 'Multi-spectral, moderate difficulty',
                'effectiveness': 'Good'
            },
            'brown': {
                'wavelength': '532 nm',
                'spot_size': '4-6 mm',
                'notes': 'Risk of paradoxical darkening, use low fluence',
                'effectiveness': 'Moderate'
            }
        }
        
        return recommendations.get(color_category, {
            'wavelength': '1064 nm',
            'spot_size': '5-7 mm',
            'notes': 'Unknown color, start with conservative settings',
            'effectiveness': 'Unknown'
        })
    
    @staticmethod
    def remove_color_from_image(boundary_ring_bgr, mask_to_remove):
        """
        Completely remove pixels matching the mask
        Returns updated boundary ring with removed pixels set to BLACK
        """
        # Create copy to avoid modifying original
        updated_ring = boundary_ring_bgr.copy()
        
        # Set masked pixels to pure black (background)
        updated_ring[mask_to_remove > 0] = [0, 0, 0]
        
        return updated_ring
    
    @staticmethod
    def refine_mask_boundaries(mask, kernel_size=3):
        """Clean up mask edges using morphological operations"""
        kernel = np.ones((kernel_size, kernel_size), np.uint8)
        
        # Remove small noise
        mask_clean = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        
        # Fill small holes
        mask_clean = cv2.morphologyEx(mask_clean, cv2.MORPH_CLOSE, kernel)
        
        return mask_clean
    
    @staticmethod
    def analyze_color_intensity(rgb_image, mask):
        """Analyze brightness/shading within color region"""
        pixels = rgb_image[mask > 0]
        if len(pixels) == 0:
            return None
        
        # Convert to HSV for value analysis
        hsv_pixels = np.array([
            colorsys.rgb_to_hsv(r/255, g/255, b/255) 
            for r, g, b in pixels
        ])
        values = hsv_pixels[:, 2]
        
        mean_v = np.mean(values)
        std_v = np.std(values)
        
        return {
            "mean_brightness": float(mean_v),
            "std_brightness": float(std_v),
            "has_shading": std_v > 0.08,
            "variance_level": "HIGH" if std_v > 0.15 else "MEDIUM" if std_v > 0.08 else "LOW",
            "total_pixels": len(pixels)
        }


def extract_tattoo_colors(boundary_ring_bgr, min_pixels=150):
    """
    Main function to extract tattoo colors with laser recommendations
    
    Args:
        boundary_ring_bgr: BGR image of tattoo boundary
        min_pixels: Minimum pixels for valid color cluster
    
    Returns:
        List of dictionaries with color info and laser recommendations
    """
    analyzer = ImprovedColorAnalyzer()
    
    # Preprocess
    rgb, hsv, valid_mask = analyzer.preprocess_boundary_ring(boundary_ring_bgr)
    
    # Detect colors
    detected_colors = analyzer.detect_colors_by_hue_clustering(hsv, valid_mask, min_pixels)
    
    # Add laser recommendations and intensity analysis
    for color_data in detected_colors:
        # Get laser recommendation
        laser_rec = analyzer.get_laser_recommendation(
            color_data['category'], 
            color_data['hsv']
        )
        color_data['laser'] = laser_rec
        
        # Analyze intensity
        intensity_info = analyzer.analyze_color_intensity(rgb, color_data['mask'])
        color_data['intensity'] = intensity_info
        
        # Refine mask boundaries
        color_data['mask'] = analyzer.refine_mask_boundaries(color_data['mask'])
    
    return detected_colors