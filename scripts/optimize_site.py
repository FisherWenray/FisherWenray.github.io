"""Optimize a disposable GitHub Pages export, leaving source assets and URLs intact."""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from PIL import Image, ImageOps


# Match only the local URL shapes emitted by the site's HTML templates.
ASSET = re.compile(r'(<(?:script src|link rel="stylesheet" href)=")((?:\.\./)*(?:js|css)/[\w.-]+\.(?:css|js))(?:\?v=[\w.-]+)?(")')
IMAGE = re.compile(
    r'<(?:source|img)\b[^>]*?(?<![-\w])(?:srcset|src)="((?:\.\./)*(?:articles/|images/(?!responsive/|_originals/))[^"?,]+\.(?:png|jpe?g|webp))"[^>]*>',
    re.I,
)
ROOT_IMAGE_PAGES = {
    'index.html', 'about.html', 'software.html', 'business.html', 'content.html',
    'articles.html', 'video.html', 'media.html', 'podcast.html', 'music.html', 'books.html',
}


def image_profile(page, root):
    if page.parent == root:
        if page.name == 'business.html':
            return (320, 480, 800), 84, '(max-width: 780px) 100vw, 240px'
        if page.name == 'articles.html':
            return (480, 800, 1280), 84, '(max-width: 720px) 100vw, 420px'
        if page.name in ROOT_IMAGE_PAGES:
            return (480, 800, 1280), 84, '(max-width: 900px) 100vw, 900px'
    if page.parent == root / 'posts' or (root / 'books') in page.parents:
        return (800, 1280, 1920), 90, '(max-width: 900px) 100vw, 900px'
    return None


def variants(source, output, widths, quality):
    """Reuse identical files across cards. Keep fine detail in inline illustrations."""
    original_size = source.stat().st_size
    if original_size < 12_000:
        return []
    choices = []
    with Image.open(source) as image:
        if getattr(image, 'is_animated', False):
            return []
        image = ImageOps.exif_transpose(image)
        for width in sorted({min(image.width, width) for width in widths}):
            height = round(image.height * width / image.width)
            scaled = image.resize((width, height), Image.Resampling.LANCZOS)
            data = io.BytesIO()
            scaled.save(data, format='WEBP', quality=quality, method=4)
            payload = data.getvalue()
            if len(payload) >= original_size * 0.95:
                choices.append((source, image.width))
                break
            name = hashlib.sha256(payload).hexdigest()[:20] + '.webp'
            path = output / name
            path.write_bytes(payload)
            choices.append((path, width))
    return choices if choices and choices[0][0] != source else []


def optimize(root):
    if (root / '.git').exists() or root == Path(__file__).resolve().parents[1]:
        raise ValueError('Pass a separate export directory, never the working tree')
    output = root / 'images' / 'responsive'
    output.mkdir(exist_ok=True)

    # Same snapshot for the synchronous JS and the JSON fallback, including scheduled updates.
    for name, variable in [('videos', 'VIDEOS_DATA'), ('bilibili-videos', 'BILIBILI_VIDEOS_DATA')]:
        data = json.loads((root / (name + '.json')).read_text(encoding='utf-8'))
        compact = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        (root / 'js' / (name + '-data.js')).write_text(f'window.{variable} = {compact};\n', encoding='utf-8')

    versions = {}
    images = {}

    def version(match):
        prefix, url, quote = match.groups()
        path = (page.parent / url).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            return match[0]
        if path not in versions:
            versions[path] = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
        defer = ''
        if path.name in ('umami-config.js', 'analytics.js') and page.name != 'article.html':
            if match.string.startswith('>', match.end()):
                defer = ' defer'
        return f'{prefix}{url}?v={versions[path]}{quote}{defer}'

    def responsive(match):
        tag, url = match[0], match[1]
        source = (page.parent / unquote(url)).resolve()
        if not source.is_relative_to(root) or not source.is_file() or ' sizes=' in tag:
            return tag
        if tag.startswith('<img'):
            # A preceding <source> already controls the modern format in <picture>.
            before = match.string[:match.start()].rstrip()
            if ' srcset=' in tag or re.search(r'<source [^>]*>(?:\s*<br>)?$', before):
                return tag
        widths, quality, base_sizes = profile
        key = (source, widths, quality)
        if key not in images:
            try:
                images[key] = variants(source, output, widths, quality)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                print(f'Keeping original {source.name}: {error}')
                images[key] = []
        if not images[key]:
            return tag
        candidates = ', '.join(f'{os.path.relpath(path, page.parent) if path != source else url} {width}w'
                               for path, width in images[key])
        sizes = ('auto, ' + base_sizes) if 'loading="lazy"' in tag else base_sizes
        if tag.startswith('<source'):
            return tag.replace(f'srcset="{url}"', f'srcset="{candidates}" sizes="{sizes}"')
        return tag[:-1] + f' srcset="{candidates}" sizes="{sizes}">'

    for page in sorted(root.rglob('*.html')):
        html = page.read_text(encoding='utf-8')
        updated = ASSET.sub(version, html)
        profile = image_profile(page, root)
        if profile is not None:
            updated = IMAGE.sub(responsive, updated)
        if updated != html:
            page.write_text(updated, encoding='utf-8')
    print(f'Versioned {len(versions)} assets, generated {len(list(output.glob("*.webp")))} responsive images.')


if __name__ == '__main__':
    optimize(Path(sys.argv[1]).resolve())
