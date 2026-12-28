"""Build the public site from a disposable export of the repository.

Steps, in order:
1. prune     - drop internal docs, scripts and clutter that must not be served.
2. prerender - write the video and podcast lists into the HTML so crawlers that
               do not run JavaScript (Baidu, Sogou, 360, Toutiao) still see them.
               The pages' own scripts keep re-rendering the same markup in browsers.
3. optimize  - existing asset versioning and responsive images.

Usage: python -B scripts/build_public_site.py <export-dir>
"""
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from scripts.optimize_site import optimize  # noqa: E402

# Never served: repository tooling, working notes and editor clutter.
PRIVATE_DIRS = ('.github', 'work', 'docs', 'scripts', 'tmp-html-shots', 'images/_originals')
PRIVATE_FILES = (
    '.gitattributes', '.gitignore', 'seo-guide.html', 'update_menu.js',
    'wechat_theme.css', '剪贴板文本.txt',
    'images/haikuo-yuxiang-netease.png',
    'images/bookmark-logo.png',
    'images/stock-logo.png',
    'articles/article-005.assets/ab7bca8a7a41be0479fdfec0d68c94f.jpg',
)
PRIVATE_PATTERNS = (
    '*.md', '*.py', '*.pyc', '*.ps1', '*.code-workspace', '.DS_Store', '._*',
    '.codex-*', '微光标榜*.html',
)

PODCAST_ID = '1825759955'
PODCAST_LOOKUP = (f'https://itunes.apple.com/lookup?id={PODCAST_ID}&country=CN'
                  '&media=podcast&entity=podcastEpisode&limit=200')
PODCAST_FALLBACK_URL = f'https://podcasts.apple.com/cn/podcast/id{PODCAST_ID}'


def ensure_export(root):
    if (root / '.git').exists() or root == REPO:
        raise ValueError('Pass a separate export directory, never the working tree')


def prune(root):
    removed = []
    for name in PRIVATE_DIRS:
        path = root / name
        if path.is_dir():
            shutil.rmtree(path)
            removed.append(name + '/')
    for name in PRIVATE_FILES:
        path = root / name
        if path.is_file():
            path.unlink()
            removed.append(name)
    for pattern in PRIVATE_PATTERNS:
        for path in sorted(root.rglob(pattern)):
            if path.is_file():
                removed.append(path.relative_to(root).as_posix())
                path.unlink()
    print(f'Pruned {len(removed)} private paths.')
    return removed


def esc(value):
    return html.escape(str(value or ''), quote=True)


def truncate(text, limit):
    text = str(text or '')
    return text[:limit - 1] + '…' if len(text) > limit else text


def fill(page, name, markup):
    """Replace the content between <!--prerender:name--> markers; keep markers."""
    pattern = re.compile(rf'(<!--prerender:{name}-->).*?(<!--/prerender:{name}-->)', re.S)
    if not pattern.search(page):
        raise ValueError(f'Missing prerender marker: {name}')
    return pattern.sub(lambda m: m[1] + markup + m[2], page, count=1)


def load_videos(root, name):
    path = root / name
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding='utf-8'))
    videos = data if isinstance(data, list) else data.get('videos', [])
    return [video for video in videos if isinstance(video, dict)]


def watch_url(video):
    return video.get('watchUrl') or f"https://www.bilibili.com/video/{video.get('bvid', '')}"


# Mirrors cardHtml() in video.html.
def video_card(video):
    key = esc(video.get('id') or video.get('bvid'))
    title = esc(video.get('title'))
    return (f'<article class="video-card" data-bvid="{key}">'
            f'<a class="video-cover js-open-modal" href="{esc(watch_url(video))}" target="_blank" rel="noopener" '
            f'aria-label="观看：{title}" data-bvid="{key}">'
            f'<img src="{esc(video.get("cover"))}" alt="{title}" width="672" height="378" loading="lazy" '
            'decoding="async" referrerpolicy="no-referrer">'
            '<div class="video-overlay"></div></a>'
            '<div class="video-body"><div class="video-meta">'
            f'<span class="video-date"><i class="fas fa-calendar-days"></i><span>{esc(video.get("publishedAt"))}</span></span>'
            f'</div><h3 class="video-title">{title}</h3>'
            f'<p class="video-summary">{esc(truncate(video.get("summary"), 120))}</p>'
            '</div></article>')


def content_video_card(video):
    title = esc(video.get('title'))
    summary = esc((video.get('summary') or '')[:90])
    platform = 'B 站' if video.get('platform') == 'bilibili' else '抖音'
    return (f'<a class="content-card video-card" href="{esc(watch_url(video))}" target="_blank" rel="noopener" '
            f'aria-label="观看：{title}"><div class="video-media">'
            f'<img src="{esc(video.get("cover"))}" alt="{title}" width="960" height="540" loading="lazy" decoding="async">'
            f'</div><div class="content-card-copy"><div class="content-meta">{esc(video.get("publishedAt"))} · {platform}</div>'
            f'<h3>{title}</h3><p>{summary}</p></div></a>')


# Mirrors renderMediaVideos() in media.html.
def media_video_card(video, index):
    first = index == 0
    return (f'<a class="video-card" href="{esc(watch_url(video))}" target="_blank" rel="noopener">'
            f'<div class="video-cover"><img src="{esc(video.get("cover"))}" alt="" width="672" height="378" '
            f'loading="{"eager" if first else "lazy"}" decoding="async"{" fetchpriority=\"high\"" if first else ""}>'
            f'<div class="video-overlay"><span class="pill">{esc(video.get("duration"))}</span></div></div>'
            '<div class="video-body"><div class="video-meta">'
            '<span class="platform-mark" aria-label="B站"><i class="fa-brands fa-bilibili"></i></span>'
            f'<span class="video-date"><i class="fas fa-calendar-days"></i><span>{esc(video.get("publishedAt"))}</span></span>'
            f'</div><h3 class="video-title">{esc(video.get("title") or "未命名")}</h3>'
            f'<p class="video-summary">{esc(truncate(video.get("summary"), 120))}</p>'
            '</div></a>')


def fetch_podcast_episodes(timeout=20):
    request = urllib.request.Request(PODCAST_LOOKUP, headers={'User-Agent': 'wenyaoyefei.com build'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        data = json.loads(response.read().decode('utf-8'))
    results = data.get('results') or []
    cover = (results[0].get('artworkUrl100') or '') if results else ''
    episodes = []
    for item in results[1:]:
        seconds = round((item.get('trackTimeMillis') or 0) / 1000)
        episodes.append({
            'title': item.get('trackName') or '未知标题',
            'description': item.get('description') or '',
            'date': (item.get('releaseDate') or '')[:10],
            'duration': format_duration(seconds),
            'cover': item.get('artworkUrl100') or cover,
            'url': item.get('trackViewUrl') or PODCAST_FALLBACK_URL,
        })
    return sorted(episodes, key=lambda ep: ep['date'], reverse=True)


def format_duration(seconds):
    if not seconds:
        return '未知'
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f'{hours}:{minutes:02d}:{secs:02d}' if hours else f'{minutes}:{secs:02d}'


def format_date(text):
    match = re.match(r'(\d{4})-(\d{2})-(\d{2})', text or '')
    return f'{match[1]}年{int(match[2])}月{int(match[3])}日' if match else esc(text)


def format_date_padded(text):
    match = re.match(r'(\d{4})-(\d{2})-(\d{2})', text or '')
    return f'{match[1]}年{match[2]}月{match[3]}日' if match else esc(text)


def cover_url(url, size):
    return esc((url or 'images/article-placeholder.svg').replace('100x100', size))


# Mirrors renderEpisodes() in podcast.html; static copies carry data-prerendered.
def podcast_item(ep, index):
    return (f'<div class="episode-item" id="episode-{index}" data-prerendered>'
            '<div class="episode-mini">'
            f'<img src="{cover_url(ep["cover"], "200x200")}" class="episode-cover" alt="{esc(ep["title"])}" '
            'width="180" height="180" loading="lazy" decoding="async">'
            f'<div class="episode-info"><h3 class="episode-title"><a href="{esc(ep["url"])}" target="_blank" rel="noopener">'
            f'{esc(ep["title"])}</a></h3>'
            f'<div class="episode-meta"><span>{format_date(ep["date"])}</span><span>•</span><span>{esc(ep["duration"])}</span></div>'
            '</div><div class="play-btn-icon" aria-hidden="true"><i class="fas fa-play"></i></div></div>'
            f'<div class="episode-details"><p class="episode-description">{esc(truncate(ep["description"], 220))}</p></div>'
            '</div>')


# Mirrors renderPodcastEpisodes() in media.html.
def media_podcast_item(ep, index):
    return (f'<article class="episode-item" id="mediaEpisode-{index}" data-prerendered>'
            '<div class="episode-mini">'
            f'<img src="{cover_url(ep["cover"], "180x180")}" class="episode-cover" alt="{esc(ep["title"])}" '
            'width="180" height="180" loading="lazy" decoding="async">'
            f'<div class="episode-info"><div class="episode-title">{esc(ep["title"])}</div>'
            f'<div class="episode-meta"><span>{format_date_padded(ep["date"])}</span><span>•</span><span>{esc(ep["duration"])}</span></div>'
            '</div><div class="play-btn-icon" aria-hidden="true"><i class="fas fa-play"></i></div></div>'
            '</article>')


def update(path, edits):
    if not path.is_file():
        return
    page = path.read_text(encoding='utf-8')
    for name, markup in edits:
        page = fill(page, name, markup)
    path.write_text(page, encoding='utf-8')


def merge_video_supplements(root):
    """Add selected Bilibili works to the public feed without changing the sync source."""
    path = root / 'videos.json'
    douyin = load_videos(root, 'videos.json')
    douyin_ids = {video.get('id') for video in douyin}
    supplements = [
        video for video in load_videos(root, 'bilibili-videos.json')
        if video.get('includeInVideoGallery') and
        (not video.get('douyinId') or video['douyinId'] not in douyin_ids)
    ]
    if not supplements:
        return
    existing_bvids = {video.get('bvid') for video in douyin}
    additions = [video for video in supplements if video['bvid'] not in existing_bvids]
    videos = sorted(douyin + additions,
                    key=lambda video: (video.get('publishedAt', ''), video.get('publishedTimestamp', 0)),
                    reverse=True)
    path.write_text(json.dumps({'source': 'mixed', 'videos': videos}, ensure_ascii=False, indent=2) + '\n',
                    encoding='utf-8')


def prerender(root, episodes_loader=fetch_podcast_episodes):
    gallery = load_videos(root, 'videos.json')
    if gallery:
        update(root / 'video.html', [
            ('video-grid', ''.join(video_card(video) for video in gallery)),
            ('video-count', f'{len(gallery)} 条视频'),
        ])
        update(root / 'content.html', [
            ('content-videos', '\n'.join(content_video_card(video) for video in gallery[:3])),
        ])

    bilibili = load_videos(root, 'bilibili-videos.json')[:3]
    bilibili.sort(key=lambda video: str(video.get('publishedAt') or ''), reverse=True)
    if bilibili:
        update(root / 'media.html', [
            ('media-videos', ''.join(media_video_card(v, i) for i, v in enumerate(bilibili))),
        ])

    try:
        episodes = episodes_loader()
    except Exception as error:  # Network trouble must never block a deploy.
        print(f'Podcast prerender skipped: {error}')
        episodes = []
    if episodes:
        update(root / 'podcast.html', [
            ('podcast-episodes', '<div class="episodes-list">'
             + ''.join(podcast_item(ep, i) for i, ep in enumerate(episodes)) + '</div>'),
        ])
        update(root / 'media.html', [
            ('media-podcasts', ''.join(media_podcast_item(ep, i) for i, ep in enumerate(episodes[:3]))),
        ])
    print(f'Prerendered {len(gallery)} videos, {len(bilibili)} media videos, {len(episodes)} podcast episodes.')


SITE_ORIGIN = 'https://wenyaoyefei.com/'
SITEMAP_PAGE_SOURCES = {
    'index.html': ('index.html', 'articles.json', 'videos.json', 'bilibili-videos.json', 'books.json', 'music.json'),
    'content.html': ('content.html', 'articles.json', 'videos.json', 'bilibili-videos.json', 'books.json', 'music.json'),
    'articles.html': ('articles.html', 'articles.json'),
    'video.html': ('video.html', 'videos.json', 'bilibili-videos.json'),
    'media.html': ('media.html', 'bilibili-videos.json'),
    'books.html': ('books.html', 'books.json'),
    'music.html': ('music.html', 'music.json'),
}
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def _is_full_git_repo(repo_dir):
    if not (repo_dir / '.git').exists():
        return False
    try:
        out = subprocess.check_output(
            ['git', 'rev-parse', '--is-shallow-repository'],
            cwd=repo_dir, text=True, stderr=subprocess.DEVNULL,
        ).strip()
        return out == 'false'
    except (OSError, subprocess.CalledProcessError):
        return False


def _git_lastmod(repo_dir, rel_paths):
    existing = [rel for rel in rel_paths if (repo_dir / rel).exists()]
    if not existing:
        return ''
    try:
        return subprocess.check_output(
            ['git', 'log', '-1', '--format=%cs', '--', *existing],
            cwd=repo_dir, text=True, stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return ''


def refresh_sitemap(root, repo_dir=REPO):
    """Update sitemap.xml <lastmod> dates from full git history when available."""
    sitemap_path = root / 'sitemap.xml'
    if not sitemap_path.is_file() or not _is_full_git_repo(Path(repo_dir)):
        return 0
    repo_dir = Path(repo_dir)
    article_md = {}
    articles_json = repo_dir / 'articles.json'
    if articles_json.is_file():
        for item in json.loads(articles_json.read_text(encoding='utf-8')).get('articles', []):
            if item.get('id') and item.get('markdown'):
                article_md[f'posts/{item["id"]}.html'] = item['markdown']

    updated_count = 0
    xml = sitemap_path.read_text(encoding='utf-8')

    def replace_entry(match):
        nonlocal updated_count
        loc, old_date = match[1].strip(), match[2].strip()
        if not loc.startswith(SITE_ORIGIN):
            return match[0]
        rel = loc[len(SITE_ORIGIN):] or 'index.html'
        if rel in article_md:
            # Keep original publication date unless the article markdown itself was edited later.
            git_date = _git_lastmod(repo_dir, (article_md[rel],))
        else:
            sources = SITEMAP_PAGE_SOURCES.get(rel, (rel,))
            git_date = _git_lastmod(repo_dir, sources)
        candidates = [d for d in (old_date, git_date) if DATE_RE.match(d)]
        new_date = max(candidates) if candidates else old_date
        if new_date != old_date:
            updated_count += 1
        return f'<loc>{loc}</loc>\n    <lastmod>{new_date}</lastmod>'

    new_xml = re.sub(r'<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>', replace_entry, xml)
    if new_xml != xml:
        sitemap_path.write_text(new_xml, encoding='utf-8')
    print(f'Refreshed {updated_count} sitemap lastmod dates.')
    return updated_count


def build(root, episodes_loader=fetch_podcast_episodes):
    root = Path(root).resolve()
    ensure_export(root)
    prune(root)
    refresh_sitemap(root)
    merge_video_supplements(root)
    prerender(root, episodes_loader)
    optimize(root)


if __name__ == '__main__':
    build(Path(sys.argv[1]))
