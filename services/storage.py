"""Validate and persist photographs using generated filenames."""
import os
import uuid
from pathlib import Path
from PIL import Image, ImageOps, UnidentifiedImageError
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
UPLOAD_DIR = Path(os.environ.get('LOSTLINK_UPLOAD_DIR', str(ROOT / 'data' / 'uploads')))
MAX_SIZE_BYTES = 5 * 1024 * 1024
# 存檔照片的最長邊。網頁顯示用不到原始解析度，縮小可避免雲端主機記憶體不足。
MAX_SIDE_PX = 1600
# Pillow 回報的格式名稱。'MPO' 是多數手機（iPhone、Samsung 等）拍出的 .jpg/.jpeg，
# 本質上是 JPEG，若不列入會被誤判為不支援的格式。
ALLOWED_FORMATS = {'JPEG': '.jpg', 'MPO': '.jpg', 'PNG': '.png', 'WEBP': '.webp'}
# 前端上傳元件接受的副檔名（.jpg/.jpeg/.jpe/.jfif 皆為 JPEG）
ALLOWED_EXTENSIONS = ['jpg', 'jpeg', 'jpe', 'jfif', 'png', 'webp']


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
                raise ValueError('只接受 JPG/JPEG、PNG 或 WebP 圖片')
            if img.width * img.height > 20_000_000:
                raise ValueError('圖片解析度過大')
            # 先縮圖再轉正；JPEG 會直接以較低解析度解碼，大幅減少記憶體用量
            img.thumbnail((MAX_SIDE_PX, MAX_SIDE_PX), reducing_gap=1.0)
            # 依 EXIF 方向資訊轉正（手機直拍的 JPEG 否則會躺著顯示）
            img = ImageOps.exif_transpose(img)
            cleaned = _to_rgb(img)
            UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
            name = uuid.uuid4().hex + '.jpg'
            target = UPLOAD_DIR / name
            cleaned.save(target, 'JPEG', quality=85)
            return name
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise ValueError('無法讀取圖片，請換一張照片') from exc


def _to_rgb(img):
    """Convert to RGB for JPEG output; re-encoding strips EXIF/GPS metadata.

    Transparent PNG/WebP areas are placed on a white background instead of
    turning black.
    """
    if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
        rgba = img.convert('RGBA')
        background = Image.new('RGB', rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel('A'))
        return background
    return img.convert('RGB')


def get_photo_path(filename):
    if not filename or Path(filename).name != filename:
        return None
    path = UPLOAD_DIR / filename
    return path if path.is_file() else None


def remove_photo(filename):
    path = get_photo_path(filename)
    if path:
        path.unlink()
