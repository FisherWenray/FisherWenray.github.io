import importlib.util,unittest
from pathlib import Path
p=Path(__file__).resolve().parents[1]/'sync_wechat_articles.py'
spec=importlib.util.spec_from_file_location('sync',p)
m=importlib.util.module_from_spec(spec) if p.exists() else None
if m:spec.loader.exec_module(m)
class SyncTests(unittest.TestCase):
 def test_wechat_links_ignore_tracking_but_distinguish_article_indices(self):
  self.assertIsNotNone(m,'sync implementation is missing')
  self.assertEqual(m.canonical_url('http://mp.weixin.qq.com/s?__biz=AAA&mid=12&idx=1&sn=xx&scene=2#rd'),m.canonical_url('https://mp.weixin.qq.com/s?idx=1&mid=12&__biz=AAA&sn=xx'))
  self.assertNotEqual(m.canonical_url('https://mp.weixin.qq.com/s?__biz=AAA&mid=12&idx=1'),m.canonical_url('https://mp.weixin.qq.com/s?__biz=AAA&mid=12&idx=2'))
 def test_existing_renamed_make_chapter_is_not_reimported(self):
  self.assertIsNotNone(m,'sync implementation is missing')
  existing=[{'id':'011','title':'一人公司大神Peter Levels《MAKE》（06）：记录并分享你的想法','date':'2026-03-02'}]
  source={'title':'Pieter Levels《MAKE》中文精译（06）：想法-记录并分享你的想法','date':'2026-03-02','url':'https://mp.weixin.qq.com/s/test'}
  self.assertEqual(m.find_existing(source,existing)['id'],'011')
  self.assertIsNone(m.find_existing({**source,'date':'2026-03-03'},existing))
 def test_article_filter_excludes_deleted_and_image_notes(self):
  self.assertIsNotNone(m,'sync implementation is missing')
  self.assertTrue(m.eligible({'status':'已发表','kind':'文章'}))
  self.assertFalse(m.eligible({'status':'已删除','kind':'文章'}))
  self.assertFalse(m.eligible({'status':'已发表','kind':'贴图'}))
  self.assertFalse(m.eligible({'status':'已发表'}))
 def test_conversion_preserves_text_links_images_and_removes_active_content(self):
  self.assertIsNotNone(m,'sync implementation is missing')
  html='<p>你好<strong>世界</strong></p><p><a href="https://example.com">来源</a></p><img data-src="https://mmbiz.qpic.cn/a" alt="图"><script>bad()</script>'
  text=m.to_markdown(html,{'https://mmbiz.qpic.cn/a':'article.assets/a.jpg'})
  self.assertIn('你好**世界**',text)
  self.assertIn('[来源](https://example.com)',text)
  self.assertIn('![图](article.assets/a.jpg)',text)
  self.assertNotIn('bad()',text)
  with self.assertRaises(ValueError):m.to_markdown('<img src="https://mmbiz.qpic.cn/missing">',{})
 def test_mass_sent_long_article_is_included(self):
  self.assertTrue(m.eligible({'status':'已群发','kind':'文章'}))
 def test_existing_title_prefix_matches_same_date(self):
  source={'title':'通识教育——什么是通识教育（一）','date':'2023-04-12','url':'https://mp.weixin.qq.com/s/test'}
  self.assertEqual(m.find_existing(source,[{'id':'001','title':'什么是通识教育（一）','date':'2023-04-12'}])['id'],'001')
 def test_refresh_cover_removes_stale_responsive_sources_without_changing_content(self):
  self.assertTrue(hasattr(m,'cover_metadata'),'cover refresh support is missing')
  old={'id':'001','title':'原题','markdown':'articles/old.md','image':'old.webp','imageSmall':'old-704.webp','imageOriginal':'old.png','imageWidth':1700,'imageHeight':900}
  updated=m.cover_metadata(old,'images/wechat-covers/001-new.jpg',(1280,544))
  self.assertEqual(updated['markdown'],old['markdown'])
  self.assertEqual(updated['title'],old['title'])
  self.assertEqual(updated['image'],'images/wechat-covers/001-new.jpg')
  self.assertNotIn('imageSmall',updated)
  self.assertEqual(updated['imageWidth'],1280)
  self.assertEqual(old['image'],'old.webp')
 def test_extract_description_prefers_complete_sentence_and_strips_title(self):
  self.assertEqual(
   m.extract_description('完整的一段摘要内容，用来验证二十字以上的完整句会被直接保留下来。','正文内容','测试标题'),
   '完整的一段摘要内容，用来验证二十字以上的完整句会被直接保留下来。'
  )
  truncated='上世纪七十年代，MIT学者发现：人与人之间的物理距离，会'
  body='FDE是AI时代的gatekeeper 上世纪七十年代，MIT学者发现：人与人之间的物理距离，会显著影响技术交流。两个工程师坐得越远，日常交流的概率往往越低。'
  desc=m.extract_description(truncated,body,'FDE是AI时代的gatekeeper')
  self.assertFalse(desc.startswith('FDE是AI时代的gatekeeper'))
  self.assertTrue(desc.endswith('。'))
  self.assertIn('显著影响技术交流。',desc)
if __name__=='__main__':unittest.main()
