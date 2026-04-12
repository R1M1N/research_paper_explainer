"""
Zenith Browser Agent — Screenshot Manager
==========================================
Handles screenshot capture, resizing (for VLM input),
and diff detection (to detect when actions had no effect).
"""

import math
from pathlib import Path
from typing import Tuple, Optional
from PIL import Image
from io import BytesIO


# ─── Smart Resize (from MAI-UI) ───────────────────────────────

def round_by_factor(number: int, factor: int) -> int:
    return round(number / factor) * factor

def floor_by_factor(number: int, factor: int) -> int:
    return (number // factor) * factor

def ceil_by_factor(number: int, factor: int) -> int:
    return math.ceil(number / factor) * factor

def smart_resize(
    height: int,
    width: int,
    factor: int = 28,
    min_pixels: int = 3136,
    max_pixels: int = 409600,
    max_ratio: int = 200,
) -> Tuple[int, int]:
    """
    Resize image dimensions to be compatible with VLM input requirements.
    Maintains aspect ratio while fitting within pixel budget.
    Returns (new_height, new_width).
    """
    if max(height, width) / min(height, width) > max_ratio:
        raise ValueError(f"Ratio {max(height, width) / min(height, width):.1f} exceeds max_ratio {max_ratio}")

    h_bar = max(factor, round_by_factor(height, factor))
    w_bar = max(factor, round_by_factor(width, factor))

    if h_bar * w_bar > max_pixels:
        beta = math.sqrt((height * width) / max_pixels)
        h_bar = floor_by_factor(int(height / beta), factor)
        w_bar = floor_by_factor(int(width / beta), factor)
    elif h_bar * w_bar < min_pixels:
        beta = math.sqrt(min_pixels / (height * width))
        h_bar = ceil_by_factor(int(height * beta), factor)
        w_bar = ceil_by_factor(int(width * beta), factor)

    return h_bar, w_bar


def resize_for_vlm(
    image: Image.Image,
    max_pixels: int = 640 * 640,
) -> Image.Image:
    """Resize a PIL image for VLM input."""
    w, h = image.size
    new_h, new_w = smart_resize(h, w, max_pixels=max_pixels)
    return image.resize((new_w, new_h), Image.LANCZOS)


# ─── Screenshot Diff Detection ────────────────────────────────

class ScreenshotDiffer:
    """
    Detects whether two screenshots are essentially identical.
    Uses pixel-level comparison with a tolerance threshold.
    """

    def __init__(self, threshold: float = 0.02):
        """
        Args:
            threshold: Fraction of pixels that must differ (0.02 = 2%)
        """
        self.threshold = threshold
        self._previous: Optional[Image.Image] = None

    def is_same(self, current: Image.Image) -> bool:
        """
        Check if the current screenshot is the same as the previous one.
        Updates the stored previous screenshot.
        """
        if self._previous is None:
            self._previous = current.copy()
            return False

        same = self._compare(self._previous, current)
        self._previous = current.copy()
        return same

    def _compare(self, img1: Image.Image, img2: Image.Image) -> bool:
        """Compare two images pixel-by-pixel."""
        # Resize to same size for comparison
        size = (320, 200)  # Small size for fast comparison
        a = img1.resize(size).convert("L")  # Grayscale
        b = img2.resize(size).convert("L")

        pixels_a = list(a.getdata())
        pixels_b = list(b.getdata())
        
        total = len(pixels_a)
        if total == 0:
            return True

        # Count pixels that differ by more than tolerance
        diff_count = sum(
            1 for pa, pb in zip(pixels_a, pixels_b)
            if abs(pa - pb) > 10  # Pixel value tolerance
        )
        
        diff_ratio = diff_count / total
        return diff_ratio < self.threshold

    def reset(self):
        """Reset the stored previous screenshot."""
        self._previous = None


def screenshot_file_sizes_match(sizes: list, tolerance: float = 0.01) -> bool:
    """
    Quick check: if the last N screenshot file sizes are within tolerance
    of each other, the page likely hasn't changed.
    """
    if len(sizes) < 2:
        return False
    avg = sum(sizes) / len(sizes)
    if avg == 0:
        return True
    return all(abs(s - avg) / avg < tolerance for s in sizes)
