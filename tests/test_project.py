import tempfile
import unittest
from pathlib import Path
from blog_reader import clean_html
from media_tools import create_srt, stage_face

ASSET = Path(__file__).resolve().parents[1] / "assets" / "default_male_presenter.png"

class ProjectTests(unittest.TestCase):
    def test_clean_html_removes_script(self):
        text = clean_html('<h1>Title</h1><script>bad()</script><p>Hello <b>HoneyVig</b></p>')
        self.assertIn('Title', text)
        self.assertIn('Hello', text)
        self.assertNotIn('bad()', text)

    def test_srt_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'captions.srt'
            create_srt('This is a small test of subtitle timing for the presenter.', 5.0, str(p), 5)
            data = p.read_text(encoding='utf-8-sig')
            self.assertIn('00:00:00,000 -->', data)
            self.assertIn('presenter.', data)

    def test_image_staging(self):
        if not ASSET.exists():
            self.skipTest('Bundled image missing')
        with tempfile.TemporaryDirectory() as tmp:
            # stage_face only invokes FFmpeg for video; image staging is Pillow-only.
            result = stage_face(str(ASSET), tmp, 'ffmpeg')
            self.assertTrue(Path(result).exists())
            self.assertEqual(Path(result).suffix, '.jpg')

if __name__ == '__main__':
    unittest.main()
