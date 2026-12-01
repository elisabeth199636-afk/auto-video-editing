"""15s component QA with conspicuously labeled LOCAL fixtures, not news/posts."""
import argparse,re
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from .browser import capture_news,capture_x
from .store import Store,now,write
from .demo import Renderer
from .components import load_tokens
from .integration import attach

def main():
    p=argparse.ArgumentParser();p.add_argument('--task',type=Path,required=True);p.add_argument('--suffix',default='');args=p.parse_args();task=args.task.resolve()
    if not re.fullmatch(r'[A-Za-z0-9_-]{0,24}',args.suffix):raise ValueError('invalid_output_suffix')
    suffix=('_'+args.suffix) if args.suffix else ''
    video=task/('09_Storyboard/15秒三组件测试_非真实新闻推文'+suffix+'.mp4');sheet_path=task/('09_Storyboard/三组件本地测试_非真实新闻'+suffix+'.png')
    if video.exists() or sheet_path.exists():raise FileExistsError('Existing component exports protected')
    store=Store(task/'06_Graphics/component-fixtures')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True);context=browser.new_context(viewport={'width':900,'height':900},device_scale_factor=2);page=context.new_page()
        page.set_content('<html><style>body{font:24px sans-serif}article{width:650px}</style><main><article><h1>组件测试，不是真实新闻</h1><p>这张图片来自本地测试页面。用于检查 DOM 高亮、截图显示与信息卡动效，不能当成任何媒体报道。所有文字为测试数据，不包含真实新闻主张。</p></article></main></html>')
        news,d=store.allocate('https://example.invalid/local-test','news_screenshot');capture_news(page,news,d,['组件测试','DOM 高亮']);news.update(publisher='LOCAL TEST ONLY',capture_origin='local_test_fixture',published_at=None);store.save(news)
        page.set_content('<html><style>body{font:24px sans-serif}article{width:650px;padding:24px;border:1px solid #ccc}p{line-height:1.6}</style><article data-testid="tweet"><div data-testid="User-Name"><div>LOCAL TEST ONLY · 非真实用户</div><div>@local_fixture</div></div><a href="/local_fixture/status/10001"><time datetime="2000-01-02T00:00:00Z">TEST DATE · 非真实发布时间</time></a><div data-testid="tweetText"><p>这是本地组件测试页，不是真实X推文。</p><p>用于检查卡片入场、关键词高亮与轻微透视。没有真实作者、互动数量或媒体背书。</p></div></article></html>')
        tweet,d=store.allocate('https://example.invalid/local-test/status/10001','x_screenshot');capture_x(page,tweet,d,['关键词高亮']);tweet['capture_origin']='local_test_fixture';store.save(tweet)
        context.close();browser.close()
    for a in [news,tweet]:
        store.approve(a['asset_id'],{'permission_verified':True,'basis_url':'local-source:news_evidence/lab.py','license_type':'original explicit test fixture','reviewed_at':now(),'reviewed_by':'fixture authoring script','allowed_views':[v['view_id'] for v in a['views']],'conditions':'必须标明本地测试、非真实新闻或推文，不得冒充真实证据。','commercial_use_allowed':True})
    scenes=[];cues=[];bindings=[]
    for i,(a,name,view) in enumerate([(news,'NewsHighlight','title'),(tweet,'TweetCard','post'),(news,'NewsCollage','title')],1):
        text='本地组件测试，不是真实新闻或X推文。';start=(i-1)*5;title={'NewsHighlight':'原文高亮测试','TweetCard':'截图透视与入场测试','NewsCollage':'多卡片组合测试'}[name]
        scenes.append({'scene':i,'start':start,'end':start+5,'title':title,'narration':text});cues.append({'id':i,'scene':i,'start':start,'end':start+5,'text':text})
        b={'scene_id':i,'narration':text,'start_time':start,'end_time':start+5,'asset_id':a['asset_id'],'source_url':a['source_url'],'evidence_text':a['title'] if name!='TweetCard' else '本地组件测试页','relevance_score':1,'context_verified':True,'animation_type':name,'view_id':view,'display_title':title,'highlight_regions':[],'fallback_asset':'original_summary'}
        if name=='NewsCollage':b.update(asset_ids=[news['asset_id'],tweet['asset_id']],view_ids=['title','post'])
        bindings.append(b)
    story={'duration':15,'durationInFrames':450,'fps':30,'scenes':scenes,'cues':cues,'timingSource':'local fixture visual clock'}
    labels={'tag':'COMPONENT / TEST ONLY','heading':'本地测试页面 · 非真实新闻或X推文','source':'本片仅为组件测试，不可作为新闻证据','credit':'页面由本地脚本生成，无作者或媒体背书','status':'测试数据 · 无配音 · 15秒'}
    renderer=attach(Renderer(story,load_tokens(),labels),store,bindings,enabled=True)
    renderer.export_comment='本地组件测试；非真实新闻/推文；测试日期和账号均为明确夹具'
    sheet=Image.new('RGB',(972,576))
    for i in range(3):
        image=renderer.frame(i*5+2.8);image.thumbnail((324,576));sheet.paste(image,(i*324,0))
    sheet.save(sheet_path)
    report=renderer.encode(video)
    write(task/('09_Storyboard/component-test-report'+suffix+'.json'),{'render':report,'sources':'local test pages only','real_X_access_claimed':False,'bindings':bindings});print(report)

if __name__=='__main__':main()
