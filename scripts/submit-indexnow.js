const fs = require('fs');
const path = require('path');

const HOST = 'wenyaoyefei.com';
const KEY = 'wenyaoyefei2026indexnow8f4c2e1b9a7d3056';
const KEY_LOCATION = `https://${HOST}/${KEY}.txt`;
const ENDPOINT = 'https://api.indexnow.org/indexnow';

async function main() {
  const root = path.resolve(__dirname, '..');
  const sitemapFlag = process.argv.indexOf('--sitemap');
  const sitemapPath = sitemapFlag >= 0 && process.argv[sitemapFlag + 1]
    ? path.resolve(process.argv[sitemapFlag + 1])
    : path.join(root, 'sitemap.xml');
  const keyFilePath = path.join(root, `${KEY}.txt`);

  if (!fs.existsSync(keyFilePath)) {
    throw new Error(`Missing IndexNow key file: ${keyFilePath}`);
  }
  if (!fs.existsSync(sitemapPath)) {
    throw new Error(`Missing sitemap.xml: ${sitemapPath}`);
  }

  const sitemap = fs.readFileSync(sitemapPath, 'utf8');
  const urlList = [...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => m[1].trim());
  if (!urlList.length) {
    throw new Error('No URLs found in sitemap.xml');
  }

  const payload = {
    host: HOST,
    key: KEY,
    keyLocation: KEY_LOCATION,
    urlList
  };

  if (process.argv.includes('--dry-run')) {
    console.log(JSON.stringify(payload, null, 2));
    return;
  }

  const res = await fetch(ENDPOINT, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json; charset=utf-8' },
    body: JSON.stringify(payload)
  });

  const text = await res.text();
  console.log(`IndexNow response: HTTP ${res.status} (${urlList.length} URLs submitted)`);
  if (text) console.log(text);
  if (!res.ok && res.status !== 202) {
    process.exitCode = 1;
  }
}

main().catch((error) => {
  console.error(error.message || error);
  process.exitCode = 1;
});
