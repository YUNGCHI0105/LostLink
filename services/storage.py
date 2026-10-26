"""Validate and persist photographs using generated filenames."""
import os
import uuid
from pathlib import Path
from PIL import Image, UnidentifiedImageError
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
UPLOAD_DIR = Path(os.environ.get('LOSTLINK_UPLOAD_DIR', str(ROOT / 'data' / 'uploads')))
MAX_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_FORMATS = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}


def save_photo(uploaded_file):
    if uploaded_file is None:
        raise ValueError('請上傳照片')
    data = uploaded_file.getvalue()
    if not data or len(data) > MAX_SIZE_BYTES:
        raise ValueError('圖片不可為空，且須小於 5 MB')
    try:
        with Image.open(BytesIO(data)) as img:
            img.verify()
        with Image.open(BytesIO(data)) as img:
            if img.format not in ALLOWED_FORMATS:
                raise ValueError('只接受 JPG、PNG 或 WebP 圖片')
            extension = ALLOWED_FORMATS[img.format]
            # Convert to RGB and re-encode to strip EXIF/GPS metadata.
            cleaned = img.convert('RGB')
            if cleaned.width * cleaned.height > 20_000_000:
                raise ValueError('圖片解析度過大')
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            name = uuid.uuid4().hex + '.jpg'
            target = UPLOAD_DIR / name
            cleaned.save(target, 'JPEG', quality=85)
            return name
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError('無法讀取圖片，請換一張照片') from exc


def get_photo_path(filename):
    if not filename or Path(filename).name != filename:
        return None
    path = UPLOAD_DIR / filename
    return path if path.is_file() else None


def remove_photo(filename):
    path = get_photo_path(filename)
    if path:
        path.unlink()
