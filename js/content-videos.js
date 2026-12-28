(async function () {
    var grid = document.querySelector('[aria-labelledby="videoTitle"] .video-grid');
    if (!grid || grid.querySelector('a.video-card')) return;
    var payload = window.VIDEOS_DATA;
    if (!payload || !Array.isArray(payload.videos) || !payload.videos.length) {
        try {
            var response = await fetch('videos.json', { cache: 'no-store' });
            if (response.ok) payload = await response.json();
        } catch (error) { console.warn('视频列表读取失败。', error); }
    }
    if (!payload || !Array.isArray(payload.videos) || !payload.videos.length) return;
    var cards = payload.videos.slice(0, 3).map(function (video) {
        var card = document.createElement('a');
        card.className = 'content-card video-card';
        card.href = video.watchUrl; card.target = '_blank'; card.rel = 'noopener';
        card.setAttribute('aria-label', '抖音观看：' + video.title);
        var media = document.createElement('div'); media.className = 'video-media';
        var img = document.createElement('img');
        img.loading = 'lazy'; img.decoding = 'async'; img.src = video.cover; img.alt = video.title;
        img.width = 960; img.height = 540; media.appendChild(img);
        var copy = document.createElement('div'); copy.className = 'content-card-copy';
        var meta = document.createElement('div'); meta.className = 'content-meta';
        meta.textContent = video.publishedAt + ' · 抖音';
        var title = document.createElement('h3'); title.textContent = video.title;
        var summary = document.createElement('p'); summary.textContent = video.summary.slice(0, 90);
        copy.append(meta, title, summary); card.append(media, copy); return card;
    });
    grid.replaceChildren.apply(grid, cards);
}());
