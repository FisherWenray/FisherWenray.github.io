"""Sync public Bilibili uploads; fail closed and preserve existing data on errors."""
import json
import time
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
MID = 1671224161


def request_json(path):
    request = Request('https://api.bilibili.com' + path, headers={
        'User-Agent': 'Mozilla/5.0', 'Referer': f'https://space.bilibili.com/{MID}'})
    with urlopen(request, timeout=40) as response:
        payload = json.load(response)
    if payload.get('code') != 0:
        raise RuntimeError(f"Bilibili error {payload.get('code')}: {payload.get('message')}")
    return payload['data']


def get_uploads():
    # Public space feed exposes video metadata without credentials or API signing.
    videos = {}
    offset = ''
    for _ in range(20):
        data = request_json(f'/x/polymer/web-dynamic/v1/feed/space?host_mid={MID}&offset={offset}')
        for item in data.get('items', []):
            modules = item.get('modules', {})
            author = modules.get('module_author', {})
            if str(author.get('mid')) != str(MID):
                continue
            archive = (modules.get('module_dynamic', {}).get('major') or {}).get('archive')
            if not archive:
                continue
            bvid = archive['bvid']
            if not bvid.startswith('BV') or not bvid.isalnum():
                raise ValueError('Invalid video ID')
            videos[bvid] = {
                'title': archive['title'], 'bvid': bvid, 'aid': int(archive['aid']),
                'summary': archive.get('desc', ''),
                'publishedAt': datetime.fromtimestamp(author['pub_ts'], ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d'),
                'duration': archive.get('duration_text', ''),
                'cover': archive['cover'].replace('http://', 'https://', 1),
                'watchUrl': f'https://www.bilibili.com/video/{bvid}',
            }
        if not data.get('has_more'):
            break
        next_offset = data.get('offset')
        if not next_offset or next_offset == offset:
            raise RuntimeError('Feed pagination did not advance')
        offset = next_offset
        time.sleep(1)
    if not videos:
        raise RuntimeError('No public uploads returned; existing files were preserved')
    return videos


def merge(existing, uploads):
    videos = {v['bvid']: v for v in existing}
    for bvid, video in uploads.items():
        # Keep local covers and existing player metadata when already available.
        previous = videos.get(bvid, {})
        video = {**previous, **video}
        if previous.get('cover', '').startswith('images/'):
            video['cover'] = previous['cover']
        videos[bvid] = video
    return sorted(videos.values(), key=lambda v: (v['publishedAt'], v.get('aid', 0)), reverse=True)


def main():
    target = ROOT / 'bilibili-videos.json'
    existing = json.loads(target.read_text(encoding='utf-8-sig'))['videos']
    uploads = get_uploads()
    payload = {'videos': merge(existing, uploads)}
    output = json.dumps(payload, ensure_ascii=False, indent=2) + '\n'
    target.write_text(output, encoding='utf-8')
    (ROOT / 'js/bilibili-videos-data.js').write_text('window.BILIBILI_VIDEOS_DATA = ' + output.rstrip() + ';\n', encoding='utf-8')
    print(f'Synced {len(uploads)} uploads; {len(payload["videos"])} videos total')


if __name__ == '__main__':
    main()
