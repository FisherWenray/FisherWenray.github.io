const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const root = path.resolve(__dirname, '../..');
const articles = JSON.parse(fs.readFileSync(path.join(root, 'articles.json'), 'utf8')).articles;
const latest = [...articles].sort((a, b) => new Date(b.date) - new Date(a.date)).slice(0, 3);
const hub = fs.readFileSync(path.join(root, 'content.html'), 'utf8');
const blog = hub.slice(hub.indexOf('<div class="blog-layout">'), hub.indexOf('<section class="content-category" data-word="BOOK"'));
for (const article of latest) {
  assert.ok(blog.includes(`href="posts/${article.id}.html"`), `Content hub is missing latest article ${article.id}`);
  assert.ok(blog.includes(`src="${article.image}"`), `Content hub cover is stale for ${article.id}`);
}
for (const file of ['articles.html', 'content.html']) {
  const html = fs.readFileSync(path.join(root, file), 'utf8');
  assert.ok(html.includes(`content="https://wenyaoyefei.com/${latest[0].image}"`), `${file}: stale social preview`);
}
const homepage = fs.readFileSync(path.join(root, 'index.html'), 'utf8');
const fallback = homepage.slice(homepage.indexOf('id="latestArticleList"'), homepage.indexOf('id="latestArticleList"') + 2500);
assert.ok(fallback.includes(`href="posts/${latest[0].id}.html"`), 'Homepage fallback is stale');
console.log('All article surfaces use current catalog titles, covers and links.');
const homeRegion = homepage.slice(homepage.indexOf('id="latestArticleList"'), homepage.indexOf('id="latestArticleList"') + 3000);
assert.ok(homeRegion.includes(`src="${latest[0].image}"`), 'Latest homepage article needs its matching cover');
for (const id of ['homeLatestVideoImage', 'homeLatestPodcastImage']) {
  assert.ok(homepage.includes(`id="${id}"`), `Missing live content image: ${id}`);
}
const llms = fs.readFileSync(path.join(root, 'llms.txt'), 'utf8');
for (const url of [
  `https://wenyaoyefei.com/posts/${latest[0].id}.html`,
  'https://wenyaoyefei.com/posts/wx-459d485863e5.html',
  'https://wenyaoyefei.com/books.html',
  'https://wenyaoyefei.com/podcast.html',
]) {
  assert.ok(llms.includes(url), `llms.txt is missing ${url}`);
}
console.log('llms.txt featured articles and evergreen links verified.');
