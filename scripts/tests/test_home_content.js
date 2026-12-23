const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const modulePath = path.join(__dirname, '../../js/home-content.js');
assert.ok(fs.existsSync(modulePath), 'Homepage automatic content loader is missing');
const home = require(modulePath);
(async () => {
  const items = [{title:'旧书',date:'2025-01-01',url:'books/old.html',cover:'old.jpg'}, {title:'新书',date:'2026-12-21',url:'books/new.html',cover:'new.jpg'}];
  assert.equal(home.latest(items,'book').title,'新书');
  assert.equal(home.latest([...items,{title:'未发布',date:'2030-01-01',published:false}],'book').title,'新书');
  assert.equal(home.latest([{title:'坏链接',date:'2030-01-01',url:'javascript:alert(1)'}],'book'),null);
  const responses = {
    'articles.json':{articles:[{id:'a',title:'文章',date:'2026-12-20',image:'article.jpg'}]},
    'books.json':{books:items},'music.json':{music:[{id:'song',title:'旧歌',date:'2025-01-01',url:'music.html',cover:'song.jpg'}]},
    'videos.json':{videos:[{id:'d',title:'抖音新作',publishedAt:'2026-12-21',watchUrl:'https://www.douyin.com/video/1',cover:'douyin.jpg'}]},
    'bilibili-videos.json':{videos:[{bvid:'BV1',title:'B站旧作',publishedAt:'2026-12-20',cover:'bili.jpg'}]},
  };
  const fetchJSON = async name => {if(!(name in responses)) throw Error('offline');return responses[name];};
  const loadPodcasts = async () => [{trackId:2,trackName:'新一期',releaseDate:'2026-12-22',artworkUrl600:'podcast.jpg'}];
  let result = await home.loadLatest({fetchJSON,loadPodcasts});
  assert.equal(result.article.url,'posts/a.html');
  assert.equal(result.book.cover,'new.jpg');
  assert.equal(result.video.title,'抖音新作');
  assert.equal(result.video.cover,'douyin.jpg');
  assert.equal(result.podcast.cover,'podcast.jpg');
  // Adding new content data must update title, destination and cover together, without code changes.
  responses['music.json'].music.push({id:'new',title:'新歌',publishedAt:'2026-12-23',url:'https://music.163.com/song?id=2',cover:'new-song.jpg'});
  responses['books.json'].books.push({id:'book3',title:'再一本',publishedAt:'2026-12-24',url:'books/three.html',cover:'three.jpg'});
  result = await home.loadLatest({fetchJSON,loadPodcasts});
  assert.deepEqual([result.music.title,result.music.url,result.music.cover],['新歌','https://music.163.com/song?id=2','new-song.jpg']);
  assert.deepEqual([result.book.title,result.book.url,result.book.cover],['再一本','books/three.html','three.jpg']);
  delete responses['videos.json'];
  result = await home.loadLatest({fetchJSON,loadPodcasts:async()=>{throw Error('offline')}});
  assert.equal(result.video.title,'B站旧作');
  assert.equal(result.book.title,'再一本');
  assert.equal(result.podcast,null);
  const noCover = home.latest([{title:'无封面',url:'music.html',date:'2026-01-01'}],'music');
  assert.equal(noCover.cover,'images/article-placeholder.svg');
  console.log('Automatic homepage updates, source merging, matched covers and failure isolation passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
