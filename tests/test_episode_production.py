import json,os,unittest,subprocess,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from episode_production.content import TASK,PARAGRAPHS,SETTINGS
from episode_production.render import Renderer,reading_timeline,official_timeline
from episode_production.voice_server import Production,preflight,make_handler,PAGE
from tts2_extension.client import KEY_ENV
from tts_extension.client import TTSError


@unittest.skipUnless((TASK/'01_Sources/facts.json').is_file(), 'historical acceptance requires private task fixtures, not published')
class EpisodeCase(unittest.TestCase):
    def tearDown(self):os.environ.pop(KEY_ENV,None)
    def test_original_reference_media_not_used(self):
        preflight();assets=json.loads((TASK/'manifest.json').read_text())['assets']
        # Voice generation appends a generated-audio asset after production.
        # Only third-party visual references belong in this assertion.
        references=[a for a in assets if a['asset_id'] not in ['ORIGINAL-GRAPHICS'] and not a['asset_id'].startswith('TTS-')]
        self.assertTrue(references)
        self.assertTrue(all(a['usage_status']=='reference_only' for a in references))
    def test_missing_fact_gate_blocks(self):
        with patch('episode_production.voice_server.json.loads',return_value={'core_verified':False}):
            with self.assertRaises(TTSError):preflight()
    def test_new_voice_does_not_change_global_default(self):
        from tts2_extension.client import Settings
        self.assertEqual(SETTINGS.speaker,'zh_female_mizai_uranus_bigtts')
        self.assertEqual(Settings().speaker,'zh_male_youyoujunzi_uranus_bigtts')
    def test_actual_short_audio_is_not_padded_to_60(self):
        words=[];t=.2
        for p in PARAGRAPHS:
            for c in p:
                words.append({'text':c,'start':t,'end':t+.08});t+=.1
        timeline,_=official_timeline(words,t+.1)
        self.assertLess(timeline['duration'],60)
        self.assertLess(timeline['duration']-timeline['audioDurationSeconds'],.735)
    def test_scene_failure_falls_back_without_second_caption(self):
        r=Renderer(reading_timeline());t=r.timeline['scenes'][2]['start']+4
        self.assertEqual(r.frame(t,fail_scenes={3}).tobytes(),r.frame(t,'basic').tobytes())
    def test_caption_safe_area(self):
        r=Renderer(reading_timeline())
        for c in r.timeline['cues']:self.assertLessEqual(len(r.rows(c['text'],44,800)),3)
    def test_duplicate_pilot_does_not_start_second_request(self):
        job=Production()
        with patch('episode_production.voice_server.threading.Thread') as thread,patch.object(job,'update',side_effect=lambda status,**k:job.state.update(status=status)):
            job.submit('pilot',{'key':'LOCAL_TEST_PLACEHOLDER'})
            with self.assertRaises(TTSError):job.submit('pilot',{'key':'LOCAL_TEST_PLACEHOLDER'})
            self.assertEqual(thread.call_count,1)
        self.assertNotIn('LOCAL_TEST_PLACEHOLDER',json.dumps(job.state))
    def test_auto_continuation_must_be_explicitly_selected(self):
        for selected in [None,False,True]:
            job=Production()
            with patch('episode_production.voice_server.threading.Thread'),patch.object(job,'update',side_effect=lambda status,**k:job.state.update(status=status)):
                job.submit('pilot',{'key':'LOCAL_TEST_PLACEHOLDER','auto_after_probe':selected})
            self.assertEqual(job.auto_after_probe,selected is True)
            self.assertFalse(job.pilot_human_listened)
    def test_auto_mode_keeps_real_pilot_before_full_call(self):
        job=Production();job.auto_after_probe=True
        with patch.object(job.client,'synthesize',side_effect=TTSError('missing_api_key')),patch.object(job,'full') as full,patch.object(job,'update',side_effect=lambda status,**k:job.state.update(status=status)):
            job.pilot()
            full.assert_not_called()
            self.assertEqual(job.state['status'],'error')
    def test_full_requires_pilot_and_explicit_listening(self):
        job=Production()
        for status,heard in [('awaiting_local_key',True),('pilot_ready',False)]:
            job.state['status']=status
            with self.assertRaises(TTSError):job.submit('full',{'heard':heard})
    def test_loopback_host_and_token_required(self):
        handler=make_handler(None,'LOCAL_SESSION_TOKEN').__new__(make_handler(None,'LOCAL_SESSION_TOKEN'))
        handler.server=SimpleNamespace(server_port=45000)
        handler.headers={'Host':'127.0.0.1:45000'};handler.path='/?token=LOCAL_SESSION_TOKEN'
        self.assertTrue(handler.valid())
        handler.headers={'Host':'external.example'};self.assertFalse(handler.valid())
        handler.headers={'Host':'127.0.0.1:45000'};handler.path='/?token=wrong';self.assertFalse(handler.valid())
    def test_actual_rendered_browser_script_parses(self):
        with tempfile.TemporaryDirectory() as d:
            script=Path(d)/'page.js';script.write_text(PAGE.split('<script>')[1].split('</script>')[0])
            result=subprocess.run(['node','--check',str(script)],capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr.decode())


if __name__=='__main__':unittest.main()
