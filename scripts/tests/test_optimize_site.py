"""Regression checks for the two Pages workflows' shared export step."""
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from scripts.optimize_site import optimize


class ExportTests(unittest.TestCase):
    def test_export_preserves_originals_and_versions_only_changed_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in ('js', 'images', 'articles', 'posts'):
                (root / name).mkdir()
            for name in ('videos', 'bilibili-videos'):
                (root / (name + '.json')).write_text('{"videos":[]}')
            source = root / 'articles/photo.png'
            Image.new('RGB', (1080, 720), 'blue').save(source, compress_level=0)
            original = source.read_bytes()
            markup = '<img src="../articles/photo.png" width="1080" height="720" loading="lazy">'
            post = root / 'posts/example.html'
            post.write_text(markup)
            home = root / 'index.html'
            home.write_text('<script src="js/videos-data.js"></script>')
            optimize(root)
            self.assertEqual(source.read_bytes(), original)
            self.assertIn('src="../articles/photo.png"', post.read_text())
            candidates = re.findall(r'([.\w/-]+\.webp) (\d+)w', post.read_text())
            self.assertEqual(len(candidates), 2)
            for path, width in candidates:
                with Image.open(post.parent / path) as image:
                    self.assertEqual(image.width, int(width))
                    image.verify()
            first = home.read_text()
            self.assertIn('videos-data.js?v=', first)
            optimize(root)
            self.assertEqual(home.read_text(), first)
            data = {'videos': [{'title': '新视频'}]}
            (root / 'videos.json').write_text(json.dumps(data))
            optimize(root)
            self.assertNotEqual(home.read_text(), first)
            self.assertIn('新视频', (root / 'js/videos-data.js').read_text())

    def test_refuse_working_tree(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.git').mkdir()
            with self.assertRaises(ValueError):
                optimize(root)
