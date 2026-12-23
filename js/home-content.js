/* Homepage cards read shared content catalogs; no homepage edits are needed for new entries. */
(function (root) {
    'use strict';
    const placeholder = 'images/article-placeholder.svg';
    function safeURL(value) {
        if (typeof value !== 'string' || !value.trim()) return '';
        const url = value.trim();
        if (/[\u0000-\u0020\\]/.test(url)) return '';
        try { return /^https?:$/.test(new URL(url, 'https://wenyaoyefei.com/').protocol) ? url : ''; }
        catch (_) { return ''; }
    }
    function latest(items, kind) {
        return (Array.isArray(items) ? items : []).filter(item => item && item.published !== false && !item.hidden && !item.draft).map(item => {
            const title = item.title || item.trackName;
            let url = item.url || item.watchUrl;
            if (kind === 'article' && item.id) url = `posts/${encodeURIComponent(item.id)}.html`;
            if (kind === 'video' && !url && item.bvid) url = `https://www.bilibili.com/video/${encodeURIComponent(item.bvid)}`;
            if (kind === 'podcast') url = `podcast.html?episode=${encodeURIComponent(item.trackId || item.episodeGuid || '')}`;
            url = safeURL(url);
            if (!title || !url) return null;
            const date = item.publishedAt || item.date || item.releaseDate || '';
            const timestamp = Date.parse(date) || Number(item.publishedTimestamp || 0) * 1000 || 0;
            return { ...item, title, url, date, timestamp,
                cover: safeURL(item.cover || item.image || item.artworkUrl600 || item.artworkUrl160 || item.artworkUrl100) || placeholder };
        }).filter(Boolean).sort((a, b) => b.timestamp - a.timestamp)[0] || null;
    }
    async function loadLatest({ fetchJSON, loadPodcasts, onUpdate = () => {} }) {
        const result = { article: null, book: null, music: null, video: null, podcast: null };
        const videoSources = {};
        await Promise.allSettled([
            ...[['article', 'articles.json', 'articles'], ['book', 'books.json', 'books'], ['music', 'music.json', 'music']].map(async ([kind, file, key]) => {
                result[kind] = latest((await fetchJSON(file))[key], kind);
                onUpdate(kind, result[kind]);
            }),
            ...['videos.json', 'bilibili-videos.json'].map(async file => {
                videoSources[file] = (await fetchJSON(file)).videos || [];
                result.video = latest(Object.values(videoSources).flat(), 'video');
                onUpdate('video', result.video);
            }),
            (async () => { result.podcast = latest(await loadPodcasts(), 'podcast'); onUpdate('podcast', result.podcast); })()
        ]);
        return result;
    }
    function applyCard(kind, item) {
        if (!item) return;
        const article = kind === 'article';
        const card = document.querySelector(article ? '#latestArticleList > a' : `#homeLatest${kind[0].toUpperCase() + kind.slice(1)}`);
        if (!card) return;
        const title = card.querySelector(article ? '.product-name' : 'h3');
        const img = card.querySelector('img');
        card.href = item.url;
        card.setAttribute('aria-label', item.title);
        if (title) { title.textContent = item.title; title.title = item.title; }
        if (img) {
            card.querySelectorAll('picture source').forEach(source => source.remove());
            img.removeAttribute('srcset');
            img.removeAttribute('sizes');
            img.onerror = () => { img.onerror = null; img.src = placeholder; };
            img.src = item.cover;
            img.alt = `${item.title}封面`;
        }
        if (article) {
            card.querySelector('.product-desc').textContent = item.description || '';
            const meta = card.querySelectorAll('.showcase-meta span');
            [item.date, item.category || ''].forEach((value, i) => {
                if (!meta[i]) return;
                Array.from(meta[i].childNodes).filter(node => node.nodeType === 3).forEach(node => node.remove());
                meta[i].appendChild(document.createTextNode(value));
            });
        }
    }
    function loadPodcasts() {
        return new Promise((resolve, reject) => {
            const name = `homePodcast_${Date.now()}`;
            const script = document.createElement('script');
            const cleanup = () => { clearTimeout(timer); delete root[name]; script.remove(); };
            const timer = setTimeout(() => { cleanup(); reject(new Error('Podcast feed timed out')); }, 10000);
            root[name] = data => {
                const results = data.results || [];
                const cover = results[0] && results[0].artworkUrl600;
                cleanup();
                resolve(results.filter(item => item.kind === 'podcast-episode' || item.wrapperType === 'podcastEpisode').map(item => ({ artworkUrl600: cover, ...item })));
            };
            script.onerror = () => { cleanup(); reject(new Error('Podcast feed unavailable')); };
            script.src = `https://itunes.apple.com/lookup?id=1825759955&country=CN&media=podcast&entity=podcastEpisode&limit=200&callback=${name}`;
            document.head.appendChild(script);
        });
    }
    if (typeof module !== 'undefined' && module.exports) module.exports = { latest, loadLatest };
    if (typeof document !== 'undefined') {
        let pending = false;
        async function refresh() {
            if (pending || document.hidden) return;
            pending = true;
            try {
                await loadLatest({
                    fetchJSON: async file => {
                        const response = await fetch(file, { cache: 'no-store', signal: AbortSignal.timeout(10000) });
                        if (!response.ok) throw new Error(`Content unavailable: ${file}`);
                        return response.json();
                    }, loadPodcasts, onUpdate: applyCard
                });
            } finally { pending = false; }
        }
        if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', refresh, { once: true });
        else refresh();
        root.addEventListener('pageshow', refresh);
        document.addEventListener('visibilitychange', refresh);
        setInterval(refresh, 5 * 60 * 1000);
    }
})(typeof window !== 'undefined' ? window : globalThis);
