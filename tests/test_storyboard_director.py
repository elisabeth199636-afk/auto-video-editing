import copy,json,tempfile,threading,unittest,urllib.request,urllib.error,subprocess
from pathlib import Path
from unittest.mock import patch
from storyboard_director import plan,validate,read_srt,Project
from storyboard_director.rendering import render_shot,render_all,optional_existing,probe,shot_key,palette
from storyboard_director.project import digest
from storyboard_director.server import serve
from tts2_extension.client import FF

def timeline():
    return {'title':'TEST','duration':9,'width':270,'height':480,'fps':30,'timingSource':'official_test_fixture_NOT_live_TTS','cues':[
      {'id':1,'start':.2,'end':2,'text':'发生了什么？'},
      {'id':2,'start':2.2,'end':4,'text':'官方发布了新产品。'},
      {'id':3,'start':4.3,'end':6,'text':'数据增长了20%。'},
      {'id':4,'start':6.4,'end':8.7,'text':'最后记住这个结论。'}]}

class DirectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.p=Project.create(self.root/'p',timeline(),'TEST ONLY')
    def tearDown(self):self.tmp.cleanup()
    def test_contiguous_semantic_shots_keep_every_caption(self):
        b=self.p.board;validate(b)
        self.assertEqual([i for s in b['shots'] for i in s['cue_ids']],['1','2','3','4'])
        self.assertEqual(b['shots'][0]['start_time'],0);self.assertEqual(b['shots'][-1]['end_time'],9)
        self.assertGreater(len(set(round(s['duration'],2) for s in b['shots'])),1)
    def test_reading_clock_and_mismatched_script_rejected(self):
        t=timeline();t['timingSource']='editorial_reading_NOT_audio_alignment'
        with self.assertRaises(ValueError):plan(t)
        with self.assertRaises(ValueError):plan(timeline(),script='另一篇文稿')
    def test_srt_preserves_irregular_actual_times(self):
        p=self.root/'test.srt';p.write_text('1\n00:00:00,240 --> 00:00:01,373\n原始字幕。\n\n2\n00:00:02,175 --> 00:00:03,270\n结束。\n')
        rows=read_srt(p);self.assertEqual(rows[0]['start'],.24);self.assertEqual(rows[1]['end'],3.27)
    def test_overlap_gap_and_fake_narration_rejected(self):
        for field,value in [('start_time',.5),('narration','错误改写'),('end_time',float('nan'))]:
            b=copy.deepcopy(self.p.board);b['shots'][0][field]=value
            with self.assertRaises(ValueError):validate(b)
    def test_lock_regenerate_and_edit_do_not_change_other_shots(self):
        first=self.p.board['shots'][0]['shot_id'];self.p.edit(first,{'locked':True});old=copy.deepcopy(self.p.board['shots'][0])
        with self.assertRaises(ValueError):self.p.edit(first,{'overlay_text':'不能改'})
        self.p.regenerate();self.assertEqual(old,self.p.board['shots'][0])
    def test_single_edit_only_changes_selected_shot(self):
        before=copy.deepcopy(self.p.board['shots']);self.p.edit(before[1]['shot_id'],{'overlay_text':'新标题'})
        self.assertEqual(before[0],self.p.board['shots'][0]);self.assertNotEqual(before[1],self.p.board['shots'][1])
    def test_stale_edits_cannot_overwrite_newer_review(self):
        self.p.edit('S001',{'overlay_text':'新标题'},1)
        with self.assertRaises(ValueError):self.p.edit('S001',{'overlay_text':'旧窗口'},1)
    def test_chat_plan_import_cannot_move_audio_or_locked_shots(self):
        p=copy.deepcopy(self.p.board);p['shots'][0]['overlay_text']='聊天模型规划的标题';self.p.import_plan(p)
        self.assertEqual(self.p.board['planner'],'chat_import_validated')
        self.p.edit('S001',{'locked':True});p=copy.deepcopy(self.p.board);p['shots'][0]['overlay_text']='越过锁定'
        with self.assertRaises(ValueError):self.p.import_plan(p)
        p=copy.deepcopy(self.p.board);p['shots'][-1]['end_time']+=1
        with self.assertRaises(ValueError):self.p.import_plan(p)
    def test_ui_preview_urls_do_not_change_cache_key(self):
        s=self.p.board['shots'][0];key=shot_key(self.p.board,s,palette(self.p));s=copy.deepcopy(s);s.update(thumbnail_url='/test.jpg',video_url='/test.mp4')
        self.assertEqual(key,shot_key(self.p.board,s,palette(self.p)))
    def test_layout_property_changes_actual_composition(self):
        from motion_templates import Templates
        s=copy.deepcopy(self.p.board['shots'][0]);s.update(template_id='T08',layout='stacked')
        painter=Templates();a=painter.frame(self.p.board,s,1);s['layout']='split';b=painter.frame(self.p.board,s,1)
        self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_undo_redo_preserve_history(self):
        old=self.p.board['shots'][0]['overlay_text'];self.p.edit('S001',{'overlay_text':'修改'})
        self.p.undo();self.assertEqual(self.p.board['shots'][0]['overlay_text'],old)
        self.p.redo();self.assertEqual(self.p.board['shots'][0]['overlay_text'],'修改')
        self.assertEqual(len(list((self.p.root/'versions').glob('*.json'))),4)
    def test_boundary_does_not_split_caption_or_locked_neighbour(self):
        with self.assertRaises(ValueError):self.p.boundary('S001',1)
        self.p.edit('S001',{'locked':True})
        with self.assertRaises(ValueError):self.p.boundary('S001',4.15)
    def test_unapproved_or_unrelated_assets_not_selected(self):
        a={'asset_id':'NE01','asset_type':'image','description':'官方发布新产品','license_status':'reference_only','local_path':'/no-file'}
        self.assertTrue(all(not s['asset_id'] for s in plan(timeline(),assets=[a])['shots']))
        a.update(license_status='approved',permission_verified=True,context_verified=True,license_basis='TEST',description='完全无关的体育足球')
        self.assertTrue(all(not s['asset_id'] for s in plan(timeline(),assets=[a])['shots']))
    def test_imported_plan_cannot_forge_asset_source(self):
        from storyboard_director.rendering import checked_asset
        source=self.root/'owned.png';source.write_bytes(b'local-test-source')
        asset={'asset_id':'OWN','asset_type':'image','local_path':str(source),'source_url':'https://example.org/original','sha256':digest(source),'license_status':'approved','permission_verified':True,'context_verified':True,'license_basis':'TEST'}
        self.p.assets.append(asset);shot=copy.deepcopy(self.p.board['shots'][0]);shot.update(asset_id='OWN',asset_type='image',local_asset_path=str(source),license_status='approved',source_url='https://example.org/fabricated')
        with self.assertRaises(ValueError):checked_asset(self.p,shot)
    def test_review_changes_do_not_invalidate_visual_cache(self):
        s=self.p.board['shots'][0];key=shot_key(self.p.board,s,palette(self.p));self.p.edit(s['shot_id'],{'review_status':'approved','locked':True})
        self.assertEqual(key,shot_key(self.p.board,self.p.board['shots'][0],palette(self.p)))
    def test_one_shot_cache_is_independent_and_failure_falls_back(self):
        a,b=self.p.board['shots'][:2];first=render_shot(self.p,a);other=render_shot(self.p,b)
        self.assertTrue(render_shot(self.p,a)['cache_hit'])
        self.p.edit(b['shot_id'],{'overlay_text':'改变第二镜'})
        self.assertTrue(render_shot(self.p,a)['cache_hit']);self.assertNotEqual(other['cache_key'],render_shot(self.p,self.p.board['shots'][1])['cache_key'])
        failed=render_shot(self.p,a,True);self.assertEqual(failed['fallback'],'injected_shot_failure');self.assertTrue(Path(failed['file']).exists())
    def test_whole_module_disabled_or_failed_returns_original(self):
        base=self.root/'original.mp4';base.write_bytes(b'unchanged')
        self.assertEqual(optional_existing(base,self.root,{},False)['status'],'disabled')
        with patch('storyboard_director.rendering.render_all',side_effect=RuntimeError()):
            result=optional_existing(base,self.root,timeline(),True)
        self.assertEqual(result['status'],'fallback_original');self.assertEqual(base.read_bytes(),b'unchanged')
    def test_final_has_one_audio_and_exact_clock(self):
        audio=self.root/'TEST_NOT_TTS.wav'
        subprocess.run([FF,'-v','error','-f','lavfi','-i','sine=frequency=440:duration=9:sample_rate=48000',str(audio)],check=True,capture_output=True)
        before=digest(audio);self.p.board['audio']={'src':str(audio)};self.p.persist('fixture_audio')
        r=render_all(self.p);self.assertEqual(r['audio_tracks'],1);self.assertEqual(r['duration'],9);self.assertEqual(digest(audio),before)
        m=probe(r['video']);self.assertEqual(next(s for s in m['streams'] if s['codec_type']=='audio')['sample_rate'],'48000')
    def test_server_rejects_auth_csrf_and_arbitrary_paths(self):
        server,url=serve(self.p);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            root=url.split('/?')[0];query=url.split('?',1)[1]
            for path in ['/state','/file/../../secret.txt?'+query]:
                with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(root+path)
            req=urllib.request.Request(root+'/edit?'+query,data=b'{}',headers={'Content-Type':'application/json','Origin':'https://example.org'})
            with self.assertRaises(urllib.error.HTTPError):urllib.request.urlopen(req)
            with urllib.request.urlopen(root+'/state?'+query) as response:self.assertEqual(json.load(response)['board']['version'],1)
        finally:server.shutdown();server.server_close();thread.join()

if __name__=='__main__':unittest.main()
