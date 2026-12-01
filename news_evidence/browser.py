"""Actual Chromium screenshots, visible DOM extraction and geometric highlights."""
import json,re,os
from pathlib import Path
from urllib.parse import urlsplit
from .store import clean_url,sha,write

DOM=Path(__file__).with_name('dom.js').read_text()
CHROME='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

def article_metadata(page):
    return page.evaluate('''() => {
      const meta=(...keys)=>{for(const key of keys){const e=document.querySelector(`meta[property="${key}"],meta[name="${key}"]`);if(e?.content)return e.content;}return null;};
      const articles=[];const walk=v=>{if(!v||typeof v!=="object")return;if(Array.isArray(v)){v.forEach(walk);return;}if([].concat(v['@type']||[]).some(t=>/Article|Posting/.test(t)))articles.push(v);if(v['@graph'])walk(v['@graph']);};
      for(const el of document.querySelectorAll('script[type="application/ld+json"]'))try{walk(JSON.parse(el.textContent));}catch{}
      const a=articles[0]||{};const names=v=>[].concat(v||[]).map(x=>typeof x==='string'?x:x.name).filter(Boolean).join(', ')||null;
      return {title:document.querySelector('h1')?.innerText||a.headline||meta('og:title')||document.title,
        publisher:a.publisher?.name||meta('og:site_name'),author:names(a.author)||meta('author'),
        published_at:a.datePublished||meta('article:published_time','datePublished','date')||document.querySelector('time[itemprop="datePublished"],time.published,time.entry-date.published')?.getAttribute('datetime')||null,
        modified_at:a.dateModified||meta('article:modified_time'),paywalled:a.isAccessibleForFree===false||String(a.isAccessibleForFree).toLowerCase()==='false',
        canonical_url:document.querySelector('link[rel="canonical"]')?.href||location.href,metadata_origin:'JSON-LD/meta/visible_DOM'};
    }''')

def first_visible(page,selectors):
    for selector in selectors:
        for locator in page.locator(selector).all():
            if locator.is_visible():return locator
    return None

def capture_view(page,locator,asset,directory,view_id,keywords):
    locator.scroll_into_view_if_needed(timeout=8000)
    page.wait_for_timeout(150)
    # Element screenshot uses device scale; geometry is sampled after scrolling.
    target=directory/(view_id+'.png');locator.screenshot(path=str(target),scale='device',timeout=15000)
    bounds=locator.evaluate('(e)=>{const r=e.getBoundingClientRect();return {x:r.x+scrollX,y:r.y+scrollY,width:r.width,height:r.height};}')
    absolute=locator.evaluate('(el,args)=>('+DOM+')({root:el,keywords:args})',keywords)
    from PIL import Image
    with Image.open(target) as im:width,height=im.size
    sx=width/bounds['width'];sy=height/bounds['height'];regions=[]
    for r in absolute:
        x=(r['x']-bounds['x'])*sx;y=(r['y']-bounds['y'])*sy
        w=r['width']*sx;h=r['height']*sy
        # Range line boxes can extend above a tight h1 line-height. Intersect
        # with the actual capture instead of dropping a visible headline word.
        left,top,right,bottom=max(0,x),max(0,y),min(width,x+w),min(height,y+h)
        if right>left and bottom>top:
            regions.append({'keyword':r['keyword'],'x':left,'y':top,'width':right-left,'height':bottom-top,'coordinate_space':'view_pixels','method':'DOM_Range','clipped_to_view':left!=x or top!=y or right!=x+w or bottom!=y+h})
    view={'view_id':view_id,'file':asset['local_path']+'/'+target.name,'width':width,'height':height,'sha256':sha(target),'bounds_document_css':bounds,'device_scale_factor':2,'coordinate_space':'view_pixels','highlight_regions':regions}
    # A transparent presentation copy is derived without changing the raw capture.
    with Image.open(target) as im:
        from PIL import ImageDraw
        card=im.convert('RGBA');mask=Image.new('L',card.size,0);ImageDraw.Draw(mask).rounded_rectangle((0,0,width-1,height-1),radius=min(28,width//20),fill=255);card.putalpha(mask);card.save(directory/(view_id+'-card.png'))
    view['card_file']=asset['local_path']+'/'+view_id+'-card.png'
    return view

def capture_news(page,asset,directory,keywords,max_paragraphs=4):
    meta=article_metadata(page)
    if meta.pop('paywalled'):raise RuntimeError('paywall_detected')
    asset.update(meta)
    root=first_visible(page,['article','[itemprop="articleBody"]','main','[role="main"]'])
    title=first_visible(page,['main h1','article h1','h1'])
    if title is None or root is None:raise RuntimeError('article_dom_not_found')
    asset['views'].append(capture_view(page,title,asset,directory,'title',keywords))
    paragraphs=[]
    for locator in root.locator('p').all():
        if not locator.is_visible():continue
        value=locator.inner_text().strip()
        if len(value)<45 or locator.evaluate('(e)=>!!e.closest("nav,footer,aside")'):continue
        paragraphs.append((locator,value))
    if not paragraphs:raise RuntimeError('visible_article_text_not_found')
    asset['evidence_text']='\n\n'.join(p[1] for p in paragraphs)
    # Rare facts (a number/date) must not be crowded out by a repeated keyword.
    frequency={k:sum(k.lower() in value.lower() for _,value in paragraphs) for k in keywords}
    ranked=sorted(enumerate(paragraphs),key=lambda row:(-sum(1/max(1,frequency[k]) for k in keywords if k.lower() in row[1][1].lower()),row[0]))[:max_paragraphs]
    for index,(locator,value) in ranked:
        view=capture_view(page,locator,asset,directory,'paragraph-'+str(index),keywords);view['evidence_text']=value;asset['views'].append(view)
    # Optional extraction backend only; DOM remains authoritative for screenshots.
    asset['text_extractor']='visible_DOM'
    try:
        import trafilatura
        extracted=trafilatura.extract(page.content(),output_format='json',with_metadata=True)
        if extracted:write(directory/'trafilatura.json',json.loads(extracted));asset['optional_extractor']='trafilatura'
    except ImportError:asset['optional_extractor']='not_installed_not_required'
    except Exception as error:asset['optional_extractor']='failed_'+type(error).__name__;asset['notes'].append('Optional extractor failed; valid visible DOM text retained.')
    asset.update(capture_status='captured',capture_verified=True)

def capture_x(page,asset,directory,keywords):
    status_id=urlsplit(asset['source_url']).path.split('/status/')[1]
    page.locator('article[data-testid="tweet"]').first.wait_for(state='visible',timeout=20000)
    root=None;time_locator=None
    for candidate in page.locator('article[data-testid="tweet"]').all():
        for stamp in candidate.locator('time').all():
            href=stamp.evaluate('(e)=>e.closest("a")?.getAttribute("href")||""')
            if re.search(r'/status/'+re.escape(status_id)+r'(?:$|[/?])',href):root=candidate;time_locator=stamp;break
        if root is not None:break
    if root is None:raise RuntimeError('target_x_post_not_visible')
    more=root.locator('[data-testid="tweet-text-show-more-link"]')
    if more.count() and more.first.is_visible():more.first.click();page.wait_for_timeout(500)
    body=root.locator('[data-testid="tweetText"]').first
    if not body.count():raise RuntimeError('x_post_text_not_visible')
    user=root.locator('[data-testid="User-Name"]').first
    identity=user.inner_text() if user.count() else ''
    handles=list(re.finditer(r'@[A-Za-z0-9_]+',identity));handle=handles[-1] if handles else None
    display=identity[:handle.start()].strip(' \n·') if handle else ''
    names=[x.strip() for x in display.split('\n') if x.strip() and x.strip()!='·']
    published=time_locator.get_attribute('datetime')
    if not handle or not names or not published:raise RuntimeError('x_author_or_timestamp_unverified')
    asset.update(title=names[0]+' · X',publisher='X',author=names[0],account=handle.group(),published_at=published,evidence_text=body.inner_text(),capture_status='captured',capture_verified=True)
    asset['views'].append(capture_view(page,root,asset,directory,'post',keywords))
    asset['views'][0]['evidence_text']=asset['evidence_text']
    view=asset['views'][0];bounds=view['bounds_document_css'];sx=view['width']/bounds['width'];sy=view['height']/bounds['height']
    paragraphs=[p.strip() for p in re.split(r'\n+',asset['evidence_text']) if p.strip()];view['paragraph_regions']=[]
    for paragraph in paragraphs:
        boxes=body.evaluate('(el,args)=>('+DOM+')({root:el,keywords:args})',[paragraph]);regions=[]
        for r in boxes:
            left=max(0,(r['x']-bounds['x'])*sx);top=max(0,(r['y']-bounds['y'])*sy)
            right=min(view['width'],(r['x']+r['width']-bounds['x'])*sx);bottom=min(view['height'],(r['y']+r['height']-bounds['y'])*sy)
            if right>left and bottom>top:regions.append({'x':left,'y':top,'width':right-left,'height':bottom-top,'coordinate_space':'view_pixels','method':'DOM_Range'})
        if regions:view['paragraph_regions'].append({'text':paragraph,'regions':regions})
    asset['quoted_text']=[x.inner_text() for x in root.locator('[data-testid="tweetText"]').all()[1:]]
    asset['media_count']=root.locator('[data-testid="tweetPhoto"]').count()
    asset['interaction_counts']=None # Screenshot retains visible counts; never invent metrics.
    asset['text_extractor']='visible_X_DOM'

def collect(store,url,kind='news',keywords=(),summary=None,summary_verified=False,storage_state=None,allow_local=False):
    url=clean_url(url,allow_local)
    if kind not in ['news','x']:raise ValueError('unknown_capture_kind')
    if kind=='x' and urlsplit(url).hostname!='x.com' and not allow_local:raise ValueError('x_source_domain_required')
    asset,directory=store.allocate(url,'x_screenshot' if kind=='x' else 'news_screenshot')
    if summary:
        asset['summary']=summary;asset['summary_verified']=summary_verified is True
    stage='browser_launch'
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            safe_env={k:v for k,v in os.environ.items() if k!='VOLCENGINE_TTS_API_KEY'}
            browser=pw.chromium.launch(channel='chrome',headless=True,env=safe_env)
            context=browser.new_context(viewport={'width':1100,'height':1000},device_scale_factor=2,locale='en-US',storage_state=storage_state)
            try:
                page=context.new_page();stage='navigation_and_access';response=page.goto(url,wait_until='domcontentloaded',timeout=30000)
                asset['final_url']=page.url;asset['http_status']=response.status if response else None
                if response and response.status>=400:raise RuntimeError('http_'+str(response.status))
                page.wait_for_timeout(1300)
                text=page.locator('body').inner_text(timeout=5000).lower()
                if any(x in text[:6000] for x in ['verify you are human','checking your browser','access denied','just a moment...']):raise RuntimeError('access_challenge_detected')
                if first_visible(page,['[aria-modal="true"]','dialog[open]','[data-testid="paywall"]','[data-paywall="true"]','.paywall-modal','.paywall-overlay']) is not None:raise RuntimeError('visible_access_or_consent_dialog')
                height=page.evaluate('document.documentElement.scrollHeight')
                if height<=18000:page.screenshot(path=str(directory/'original-page.png'),full_page=True,scale='device',timeout=20000);asset['original_extent']='full_page'
                else:page.screenshot(path=str(directory/'original-page.png'),scale='device');asset['original_extent']='initial_viewport_page_too_tall'
                asset['original_screenshot']=asset['local_path']+'/original-page.png';asset['original_sha256']=sha(directory/'original-page.png')
                stage='visible_dom_capture'
                if kind=='x':capture_x(page,asset,directory,list(keywords))
                else:capture_news(page,asset,directory,list(keywords))
                asset['dom_highlights']=page.evaluate(DOM,{'keywords':list(keywords)})
                if allow_local:asset['capture_origin']='local_test_fixture'
                # Never serialize cookies or browser storage/auth state.
                write(directory/'visible-text.txt',asset['evidence_text'])
            finally:context.close();browser.close()
        store.log(asset['asset_id'],'capture_complete',kind=kind,views=len(asset['views']))
    except Exception as error:
        network=re.search(r'net::(ERR_[A-Z_]+)',str(error))
        code=network.group(1) if network else (str(error) if isinstance(error,RuntimeError) and re.fullmatch(r'[a-z_0-9]+',str(error)) else 'browser_'+type(error).__name__)
        asset.update(capture_status='failed',capture_verified=False,error_code=code,failure_stage=stage)
        asset['notes'].append('Source unavailable or incomplete; do not present generated cards as screenshots.')
        store.log(asset['asset_id'],code,kind=kind,failure_stage=stage)
    return store.save(asset)
