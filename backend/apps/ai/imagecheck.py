"""Basic photo quality screening with OpenCV (Pillow fallback). This does NOT diagnose anything.
It only tells the reporter whether the picture is sharp, bright and large enough to be useful to staff."""
import io

from PIL import Image

try:
    import cv2
    import numpy as np
except ImportError:  # optional dependency
    cv2 = np = None

MIN_SIDE = 400


def assess_image(data: bytes):
    out = {'ok': True, 'width': 0, 'height': 0, 'sharpness': None, 'brightness': None, 'engine': 'opencv' if cv2 else 'pillow', 'warnings': []}
    try:
        img = Image.open(io.BytesIO(data)).convert('RGB')
    except Exception:
        return {**out, 'ok': False, 'warnings': ['The image could not be read.']}
    out['width'], out['height'] = img.size
    if min(img.size) < MIN_SIDE:
        out['warnings'].append(f'The photo is small ({img.size[0]}x{img.size[1]}). Staff will see little detail.')
    if cv2 is not None:
        gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        out['sharpness'] = round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1)
        out['brightness'] = round(float(gray.mean()), 1)
    else:
        gray = img.convert('L')
        out['brightness'] = round(sum(gray.getdata()) / (img.size[0] * img.size[1]), 1)
    if out['sharpness'] is not None and out['sharpness'] < 60:
        out['warnings'].append('The photo looks blurry. Hold the phone steady and retake it if you can.')
    if out['brightness'] is not None and out['brightness'] < 45:
        out['warnings'].append('The photo is very dark. Try again with more light.')
    if out['brightness'] is not None and out['brightness'] > 215:
        out['warnings'].append('The photo is overexposed. Avoid pointing the camera at a bright light.')
    out['ok'] = not out['warnings']
    return out
