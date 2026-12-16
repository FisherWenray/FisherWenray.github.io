"""Sync the authorized account's public Douyin video metadata using douyin-open-cli."""
import argparse
import json
import subprocess
import tempfile
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CLI = '/Users/fisher/.local/bin/douyin-open-cli'


def fetch_videos(cli):
    result = {}
    cursor = None
    for _ in range(100):
        command = [cli, 'video', 'list', '--count', '30']
        if cursor is not None:
            command += ['--max-time', str(cursor)]
        response = subprocess.run(command, capture_output=True, text=True, timeout=120)
        try:
            payload = json.loads(response.stdout)
        except ValueError:
            raise RuntimeError('CLI did not return JSON; website unchanged') from None
        envelope = payload.get('data', {})
        if response.returncode or not payload.get('ok') or envelope.get('err_no') != 0:
            raise RuntimeError('Douyin authorization or video query failed; website unchanged')
        data = envelope.get('data', {})
        for entry in data.get('AwemeList', []):
            item = entry['ItemInfo']
            base = item['BaseInfo']
            video_id = str(base['Id'])  # IDs exceed JavaScript safe integers.
            if not video_id.isdigit():
                raise ValueError('Invalid Douyin video ID')
            description = base.get('Desc', '')
            title = base.get('ItemTitle') or description.split('\n')[0].split('#')[0].strip() or '抖音视频'
            covers = item.get('VideoInfo', {}).get('Cover', {}).get('UrlList', [])
            if not covers:
                raise RuntimeError('Missing cover; website unchanged')
            result[video_id] = {
                'id': video_id, 'platform': 'douyin', 'title': title,
                'summary': description, 'publishedAt': datetime.fromtimestamp(
                    base['CreateTime'], ZoneInfo('Asia/Shanghai')).strftime('%Y-%m-%d'),
                'publishedTimestamp': base['CreateTime'],
                'watchUrl': f'https://www.douyin.com/video/{video_id}',
                'cover': f'images/video-covers/douyin-{video_id}.jpg', '_coverUrl': covers[0],
            }
        if not data.get('HasMore'):
            if not result:
                raise RuntimeError('No videos returned; website unchanged')
            return sorted(result.values(), key=lambda v: v['publishedTimestamp'], reverse=True)
        next_cursor = data.get('Cursor')
        if not next_cursor or (cursor is not None and next_cursor >= cursor):
            raise RuntimeError('Pagination did not advance; website unchanged')
        cursor = next_cursor
    raise RuntimeError('Pagination limit reached; website unchanged')


def sync(cli):
    videos = fetch_videos(cli)
    # Stage all new covers before touching any published data.
    with tempfile.TemporaryDirectory(prefix='douyin-covers-') as staging:
        pending = []
        for video in videos:
            url = video.pop('_coverUrl')
            destination = ROOT / video['cover']
            if destination.exists():
                continue
            request = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urlopen(request, timeout=40) as response:
                content = response.read()
                if not response.headers.get('Content-Type', '').startswith('image/') or not content:
                    raise RuntimeError('Cover response is not an image; website unchanged')
            path = Path(staging) / destination.name
            path.write_bytes(content)
            pending.append((path, destination))
        for path, destination in pending:
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(path.read_bytes())
    output = json.dumps({'source': 'douyin', 'videos': videos}, ensure_ascii=False, indent=2) + '\n'
    (ROOT / 'videos.json').write_text(output, encoding='utf-8')
    (ROOT / 'js/videos-data.js').write_text('window.VIDEOS_DATA = ' + output.rstrip() + ';\n', encoding='utf-8')
    print(f'Synchronized {len(videos)} Douyin videos')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', default=CLI)
    sync(parser.parse_args().cli)
