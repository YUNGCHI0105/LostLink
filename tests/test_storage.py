import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from services import storage


class FakeUpload:
    def __init__(self, data):
        self._data = data

    def getvalue(self):
        return self._data


def make_image(fmt, mode='RGB', size=(40, 20), **save_kwargs):
    buf = BytesIO()
    color = (255, 0, 0, 0) if mode == 'RGBA' else (255, 0, 0)
    Image.new(mode, size, color).save(buf, fmt, **save_kwargs)
    return buf.getvalue()


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.patcher = patch.object(storage, 'UPLOAD_DIR', Path(self.tmp.name))
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tmp.cleanup()

    def assert_saved_jpeg(self, name, size=(40, 20)):
        path = storage.get_photo_path(name)
        self.assertIsNotNone(path)
        with Image.open(path) as img:
            self.assertEqual(img.format, 'JPEG')
            self.assertEqual(img.size, size)
            self.assertNotIn('exif', img.info)

    def test_accepts_jpeg(self):
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(make_image('JPEG'))))

    def test_accepts_phone_mpo_jpeg(self):
        buf = BytesIO()
        frames = [Image.new('RGB', (40, 20), 'red'), Image.new('RGB', (40, 20), 'blue')]
        frames[0].save(buf, 'MPO', save_all=True, append_images=frames[1:])
        with Image.open(BytesIO(buf.getvalue())) as img:
            self.assertEqual(img.format, 'MPO')
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(buf.getvalue())))

    def test_large_phone_photo_is_shrunk_and_upright(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # 手機直拍：像素是橫的，需要轉 90 度
        data = make_image('JPEG', size=(4032, 3024), exif=exif.tobytes())
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(data)), size=(1200, 1600))

    def test_jpeg_exif_orientation_applied_and_stripped(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # rotate 90 degrees
        data = make_image('JPEG', exif=exif.tobytes())
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(data)), size=(20, 40))

    def test_accepts_png_and_webp(self):
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(make_image('PNG', 'RGBA'))))
        self.assert_saved_jpeg(storage.save_photo(FakeUpload(make_image('WEBP'))))

    def test_transparent_png_gets_white_background(self):
        name = storage.save_photo(FakeUpload(make_image('PNG', 'RGBA')))
        with Image.open(storage.get_photo_path(name)) as img:
            self.assertGreater(min(img.getpixel((5, 5))), 240)

    def test_rejects_other_formats(self):
        with self.assertRaises(ValueError):
            storage.save_photo(FakeUpload(make_image('GIF', 'P')))
        with self.assertRaises(ValueError):
            storage.save_photo(FakeUpload(b'not an image'))


if __name__ == '__main__':
    unittest.main()
