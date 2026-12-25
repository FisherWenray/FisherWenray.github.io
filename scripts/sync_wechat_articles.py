#!/usr/bin/env python3
"""Import published long articles exported from the WeChat article filter.

Defaults to a dry run. Reads public article pages through OpenCLI's existing login;
never publishes, edits, or deletes anything on WeChat. Requires beautifulsoup4.
"""
import argparse,datetime,hashlib,json,math,re,subprocess,time,unicodedata,urllib.parse,urllib.request
from pathlib import Path
from bs4 import BeautifulSoup,Comment,NavigableString

def canonical_url(url):
 p=urllib.parse.urlsplit(url)
 if p.hostname!='mp.weixin.qq.com' or p.scheme not in ('http','https'):
  raise ValueError('Expected a public WeChat article URL')
 q=urllib.parse.parse_qs(p.query)
 if any(k in q for k in ('tempkey','token','access_token')):raise ValueError('Temporary/private URL excluded')
 if p.path.startswith('/s/') and len(p.path)>3:return 'https://mp.weixin.qq.com'+p.path
 if p.path=='/s' and all(k in q for k in ('__biz','mid','idx')):
  return 'https://mp.weixin.qq.com/s?'+urllib.parse.urlencode({k:q[k][0] for k in ('__biz','mid','idx')})
 raise ValueError('Missing stable article identity')

def normalized_title(s):
 return re.sub(r'[^\w]','',unicodedata.normalize('NFKC',s)).casefold()

def make_chapter(s):
 s=unicodedata.normalize('NFKC',s)
 m=re.search(r'MAKE.*?\((\d{1,2})\)',s,re.I)
 return int(m.group(1)) if m else None

def find_existing(source,existing):
 key=canonical_url(source['url'])
 for a in existing:
  u=a.get('sourceUrl') or a.get('wechatUrl')
  if u and canonical_url(u)==key:return a
 for a in existing:
  if normalized_title(source['title'])==normalized_title(a['title']):return a
 if source.get('date'):
  matches=[a for a in existing if a.get('date')==source['date'] and len(normalized_title(a['title']))>=8 and normalized_title(source['title']).endswith(normalized_title(a['title']))]
  if len(matches)==1:return matches[0]
 # Existing site imports may use a different title for the same numbered series.
 chapter=make_chapter(source['title'])
 if chapter is not None and source.get('date'):
  matches=[a for a in existing if make_chapter(a['title'])==chapter and a.get('date')==source['date']]
  if len(matches)==1:return matches[0]
 return None

def eligible(source):
 return source.get('kind')=='文章' and source.get('status') in ('已发表','已群发')

def to_markdown(html,images):
 soup=BeautifulSoup(html,'html.parser')
 for e in soup(['script','style','iframe','object','embed','form','input','button']):e.decompose()
 def walk(e):
  if isinstance(e,Comment):return ''
  if isinstance(e,NavigableString):return str(e).replace('\xa0',' ')
  tag=e.name
  if tag=='img':
   url=e.get('data-src') or e.get('src','')
   if url.startswith('data:'):return ''
   if url not in images:raise ValueError('Unresolved article image')
   alt=e.get('alt','配图').replace('[','').replace(']','')
   return f'\n\n![{alt}]({images[url]})\n\n'
  body=''.join(walk(c) for c in e.children)
  if tag=='br':return '\n'
  if tag in ('strong','b'):return '**'+body+'**' if body.strip() else body
  if tag in ('em','i'):return '*'+body+'*' if body.strip() else body
  if tag=='a':
   url=e.get('href','')
   return f'[{body}]({url})' if urllib.parse.urlsplit(url).scheme in ('https','http','mailto') else body
  if tag in ('h1','h2','h3','h4','h5','h6'):return '\n\n'+'#'*max(2,int(tag[1]))+' '+body.strip()+'\n\n'
  if tag=='li':return '\n- '+body.strip()+'\n'
  if tag=='blockquote':return '\n\n'+''.join('> '+l+'\n' for l in body.strip().splitlines())+'\n'
  if tag=='pre':return '\n\n```\n'+e.get_text()+'\n```\n\n'
  if tag=='code':return '`'+body+'`'
  if tag=='hr':return '\n\n---\n\n'
  if tag in ('table','thead','tbody','tr','td','th'):
   return f'<{tag}>'+body+f'</{tag}>'
  if tag in ('p','section','div','ul','ol','figure','figcaption'):return '\n\n'+body.strip()+'\n\n' if body.strip() else ''
  return body
 text=''.join(walk(e) for e in soup.children)
 return re.sub(r'\n[ \t]*\n(?:[ \t]*\n)+','\n\n',text).strip()+'\n'

class Browser:
 def __init__(self,cli,profile,session):self.cli=cli;self.profile=profile;self.session=session
 def call(self,*args):
  command=[self.cli]+(['--profile',self.profile] if self.profile else [])+['browser',*args,'--session',self.session]
  r=subprocess.run(command,capture_output=True,text=True,timeout=50)
  try:data=json.loads(r.stdout)
  except Exception:raise RuntimeError('OpenCLI returned invalid output')
  if not data.get('ok'):raise RuntimeError('OpenCLI: '+str(data.get('error',{}).get('code','unknown')))
  return data.get('data')
 def evaluate(self,js):
  data=self.call('eval',js)
  return json.loads(data) if isinstance(data,str) else data
 def close(self):
  try:self.call('close')
  except Exception:print('Warning: browser session cleanup failed; no writes retried',flush=True)

ARTICLE_JS='''JSON.stringify((()=>{const c=document.querySelector('#js_content');if(!c)return null;const clone=c.cloneNode(true);clone.querySelectorAll('script,style,iframe,object,embed,form,input,button').forEach(e=>e.remove());const meta=n=>document.querySelector('meta[property="'+n+'"]')?.content||'';return {title:document.querySelector('#activity-name')?.textContent.trim(),html:clone.innerHTML,text:clone.textContent,date:document.querySelector('#publish_time')?.textContent.trim(),author:document.querySelector('#js_name')?.textContent.trim(),cover:meta('og:image'),description:meta('og:description'),url:meta('og:url')||location.href,images:Array.from(clone.querySelectorAll('img')).map(e=>e.dataset.src||e.src).filter(u=>u&&!u.startsWith('data:')),unsupported:!!c.querySelector('mp-common-videosnap,mpvoice,mpvideo,video,audio,iframe,mp-common-mpaudio')};})())'''

def collect_manifest(browser,account):
 browser.call('open','https://mp.weixin.qq.com/')
 for _ in range(15):
  try:state=browser.evaluate("JSON.stringify({account:document.querySelector('.acount_box-nickname')?.textContent.trim(),menu:!!document.querySelector('#menu_10126')})")
  except RuntimeError:state={}
  if state and state.get('menu'):break
  time.sleep(0.7)
 else:raise RuntimeError('WeChat dashboard unavailable; login needed')
 if state.get('account')!=account:raise ValueError('WeChat account mismatch')
 browser.evaluate("(()=>{document.querySelector('#menu_10126').click();return true})()")
 for _ in range(15):
  try:ready=browser.evaluate("!!Array.from(document.querySelectorAll('button.header_tab')).find(e=>e.textContent.trim()==='文章')")
  except RuntimeError:ready=False
  if ready:break
  time.sleep(0.7)
 else:raise RuntimeError('Article filter unavailable')
 browser.evaluate("(()=>{Array.from(document.querySelectorAll('button.header_tab')).find(e=>e.textContent.trim()==='文章').click();return true})()")
 read_js=r"""JSON.stringify({account:document.querySelector('.acount_box-nickname')?.textContent.trim(),filter:document.querySelector('button.header_tab_active')?.textContent,total:Number(document.body.innerText.match(/发表了\s*(\d+)\s*次文章/)?.[1]),rows:Array.from(document.querySelectorAll('a.weui-desktop-mass-appmsg__title')).map(a=>({title:a.innerText.split('\n')[0],url:(!/[?&](tempkey|token)=/.test(a.href)?a.href:null),status:a.closest('.publish_hover_content')?.innerText.split('\n')[1],kind:'文章'})),next:Array.from(document.querySelectorAll('a')).some(a=>a.innerText==='下一页'&&!a.className.includes('disabled'))})"""
 items=[];seen=set();count=0;total=None
 for page in range(50):
  for _ in range(20):
   try:state=browser.evaluate(read_js)
   except RuntimeError:state=None
   signature=tuple(a['title']+str(a.get('status')) for a in state.get('rows',[])) if state else ()
   if state and state.get('filter')=='文章' and signature and signature not in seen:break
   time.sleep(0.7)
  else:raise RuntimeError('Article pagination did not load or advance')
  if state.get('account')!=account:raise ValueError('Account changed during collection')
  seen.add(signature);count+=len(state['rows']);total=state['total']
  items.extend(a for a in state['rows'] if eligible(a) and a.get('url'))
  print(f'Read long-article page {page+1}',flush=True)
  if not state['next']:break
  browser.evaluate("(()=>{Array.from(document.querySelectorAll('a')).find(a=>a.innerText==='下一页').click();return true})()")
 else:raise RuntimeError('Article pagination limit exceeded')
 if not total or count!=total:raise ValueError('Incomplete article history; no import performed')
 urls=[canonical_url(a['url']) for a in items]
 if len(set(urls))!=len(urls):raise ValueError('Duplicate source article identities')
 return {'complete':True,'filter':'文章','account':account,'pages':len(seen),'total_records':total,'articles':items}

def read_article(browser,url):
 browser.call('open',url)
 for _ in range(15):
  try:a=browser.evaluate(ARTICLE_JS)
  except RuntimeError:a=None
  if a and a.get('title') and a.get('html'):
   if canonical_url(a['url'])!=canonical_url(url):raise ValueError('Article identity mismatch')
   return a
  time.sleep(0.6)
 raise RuntimeError('Public article body unavailable; not imported')

def parse_date(s):
 for fmt in ('%b %d, %Y, %I:%M %p','%Y-%m-%d %H:%M','%Y-%m-%d'):
  try:return datetime.datetime.strptime(s,fmt).date().isoformat()
  except ValueError:pass
 m=re.search(r'(20\d{2})[年/-](\d{1,2})[月/-](\d{1,2})',s)
 if m:return datetime.date(*map(int,m.groups())).isoformat()
 raise ValueError('Unknown publication date; no date guessed')

def download_image(url,directory,index):
 p=urllib.parse.urlsplit(url)
 if p.scheme!='https' or not (p.hostname or '').endswith('.qpic.cn'):raise ValueError('Unexpected image host')
 req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0','Referer':'https://mp.weixin.qq.com/'})
 with urllib.request.urlopen(req,timeout=40) as r:
  content_type=r.headers.get_content_type()
  if not content_type.startswith('image/'):raise ValueError('Image endpoint returned non-image')
  data=r.read(25*1024*1024+1)
 if len(data)>25*1024*1024:raise ValueError('Image too large')
 from PIL import Image
 import io
 image=Image.open(io.BytesIO(data));image.verify()
 image=Image.open(io.BytesIO(data))
 fmt=image.format.lower();ext={'jpeg':'jpg'}.get(fmt,fmt)
 if ext not in ('jpg','png','webp','gif'):raise ValueError('Unsupported image format')
 directory.mkdir(parents=True,exist_ok=True)
 name=f'{index:03d}-{hashlib.sha256(data).hexdigest()[:12]}.{ext}'
 path=directory/name
 if path.exists() and path.read_bytes()!=data:raise ValueError('Image collision')
 path.write_bytes(data)
 return path,image.size

def cover_metadata(article,relative,size):
 updated=dict(article)
 updated.pop('imageSmall',None)
 updated.update(image=relative,imageOriginal=relative,imageWidth=size[0],imageHeight=size[1])
 return updated

def refresh_covers(repo,sources,browser,apply=False):
 import tempfile,shutil
 catalog=repo/'articles.json';data=json.loads(catalog.read_text())
 result={'updated':[],'skipped':[],'excluded':[],'failed':[]}
 for source in sources:
  if not eligible(source):result['excluded'].append(source.get('title',''));continue
  try:
   a=read_article(browser,canonical_url(source['url']))
   existing=find_existing({**source,'title':a['title'],'date':parse_date(a['date'])},data['articles'])
   if not existing:
    result['excluded'].append(source['title']);continue
   if not a['cover']:raise ValueError('No source cover; existing cover retained')
   with tempfile.TemporaryDirectory() as tmp:
    image,size=download_image(a['cover'],Path(tmp),0)
    old=repo/existing.get('image','')
    if old.is_file() and old.read_bytes()==image.read_bytes():
     result['skipped'].append({'id':existing['id'],'title':existing['title']});continue
    relative=Path('images/wechat-covers')/(existing['id']+'-'+image.name)
    updated=cover_metadata(existing,str(relative),size)
    if apply:
     destination=repo/relative;destination.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(image,destination)
     data['articles'][data['articles'].index(existing)]=updated
     temporary=catalog.with_suffix('.json.tmp');temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');temporary.replace(catalog)
    result['updated'].append({'id':existing['id'],'title':existing['title'],'image':str(relative),'sourceUrl':canonical_url(source['url'])})
    print('Cover refreshed: '+existing['title'],flush=True)
  except Exception as exc:
   result['failed'].append({'title':source.get('title',''),'reason':str(exc)})
   print('Cover refresh failed: '+source.get('title','')+' — '+str(exc),flush=True)
 return result

def strip_leading_title(text,title):
 s=re.sub(r'\s+',' ',text or '').strip()
 t=re.sub(r'\s+',' ',title or '').strip()
 if not s or not t:return s
 if s.startswith(t):
  s=s[len(t):].lstrip(' \t:：-—–|｜·•,，。.!！?？;；')
 return s

def truncate_sentence(text,target_len=95,max_first_sentence=120):
 s=re.sub(r'\s+',' ',text or '').strip()
 if not s:return ''
 if len(s)<=target_len and s[-1] in '。！？!?…':return s
 sentences=re.findall(r'[^。！？!?]+[。！？!?]?',s)
 acc=''
 for part in sentences:
  part=part.strip()
  if not part:continue
  if not acc:
   if len(part)<=max_first_sentence:
    acc=part
    if acc[-1] in '。！？!?':
     if len(acc)>=45:return acc
   else:
    break
  elif len(acc)+len(part)<=target_len:
   acc+=part
  else:
   return acc
 if acc:
  return acc if acc[-1] in '。！？!?…' else acc+'…'
 head=s[:max_first_sentence]
 m=None
 for m in re.finditer(r'[，,；;：:、]',head):pass
 if m and m.start()>=30:
  return head[:m.start()].rstrip()+'…'
 return head.rstrip()+'…'

def extract_description(raw_description,body_text,title='',target_len=95):
 raw=strip_leading_title(raw_description,title)
 if raw and 20<=len(raw)<=120 and raw[-1] in '。！？!?…':
  return raw
 body=strip_leading_title(body_text,title)
 return truncate_sentence(body or raw,target_len=target_len)

def category_for(title):
 if re.search(r'MAKE|OPC|FDE',title,re.I):return '一人公司'
 if re.search(r'A股|交易|投资|手续费',title):return '投资悟道'
 if re.search(r'间隔年|成长|通识教育',title):return '自我成长'
 return '随笔'

def import_articles(repo,sources,browser,apply=False):
 catalog_path=repo/'articles.json'
 data=json.loads(catalog_path.read_text());existing=data['articles'];result={'added':[],'skipped':[],'excluded':[],'failed':[]}
 for source in sources:
  if not eligible(source):result['excluded'].append(source.get('title',''));continue
  try:
   url=canonical_url(source['url'])
   found=find_existing(source,existing)
   if found:result['skipped'].append({'title':source['title'],'id':found['id']});continue
   a=read_article(browser,url)
   if a.get('unsupported'):raise ValueError('Embedded audio/video needs manual preservation review')
   date=parse_date(a['date'])
   found=find_existing({**source,'title':a['title'],'date':date},existing)
   if found:result['skipped'].append({'title':a['title'],'id':found['id']});continue
   key='wx-'+hashlib.sha256(url.encode()).hexdigest()[:12]
   relative=Path('articles')/(key+'.md');md_path=repo/relative
   if md_path.exists():raise ValueError('Uncatalogued article path exists; refused overwrite')
   metadata={'id':key,'title':a['title'],'description':extract_description(a.get('description',''),a.get('text',''),a.get('title','')), 'author':a['author'] or source.get('account',''),'date':date,'category':category_for(a['title']),'tags':[],'markdown':str(relative),'sourceUrl':url,'sourcePlatform':'微信公众号','readTime':max(1,math.ceil(len(a['text'])/400))}
   if not apply:result['added'].append(metadata);continue
   assets=repo/'articles'/(key+'.assets');mapping={}
   for i,u in enumerate(dict.fromkeys(a['images']),1):
    path,_=download_image(u,assets,i);mapping[u]=key+'.assets/'+path.name
   md=to_markdown(a['html'],mapping)
   # All nonempty source text nodes must survive conversion (ignore formatting whitespace).
   soup=BeautifulSoup(a['html'],'html.parser')
   for tag in soup(['style','script','iframe','object','embed','form','input','button']):tag.decompose()
   normalize=lambda text:re.sub(r'\s+','',text).replace('\xa0','')
   for text in soup.find_all(string=True):
    if not isinstance(text,Comment) and normalize(str(text)) and normalize(str(text)) not in normalize(md):raise ValueError('Body text failed preservation check')
   if a['cover']:
    cover,size=download_image(a['cover'],assets,0)
    metadata.update(image=str(cover.relative_to(repo)),imageWidth=size[0],imageHeight=size[1])
   body='# '+a['title']+'\n\n'+md+'\n---\n\n[微信公众号原文]('+url+')\n'
   md_path.write_text(body)
   existing.append(metadata)
   # Atomic catalog replacement, so retry recognizes each completed import.
   tmp=catalog_path.with_suffix('.json.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');tmp.replace(catalog_path)
   result['added'].append(metadata)
   print('Imported: '+a['title'],flush=True)
  except Exception as exc:
   result['failed'].append({'title':source.get('title',''),'reason':str(exc)})
   print('Failed: '+source.get('title','')+' — '+str(exc),flush=True)
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--repo',type=Path,default=Path(__file__).resolve().parent.parent)
 p.add_argument('--source',type=Path,required=True,help='Public long-article manifest from the article filter')
 p.add_argument('--refresh-covers',action='store_true',help='Update only existing website covers; never replace article text or add articles')
 p.add_argument('--collect',action='store_true',help='Read complete published long-article history through OpenCLI')
 p.add_argument('--account',help='Exact expected WeChat account name; required for --collect')
 p.add_argument('--opencli',default='opencli');p.add_argument('--profile');p.add_argument('--apply',action='store_true')
 p.add_argument('--report',type=Path,required=True)
 args=p.parse_args()
 browser=Browser(args.opencli,args.profile,'wechat-site-import')
 try:
  if args.collect:
   if not args.account:raise ValueError('--collect requires --account')
   source=collect_manifest(browser,args.account)
   args.source.parent.mkdir(parents=True,exist_ok=True);args.source.write_text(json.dumps(source,ensure_ascii=False,indent=2)+'\n')
  else:source=json.loads(args.source.read_text())
  if not source.get('complete') or source.get('filter')!='文章':raise ValueError('Require a complete article-only manifest')
  result=(refresh_covers if args.refresh_covers else import_articles)(args.repo.resolve(),source['articles'],browser,args.apply)
 finally:browser.close()
 args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
 print(json.dumps({k:len(v) for k,v in result.items()},ensure_ascii=False))
 if result['failed']:raise SystemExit(1)
if __name__=='__main__':main()
