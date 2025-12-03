import cv2
import numpy as np
from sklearn.cluster import KMeans
from collections import Counter
import colorsys


class ColorClusterAnalyzer:

    @staticmethod
    def extract_true_tattoo_colors(boundary_ring_bgr, max_colors=5, min_cluster_size=200):
        rgb = cv2.cvtColor(boundary_ring_bgr, cv2.COLOR_BGR2RGB)
        hsv = cv2.cvtColor(boundary_ring_bgr, cv2.COLOR_BGR2HSV)

        # Remove black/shadow + very low saturation skin
        valid = np.any(rgb > 40, axis=-1)
        pixels = rgb[valid]
        hsv_pixels = hsv[valid]

        # Keep only saturated tattoo ink
        tattoo_mask = hsv_pixels[:, 1] >= 60
        tattoo_pixels = pixels[tattoo_mask]

        if len(tattoo_pixels) < 150:
            tattoo_pixels = pixels  # fallback for faded tattoos

        # Adaptive clustering with better K selection
        max_k = min(max_colors, max(2, len(tattoo_pixels) // 500))  # More conservative
        kmeans = KMeans(n_clusters=max_k, n_init=10, random_state=42)
        labels = kmeans.fit_predict(tattoo_pixels)

        # Use median for each cluster
        final_colors = []
        cluster_sizes = []
        for i in range(max_k):
            cluster = tattoo_pixels[labels == i]
            if len(cluster) < min_cluster_size:  # Filter small noise clusters
                continue
            median_color = np.median(cluster, axis=0).astype(int)
            final_colors.append(tuple(median_color))
            cluster_sizes.append(len(cluster))

        # Remove near-duplicates with STRICTER threshold (was 20, now 35)
        unique = []
        unique_sizes = []
        for color, size in zip(final_colors, cluster_sizes):
            is_duplicate = False
            for existing_color in unique:
                color_distance = np.linalg.norm(np.array(color) - np.array(existing_color))
                if color_distance < 35:  # Stricter deduplication
                    is_duplicate = True
                    break
            if not is_duplicate:
                unique.append(color)
                unique_sizes.append(size)

        # Sort by cluster size (most dominant first)
        sorted_pairs = sorted(zip(unique_sizes, unique), reverse=True)
        unique = [color for _, color in sorted_pairs]

        return unique[:max_colors]

    @staticmethod
    def create_exclusive_masks(rgb_image, color_list, tolerance=25):

        h, w = rgb_image.shape[:2]
        
        # For each pixel, find its closest color
        pixel_assignments = np.full((h, w), -1, dtype=np.int32)  # -1 = no match
        min_distances = np.full((h, w), float('inf'), dtype=np.float32)
        
        for color_idx, target_rgb in enumerate(color_list):
            # Calculate distance from this color to all pixels
            distances = np.linalg.norm(
                rgb_image.astype(np.float32) - np.array(target_rgb, dtype=np.float32),
                axis=2
            )
            
            # Update pixels where this color is closer
            closer_mask = distances < min_distances
            pixel_assignments[closer_mask] = color_idx
            min_distances[closer_mask] = distances[closer_mask]
        
        # Apply tolerance threshold: remove pixels too far from ANY color
        pixel_assignments[min_distances > tolerance] = -1
        
        # Create individual masks
        exclusive_masks = {}
        for color_idx, rgb in enumerate(color_list):
            mask = (pixel_assignments == color_idx).astype(np.uint8) * 255
            exclusive_masks[rgb] = mask
        
        return exclusive_masks

    @staticmethod
    def highlight_color(rgb_image, target_rgb, tolerance=25):
        """Highlight one color in the boundary ring (non-overlapping)"""
        distances = np.linalg.norm(
            rgb_image.astype(np.float32) - np.array(target_rgb, dtype=np.float32),
            axis=2
        )
        mask = distances <= tolerance
        
        highlighted = rgb_image.copy()
        highlighted[~mask] = (highlighted[~mask] * 0.3).astype(np.uint8)
        return highlighted


# UTILITY: Analyze intensity within a color region
def analyze_color_intensity(rgb_image, mask):

    pixels = rgb_image[mask > 0]
    if len(pixels) == 0:
        return None
    
    # Convert to HSV to get Value (brightness)
    hsv_pixels = np.array([colorsys.rgb_to_hsv(r/255, g/255, b/255) for r, g, b in pixels])
    values = hsv_pixels[:, 2]  # V channel
    
    mean_v = np.mean(values)
    std_v = np.std(values)
    
    # Classify intensity variance
    if std_v > 0.15:
        variance_level = "HIGH"  # Significant shading present
    elif std_v > 0.08:
        variance_level = "MEDIUM"
    else:
        variance_level = "LOW"  # Uniform color
    
    # Find light vs dark regions
    dark_pixels = np.sum(values < (mean_v - std_v))
    light_pixels = np.sum(values > (mean_v + std_v))
    
    return {
        "mean_brightness": mean_v,
        "std_brightness": std_v,
        "variance_level": variance_level,
        "has_shading": std_v > 0.08,
        "dark_pixel_count": dark_pixels,
        "light_pixel_count": light_pixels,
        "total_pixels": len(pixels)
    }