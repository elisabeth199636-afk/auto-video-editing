"""Explicit local DOM fixtures, never presented as real news/X content."""
import json,tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from playwright.sync_api import sync_playwright
from news_evidence.store import Store
from news_evidence.browser import capture_news,capture_x

def main():
    checks=[]
    with tempfile.TemporaryDirectory(prefix='nee-browser-fixtures-') as directory,sync_playwright() as pw:
        store=Store(directory);browser=pw.chromium.launch(channel='chrome',headless=True)
        context=browser.new_context(viewport={'width':900,'height':850},device_scale_factor=2);page=context.new_page()
        html='''<html><style>body{font:24px Arial}article{width:600px}p{line-height:1.5}</style><script type="application/ld+json">{"@type":"NewsArticle","headline":"LOCAL TEST NOT NEWS","datePublished":"2000-01-02","author":{"name":"TEST FIXTURE"},"publisher":{"name":"LOCAL TEST"}}</script><main><article><h1>LOCAL TEST NOT NEWS</h1><p>This is a local test paragraph about cloud <strong>avoidance</strong>, not a real science report. It contains enough original test text to exercise DOM geometry.</p><p>This paragraph mentions only a common topic and is not used as real evidence.</p></article></main></html>'''
        html=html.replace('p{line-height:1.5}','p{line-height:1.5}h1{font-size:48px;line-height:36px}')
        page.set_content(html);a,d=store.allocate('https://example.invalid/local-fixture','news_screenshot');capture_news(page,a,d,['cloud avoidance','TEST'])
        view=next(v for v in a['views'] if v.get('highlight_regions'))
        assert 1.98<=view['width']/view['bounds_document_css']['width']<=2.02
        assert all(r['method']=='DOM_Range' and r['coordinate_space']=='view_pixels' for r in view['highlight_regions'])
        assert a['published_at']=='2000-01-02' and a['author']=='TEST FIXTURE';checks.append('news JSON-LD, cross-node Range and 2x coordinates')
        assert any(r['keyword']=='cloud avoidance' for v in a['views'] for r in v['highlight_regions'])
        title=next(v for v in a['views'] if v['view_id']=='title');assert title['highlight_regions'] and all(r['x']>=0 and r['y']>=0 for r in title['highlight_regions']);checks.append('tight headline line-height keeps clipped keyword coordinates')
        from news_evidence.browser import DOM
        page.set_content('<main><p>air and said contain letters, but are not the AI token.</p></main>')
        regions=page.evaluate(DOM,{'keywords':['AI']});assert len(regions)==1;checks.append('AI whole-token match excludes air/said')
        page.set_content(html.replace('"@type":"NewsArticle"','"@type":"NewsArticle","isAccessibleForFree":false'))
        blocked,bd=store.allocate('https://example.invalid/paywall-fixture','news_screenshot')
        try:capture_news(page,blocked,bd,['cloud'])
        except RuntimeError as e:assert str(e)=='paywall_detected'
        else:raise AssertionError('paywall not rejected')
        checks.append('paywall stops extraction')
        for name,extra,text in [('ordinary','','<p>Local fixture first paragraph.</p><p>Local fixture second paragraph.</p>'),('image','<div data-testid="tweetPhoto"><svg width="100" height="40"><text y="20">TEST IMAGE</text></svg></div>','Local fixture with image.'),('quote','<section><div data-testid="tweetText">QUOTED LOCAL TEST ONLY</div></section>','Local fixture with quote.'),('long','','Long local fixture, not real X content. '*80)]:
            page.set_content('<article data-testid="tweet" style="width:600px;font:22px Arial"><div data-testid="User-Name">LOCAL TEST ONLY\n@fixture_test</div><a href="/fixture_test/status/10001"><time datetime="2000-01-02T00:00:00Z">TEST TIME</time></a><div data-testid="tweetText">'+text+'</div>'+extra+'</article>')
            a,d=store.allocate('https://x.com/fixture_test/status/10001','x_screenshot');a['capture_origin']='local_test_fixture';capture_x(page,a,d,['fixture'])
            assert a['author']=='LOCAL TEST ONLY' and a['account']=='@fixture_test' and a['published_at']=='2000-01-02T00:00:00Z'
            assert a['interaction_counts'] is None and a['views'][0]['height']>0
            if name=='quote':assert a['quoted_text']==['QUOTED LOCAL TEST ONLY']
            if name=='image':assert a['media_count']==1
            if name=='ordinary':assert len(a['views'][0]['paragraph_regions'])==2
            checks.append('X DOM '+name+' fixture')
        context.close();browser.close()
    print(json.dumps({'passed':checks,'remote_requests':0,'real_X_access_claimed':False},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
