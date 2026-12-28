"""Checks for the public export: private files are dropped and lists are prerendered."""
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from scripts.build_public_site import build, merge_video_supplements, prerender, prune, refresh_sitemap

VIDEO_PAGE = ('<div id="videoCount"><!--prerender:video-count-->加载中...<!--/prerender:video-count--></div>'
              '<div id="videoGrid"><!--prerender:video-grid--><!--/prerender:video-grid--></div>')
MEDIA_PAGE = ('<div id="mediaVideoGrid"><!--prerender:media-videos-->loading<!--/prerender:media-videos--></div>'
              '<div id="mediaPodcastGrid"><!--prerender:media-podcasts-->loading<!--/prerender:media-podcasts--></div>')
PODCAST_PAGE = '<div id="contentArea"><!--prerender:podcast-episodes-->skeleton<!--/prerender:podcast-episodes--></div>'

EPISODES = [
    {'title': '005-对谈 <行思无界>', 'description': '从间隔年到一人公司', 'date': '2026-07-31',
     'duration': '1:11:41', 'cover': 'https://example.com/100x100bb.jpg', 'url': 'https://podcasts.apple.com/ep5'},
    {'title': '004-野生知识分子', 'description': '独立思考', 'date': '2025-08-20',
     'duration': '3:54', 'cover': '', 'url': 'https://podcasts.apple.com/ep4'},
]


def make_site(root):
    for name in ('js', 'images', 'images/_originals', 'articles', 'articles/article-005.assets', 'posts', 'docs', 'scripts', 'tmp-html-shots'):
        (root / name).mkdir(parents=True, exist_ok=True)
    for name in ('images/_originals/old.png', 'images/haikuo-yuxiang-netease.png', 'images/bookmark-logo.png',
                 'images/stock-logo.png', 'articles/article-005.assets/ab7bca8a7a41be0479fdfec0d68c94f.jpg'):
        (root / name).write_text('redundant', encoding='utf-8')
    (root / 'videos.json').write_text(json.dumps({'videos': [
        {'id': '1', 'platform': 'douyin', 'title': 'AI简史 & 未来', 'summary': '从下棋到对话',
         'publishedAt': '2026-12-17', 'watchUrl': 'https://www.douyin.com/video/1', 'cover': 'images/1.jpg'},
    ]}, ensure_ascii=False), encoding='utf-8')
    (root / 'bilibili-videos.json').write_text(json.dumps({'videos': [
        {'title': '旧视频', 'bvid': 'BV1', 'publishedAt': '2023-05-31', 'duration': '02:37', 'cover': 'a.webp'},
        {'title': '新视频', 'bvid': 'BV2', 'publishedAt': '2026-12-16', 'duration': '01:01', 'cover': 'b.webp'},
    ]}, ensure_ascii=False), encoding='utf-8')
    (root / 'video.html').write_text(VIDEO_PAGE, encoding='utf-8')
    (root / 'media.html').write_text(MEDIA_PAGE, encoding='utf-8')
    (root / 'podcast.html').write_text(PODCAST_PAGE, encoding='utf-8')
    for name in ('index.html', 'robots.txt', 'llms.txt', 'CNAME', '.nojekyll', 'articles.json'):
        (root / name).write_text('keep', encoding='utf-8')
    for name in ('ARCHITECTURE.md', 'articles/article-001.md', 'fix_podcast.py', '.DS_Store',
                 'articles/.DS_Store', '.codex-video-edit.js', '.codex-video-edit.ps1', 'seo-guide.html',
                 '微光标榜数字校园一体化.html', 'docs/video-sync.md', 'scripts/sync.py', 'tmp-html-shots/a.png',
                 'site.code-workspace', '.gitignore'):
        (root / name).write_text('private', encoding='utf-8')


class BuildTests(unittest.TestCase):
    def test_prune_removes_private_files_and_keeps_public_ones(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            make_site(root)
            prune(root)
            for name in ('ARCHITECTURE.md', 'articles/article-001.md', 'fix_podcast.py', '.DS_Store',
                         'articles/.DS_Store', '.codex-video-edit.js', '.codex-video-edit.ps1', 'seo-guide.html',
                         '微光标榜数字校园一体化.html', 'docs', 'scripts', 'tmp-html-shots', 'site.code-workspace',
                         '.gitignore', 'images/_originals', 'images/haikuo-yuxiang-netease.png',
                         'images/bookmark-logo.png', 'images/stock-logo.png',
                         'articles/article-005.assets/ab7bca8a7a41be0479fdfec0d68c94f.jpg'):
                self.assertFalse((root / name).exists(), name)
            for name in ('index.html', 'robots.txt', 'llms.txt', 'CNAME', '.nojekyll', 'articles.json',
                         'videos.json', 'articles', 'posts'):
                self.assertTrue((root / name).exists(), name)

    def test_prerender_writes_escaped_lists_between_markers(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            make_site(root)
            prerender(root, lambda: EPISODES)
            video = (root / 'video.html').read_text(encoding='utf-8')
            self.assertIn('AI简史 &amp; 未来', video)
            self.assertIn('1 条视频', video)
            self.assertIn('href="https://www.douyin.com/video/1"', video)
            self.assertIn('<!--/prerender:video-grid-->', video)
            media = (root / 'media.html').read_text(encoding='utf-8')
            self.assertLess(media.index('新视频'), media.index('旧视频'))
            self.assertIn('2026年07月31日', media)
            podcast = (root / 'podcast.html').read_text(encoding='utf-8')
            self.assertNotIn('skeleton', podcast)
            self.assertIn('005-对谈 &lt;行思无界&gt;', podcast)
            self.assertIn('2026年7月31日', podcast)
            self.assertIn('200x200bb.jpg', podcast)
            self.assertIn('data-prerendered', podcast)
            # Re-running replaces rather than duplicates.
            prerender(root, lambda: EPISODES)
            self.assertEqual((root / 'podcast.html').read_text(encoding='utf-8').count('episode-item'), 2)

    def test_content_page_uses_current_top_three_douyin_cards(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            make_site(root)
            page = root / 'content.html'
            page.write_text('<div class="video-grid"><!--prerender:content-videos-->'
                            'old video<!--/prerender:content-videos--></div>', encoding='utf-8')
            feed = root / 'videos.json'
            latest = json.loads(feed.read_text(encoding='utf-8'))['videos'][0]
            videos = [
                dict(latest, title=f'作品 {i} & AI', watchUrl=f'https://www.douyin.com/video/{i}',
                     cover=f'images/video-covers/douyin-{i}.jpg')
                for i in (4, 3, 2, 1)
            ]
            feed.write_text(json.dumps({'videos': videos}), encoding='utf-8')

            prerender(root, lambda: [])
            markup = page.read_text(encoding='utf-8')
            self.assertEqual(markup.count('class="content-card video-card"'), 3)
            self.assertNotIn('old video', markup)
            self.assertNotIn('douyin.com/video/1"', markup)
            urls = [markup.index(f'douyin.com/video/{i}"') for i in (4, 3, 2)]
            self.assertEqual(urls, sorted(urls))
            self.assertIn('作品 4 &amp; AI', markup)
            self.assertIn('images/video-covers/douyin-4.jpg', markup)

    def test_video_supplements_include_only_selected_unmatched_bilibili_works(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            make_site(root)
            (root / 'bilibili-videos.json').write_text(json.dumps({'videos': [
                {'bvid': 'supplement', 'includeInVideoGallery': True, 'publishedAt': '2026-12-26'},
                {'bvid': 'duplicate', 'includeInVideoGallery': True, 'publishedAt': '2026-12-18', 'douyinId': '1'},
                {'bvid': 'unselected', 'publishedAt': '2026-12-19'},
            ]}))
            merge_video_supplements(root)
            merge_video_supplements(root)
            videos = json.loads((root / 'videos.json').read_text())['videos']
            self.assertEqual([video.get('bvid') or video['id'] for video in videos], ['supplement', '1'])

    def test_podcast_failure_keeps_skeleton(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            make_site(root)

            def offline():
                raise OSError('network down')

            prerender(root, offline)
            self.assertIn('skeleton', (root / 'podcast.html').read_text(encoding='utf-8'))
            self.assertIn('AI简史', (root / 'video.html').read_text(encoding='utf-8'))

    def test_refresh_sitemap_updates_static_pages_and_preserves_old_posts(self):
        with TemporaryDirectory() as repo_dir, TemporaryDirectory() as export_dir:
            repo, export = Path(repo_dir), Path(export_dir)
            (repo / 'articles').mkdir()
            (repo / 'about.html').write_text('about', encoding='utf-8')
            (repo / 'videos.json').write_text('{"videos":[]}', encoding='utf-8')
            (repo / 'articles/001.md').write_text('# old', encoding='utf-8')
            (repo / 'articles.json').write_text(
                json.dumps({'articles': [{'id': '001', 'markdown': 'articles/001.md'}]}), encoding='utf-8'
            )
            env = {
                'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@example.com',
                'GIT_COMMITTER_NAME': 't', 'GIT_COMMITTER_EMAIL': 't@example.com',
                'GIT_AUTHOR_DATE': '2026-12-20T00:00:00Z', 'GIT_COMMITTER_DATE': '2026-12-20T00:00:00Z',
            }
            subprocess.check_call(['git', 'init'], cwd=repo, stdout=subprocess.DEVNULL)
            subprocess.check_call(['git', 'add', '.'], cwd=repo, stdout=subprocess.DEVNULL)
            subprocess.check_call(['git', 'commit', '-m', 'init'], cwd=repo, env=env, stdout=subprocess.DEVNULL)
            sitemap = (
                '<?xml version="1.0" encoding="UTF-8"?>\n<urlset>\n'
                '  <url>\n    <loc>https://wenyaoyefei.com/about.html</loc>\n    <lastmod>2026-08-27</lastmod>\n  </url>\n'
                '  <url>\n    <loc>https://wenyaoyefei.com/video.html</loc>\n    <lastmod>2026-08-11</lastmod>\n  </url>\n'
                '  <url>\n    <loc>https://wenyaoyefei.com/posts/001.html</loc>\n    <lastmod>2026-12-22</lastmod>\n  </url>\n'
                '</urlset>\n'
            )
            (export / 'sitemap.xml').write_text(sitemap, encoding='utf-8')
            updated = refresh_sitemap(export, repo_dir=repo)
            result = (export / 'sitemap.xml').read_text(encoding='utf-8')
            self.assertEqual(updated, 2)
            self.assertIn('about.html</loc>\n    <lastmod>2026-12-20</lastmod>', result)
            self.assertIn('video.html</loc>\n    <lastmod>2026-12-20</lastmod>', result)
            self.assertIn('posts/001.html</loc>\n    <lastmod>2026-12-22</lastmod>', result)

    def test_build_refuses_working_tree(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / '.git').mkdir()
            with self.assertRaises(ValueError):
                build(root, lambda: [])


if __name__ == '__main__':
    unittest.main()
