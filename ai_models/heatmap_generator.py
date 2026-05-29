import base64

try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    cv2 = None
    np = None
    HAS_OPENCV = False

class HeatmapGenerator:
    def __init__(self, width=640, height=480):
        self.width = width
        self.height = height

    def generate(self, detections, base_frame=None):
        """
        Generates a Base64 encoded JPEG image of the congestion heatmap.
        detections: list of dicts with 'box' key [x1, y1, x2, y2]
        base_frame: optional raw numpy image to overlay the heatmap onto
        """
        if not HAS_OPENCV:
            return self._fallback_base64()

        try:
            # Create a blank single-channel density accumulator
            density_map = np.zeros((self.height, self.width), dtype=np.float32)
            
            for d in detections:
                box = d.get("box", [])
                if len(box) == 4:
                    x1, y1, x2, y2 = box
                    cx = (x1 + x2) // 2
                    cy = (y1 + y2) // 2
                    
                    # Accumulate a circle of "weight" on the coordinate point
                    # Larger vehicles have larger influence radii
                    v_class = d.get("class", "car")
                    radius = 35 if v_class in ["bus", "truck"] else 20
                    intensity = 1.5 if v_class in ["bus", "truck"] else 1.0
                    
                    # Draw a radial gradient circle
                    cv2.circle(density_map, (cx, cy), radius, intensity, -1)

            # Apply gaussian blur to smooth out the isolated hot spots into a gradient heatmap
            if np.sum(density_map) > 0:
                density_map = cv2.GaussianBlur(density_map, (49, 49), 0)
                
                # Custom normalize
                density_map_norm = np.clip(density_map * 255.0, 0, 255).astype(np.uint8)
                
                # Apply Color Map
                heatmap_color = cv2.applyColorMap(density_map_norm, cv2.COLORMAP_JET)
                
                # Overlay on top of base frame if provided
                if base_frame is not None and base_frame.shape[:2] == (self.height, self.width):
                    # Blend the color map with the raw video frame
                    alpha = 0.55
                    result = cv2.addWeighted(heatmap_color, alpha, base_frame, 1.0 - alpha, 0)
                else:
                    # Blend onto a dark/transparent grey representation of empty road lanes
                    dark_bg = np.ones((self.height, self.width, 3), dtype=np.uint8) * 35
                    result = cv2.addWeighted(heatmap_color, 0.6, dark_bg, 0.4, 0)
            else:
                # Empty street background
                if base_frame is not None and base_frame.shape[:2] == (self.height, self.width):
                    result = base_frame.copy()
                else:
                    result = np.ones((self.height, self.width, 3), dtype=np.uint8) * 35
            
            # Encode frame to JPEG and then Base64
            _, buffer = cv2.imencode('.jpg', result)
            base64_str = base64.b64encode(buffer).decode('utf-8')
            return f"data:image/jpeg;base64,{base64_str}"

        except Exception as e:
            print(f"Error generating heatmap: {e}")
            return self._fallback_base64()

    def _fallback_base64(self):
        """
        Static mockup Base64 string of a nice-looking blue/red heatmap
        to be used if OpenCV fails or is not installed.
        """
        # A tiny black square with red/blue pixels to ensure we return a valid image URL
        # format and avoid console/UI crashes.
        tiny_jpeg_b64 = (
            "/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAP////////////////////////////////////"
            "//////////////////////////////////////////////////wgALCAABAAEBAREA/8QA"
            "BgADAAABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxA="
        )
        return f"data:image/jpeg;base64,{tiny_jpeg_b64}"
