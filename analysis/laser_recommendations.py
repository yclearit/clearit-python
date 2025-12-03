# analysis/laser_recommendations.py
import numpy as np
import colorsys

class LaserRecommender:
    @staticmethod
    def recommend(rgb_color, saturation=None, value=None):
        """
        Input: RGB tuple from your color analyzer
        Output: dict with wavelength, spot size, notes
        """
        r, g, b = rgb_color
        hex_code = f"#{r:02X}{g:02X}{b:02X}"

        # Convert to HSV for intensity judgment
        h, s, v = colorsys.rgb_to_hsv(r/255, g/255, b/255)

        # Red hue range (allowing for pinkish/orange-reds)
        is_red_family = (h <= 0.08 or h >= 0.92) or (0.45 <= h <= 0.65 and s > 0.4)

        if not is_red_family:
            return {"error": "Not a red-family color"}

        # Intensity classification
        if v > 0.65 and s > 0.7:
            intensity = "Dark / Saturated"
            wavelength = "532 nm (Nd:YAG frequency-doubled)"
            spot_size = "3–5 mm"
            notes = "Highly responsive. Excellent clearance in 1–3 sessions."
        elif v > 0.5 and s > 0.5:
            intensity = "Medium Red"
            wavelength = "532 nm"
            spot_size = "4–6 mm"
            notes = "Standard treatment. Good balance of fluence and depth."
        elif v > 0.4:
            intensity = "Light / Faded Red"
            wavelength = "532 nm (primary) + consider 585 nm backup"
            spot_size = "6–8 mm"
            notes = "Larger spot size reduces surface heating. May need more sessions."
        else:
            intensity = "Very Light / Shaded Red"
            wavelength = "532 nm low fluence or 585 nm dye handpiece"
            spot_size = "7–8 mm"
            notes = "Gentle treatment. Risk of hypopigmentation if too aggressive."

        return {
            "color": hex_code,
            "rgb": rgb_color,
            "intensity": intensity,
            "recommended_wavelength": wavelength,
            "recommended_spot_size": spot_size,
            "notes": notes
        }