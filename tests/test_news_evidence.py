import json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from news_evidence.store import Store,sha,clean_url
from news_evidence.components import Components,load_tokens,perspective
from news_evidence.integration import attach,detach,Enhancer,validate_bindings
from news_evidence.video import enhance_video,audio_hash,probe
from news_production.render import FF

def fixture(store):
    a,d=store.allocate('https://example.invalid/evidence','news_screenshot')
    Image.new('RGB',(700,200),'white').save(d/'title.png')
    a.update(title='OWN TEST EVIDENCE',publisher='LOCAL FIXTURE',evidence_text='A real DOM fixture contains this evidence.',capture_verified=True,capture_status='captured',summary='测试摘要，非真实新闻。',summary_verified=True)
    a['views']=[{'view_id':'title','file':a['local_path']+'/title.png','width':700,'height':200,'sha256':sha(d/'title.png'),'coordinate_space':'view_pixels','highlight_regions':[{'keyword':'TEST','x':10,'y':10,'width':50,'height':20,'coordinate_space':'view_pixels'}]}]
    return store.save(a)

def receipt(views=('title',)):
    return {'permission_verified':True,'basis_url':'https://example.invalid/own-fixture-license','license_type':'original local test fixture','reviewed_at':'2026-12-01','reviewed_by':'local_test','allowed_views':list(views),'conditions':'isolated automated test, not news','commercial_use_allowed':True}

def binding(asset):
    return {'scene_id':1,'narration':'测试用旁白，不是真实新闻','start_time':0,'end_time':2,'asset_type':'news_screenshot','asset_id':asset['asset_id'],'source_url':asset['source_url'],'evidence_text':'OWN TEST EVIDENCE','relevance_score':1,'context_verified':True,'source_start_time':None,'source_end_time':None,'highlight_regions':[],'animation_type':'NewsHighlight','rights_status':asset['usage_status'],'fallback_asset':'original_summary','view_id':'title','display_title':'本地组件测试'}

class EvidenceCase(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.store=Store(self.tmp.name);self.asset=fixture(self.store);self.b=binding(self.asset)
    def tearDown(self):self.tmp.cleanup()
    def test_source_attribution_does_not_approve_rights(self):
        self.assertFalse(self.store.can_publish(self.asset,'title'))
        c=Components(self.store);image,_=c.image(self.asset,'title');self.assertIsNone(image)
        self.assertEqual(c.decisions[0]['action'],'original_summary')
    def test_receipt_scope_and_integrity_are_enforced(self):
        self.store.approve(self.asset['asset_id'],receipt())
        self.assertTrue(self.store.can_publish(self.asset,'title'));self.assertFalse(self.store.can_publish(self.asset,'original-page'))
        Image.new('RGB',(700,200),'red').save(self.store.path(self.asset['views'][0]['file']))
        self.assertFalse(self.store.can_publish(self.asset,'title'))
    def test_incomplete_or_noncommercial_receipt_not_public(self):
        with self.assertRaises(ValueError):self.store.approve(self.asset['asset_id'],{'permission_verified':True})
        r=receipt();r['commercial_use_allowed']=False;self.store.approve(self.asset['asset_id'],r)
        self.assertFalse(self.store.can_publish(self.asset,'title'))
    def test_capture_must_be_verified(self):
        self.asset['capture_verified']=False;self.store.save(self.asset)
        with self.assertRaises(ValueError):self.store.approve(self.asset['asset_id'],receipt())
    def test_weak_or_unmatched_evidence_preserves_original(self):
        original=Image.new('RGB',(1080,1920),'#333333')
        for override in [{'relevance_score':.2},{'context_verified':False},{'evidence_text':'unrelated article'}]:
            engine=Enhancer(self.store,[{**self.b,**override}]);self.assertIs(engine.apply(original,1),original)
    def test_disabled_and_detached_renderer_are_identical(self):
        class R:
            def frame(self,t,mode='motion'):return Image.new('RGB',(1080,1920),'#333333')
        r=R();original=r.frame(1).tobytes();attach(r,self.store,[self.b]);self.assertEqual(r.frame(1).tobytes(),original)
        attach(r,self.store,[self.b],enabled=True);self.assertNotEqual(r.frame(1).tobytes(),original)
        detach(r);self.assertEqual(r.frame(1).tobytes(),original)
    def test_render_failure_returns_exact_original_once_logged(self):
        engine=Enhancer(self.store,[self.b]);im=Image.new('RGB',(1080,1920),'white')
        with patch.object(engine.components,'render',side_effect=RuntimeError('injected')):
            self.assertIs(engine.apply(im,1),im);self.assertIs(engine.apply(im,1.5),im)
        self.assertEqual(engine.fallbacks,{1});self.assertEqual(len((self.store.root/'events.jsonl').read_text().splitlines()),1)
    def test_failed_capture_has_explicit_summary_fallback_without_fake_metadata(self):
        self.asset.update(capture_status='failed',capture_verified=False,author=None,published_at=None,summary=None,summary_verified=False,views=[],evidence_text='',title=None);self.store.save(self.asset)
        im=Image.new('RGB',(1080,1920),'#345678');engine=Enhancer(self.store,[self.b])
        self.assertNotEqual(engine.apply(im,1).tobytes(),im.tobytes());self.assertIsNone(self.asset['author']);self.assertIsNone(self.asset['published_at'])
    def test_subtitle_region_is_not_touched(self):
        im=Image.new('RGB',(1080,1920),'#345678');after=Enhancer(self.store,[self.b]).apply(im,1)
        self.assertEqual(im.crop((0,1395,1080,1920)).tobytes(),after.crop((0,1395,1080,1920)).tobytes())
    def test_highlight_does_not_modify_capture_bytes(self):
        self.store.approve(self.asset['asset_id'],receipt());c=Components(self.store);im,view=c.image(self.asset,'title');before=sha(self.store.path(view['file']))
        marked=c.marked_image(im,view,self.b,2);self.assertNotEqual(marked.tobytes(),im.tobytes());self.assertEqual(before,sha(self.store.path(view['file'])))
    def test_three_components_and_perspective_render(self):
        self.store.approve(self.asset['asset_id'],receipt());c=Components(self.store)
        for name in ['NewsHighlight','TweetCard','NewsCollage']:
            b={**self.b,'animation_type':name,'view_id':'title','view_ids':['title']}
            self.assertEqual(c.render(b,1).size,(820,940))
        self.assertEqual(perspective(Image.new('RGBA',(200,300),'white'),4).size,(200,300))
    def test_tweet_paragraphs_reveal_at_configured_times_without_editing_source(self):
        view=self.asset['views'][0];path=self.store.path(view['file']);image=Image.new('RGB',(700,200),'white');draw=ImageDraw.Draw(image)
        draw.rectangle((30,40,400,70),fill='black');draw.rectangle((30,120,400,150),fill='black');image.save(path);view['sha256']=sha(path)
        view['paragraph_regions']=[{'text':'first','regions':[{'x':30,'y':40,'width':371,'height':31}]},{'text':'second','regions':[{'x':30,'y':120,'width':371,'height':31}]}]
        self.store.save(self.asset);self.store.approve(self.asset['asset_id'],receipt());tokens=load_tokens();tokens['perspective_degrees']=0
        c=Components(self.store,tokens);b={**self.b,'animation_type':'TweetCard','paragraph_reveal_times':[0,3]};original=sha(path)
        self.assertNotEqual(c.render(b,2).tobytes(),c.render(b,4).tobytes());self.assertEqual(original,sha(path))
    def test_bad_clock_and_overlap_rejected(self):
        with self.assertRaises(ValueError):validate_bindings([{**self.b,'end_time':-1}])
        with self.assertRaises(ValueError):validate_bindings([self.b,self.b])
    def test_url_and_store_paths_are_bounded(self):
        self.assertEqual(clean_url('https://twitter.com/name/status/12345?s=20'),'https://x.com/name/status/12345')
        for value in ['file:///etc/passwd','https://user:pass@example.com','javascript:alert(1)','http://localhost']:
            with self.assertRaises(ValueError):clean_url(value)
        with self.assertRaises(ValueError):self.store.path('../outside.png')
    def test_local_import_keeps_source_and_requires_review(self):
        source=self.store.path(self.asset['views'][0]['file']);a=self.store.import_screenshot('https://x.com/fixture/status/12345',source)
        self.assertEqual(a['usage_status'],'reference_only');self.assertFalse(a['capture_verified']);self.assertFalse(self.store.can_publish(a,'manual'))
    def test_postprocessor_preserves_audio_packets_and_original_file(self):
        source=self.store.root/'test-audio-base.mp4';target=self.store.root/'test-enhanced.mp4'
        subprocess.run([FF,'-v','error','-f','lavfi','-i','color=c=black:s=1080x1920:r=30:d=1','-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=1','-c:v','libx264','-preset','ultrafast','-threads','2','-pix_fmt','yuv420p','-c:a','aac','-shortest',str(source)],check=True)
        before=sha(source);result=enhance_video(source,target,self.store,[self.b],enabled=True)
        self.assertEqual(result['status'],'enhanced',result);self.assertEqual(before,sha(source));self.assertEqual(audio_hash(source),audio_hash(target))
        untouched=self.store.root/'disabled.mp4';self.assertEqual(enhance_video(source,untouched,self.store,[self.b])['status'],'disabled');self.assertFalse(untouched.exists())
        with patch('news_evidence.video.Enhancer',side_effect=RuntimeError('injected_module_failure')):
            failed=enhance_video(source,self.store.root/'failed.mp4',self.store,[self.b],enabled=True)
        self.assertEqual(failed['video'],str(source));self.assertEqual(failed['status'],'fallback_original');self.assertEqual(before,sha(source))

if __name__=='__main__':unittest.main()
