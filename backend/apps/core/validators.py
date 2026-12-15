"""Upload validation: extension, size and real content checks."""
import os
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from PIL import Image, UnidentifiedImageError

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}
DOCUMENT_EXTENSIONS = {'.txt', '.md', '.pdf'}
VIDEO_EXTENSIONS = {'.mp4', '.webm', '.mov'}


def validate_image_upload(file):
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in IMAGE_EXTENSIONS:
        raise ValidationError('Upload a JPG, PNG or WebP image.')
    if file.size > settings.UPLOAD_IMAGE_MAX_BYTES:
        raise ValidationError('The image is larger than 5 MB.')
    try:
        file.seek(0)
        img = Image.open(file)
        img.verify()
        if img.format not in ('JPEG', 'PNG', 'WEBP'):
            raise ValidationError('Upload a JPG, PNG or WebP image.')
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError('The file is not a valid image.')
    finally:
        file.seek(0)


def validate_video_upload(file):
    """Short evidence clip from a phone. Checks the extension, the size and the container signature, not just the name."""
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in VIDEO_EXTENSIONS:
        raise ValidationError('Upload an MP4, WebM or MOV video.')
    if file.size > getattr(settings, 'UPLOAD_VIDEO_MAX_BYTES', 25 * 1024 * 1024):
        raise ValidationError('The video is larger than 25 MB.')
    file.seek(0)
    head = file.read(12)
    file.seek(0)
    ok = head[4:8] == b'ftyp' if ext in ('.mp4', '.mov') else head[:4] == b'\x1a\x45\xdf\xa3'
    if not ok:
        raise ValidationError('The file is not a valid video.')


def validate_document_upload(file):
    ext = os.path.splitext(file.name)[1].lower()
    if ext not in DOCUMENT_EXTENSIONS:
        raise ValidationError('Upload a .txt, .md or .pdf file.')
    if file.size > settings.UPLOAD_DOCUMENT_MAX_BYTES:
        raise ValidationError('The document is larger than 10 MB.')
    if ext == '.pdf':
        file.seek(0)
        if file.read(5) != b'%PDF-':
            raise ValidationError('The file is not a valid PDF.')
        file.seek(0)


@deconstructible
class RandomUploadPath:
    """upload_to callable that stores files under a random name, so uploads can never overwrite or be guessed."""

    def __init__(self, folder):
        self.folder = folder

    def __call__(self, instance, filename):
        return f'{self.folder}/{uuid.uuid4().hex}{os.path.splitext(filename)[1].lower()}'


def random_upload_path(folder):
    return RandomUploadPath(folder)
