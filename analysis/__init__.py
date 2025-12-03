# analysis/__init__.py
# Updated to support both old and new color clustering

try:
    from .color_clustering import ColorClusterAnalyzer, analyze_color_intensity
except ImportError:
    # Old version not available, that's okay
    ColorClusterAnalyzer = None
    analyze_color_intensity = None

try:
    from .improved_color_clustering import (
        ImprovedColorAnalyzer, 
        extract_tattoo_colors
    )
except ImportError:
    # New version not available yet
    ImprovedColorAnalyzer = None
    extract_tattoo_colors = None

__all__ = [
    'ColorClusterAnalyzer',
    'analyze_color_intensity',
    'ImprovedColorAnalyzer',
    'extract_tattoo_colors'
]