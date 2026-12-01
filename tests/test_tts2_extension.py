import base64
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tts_extension.client import TTSError, canonical
from tts2_extension.client import Settings, Client, assemble, HTTPTransport, FF, KEY_ENV
from tts2_extension.timeline import make_timeline, phrase_time, graphic_anchors, graphic_age
from tts2_extension.run import optional_voiceover, PILOT
from tts2_extension.video import VoicedRenderer
from news_production.prepare import TASK, NARRATION


class FixtureTransport:
    live=False
    def __init__(self,audio):self.audio=audio;self.calls=0
    def chunks(self,body):
        self.calls+=1
        events=[{'code':0,'data':base64.b64encode(self.audio).decode()},
            {'code':0,'sentence':{'text':'你好。','words':[
                {'word':'你','startTime':.2,'endTime':.5},{'word':'好。','startTime':.6,'endTime':.9}]}},
            {'code':20000000,'usage':{'text_words':3}}]
        data=b''.join(canonical(e)+b'\n' for e in events)
        for i in range(0,len(data),31):yield data[i:i+31]


def fixture_words(paragraphs):
    words=[];t=.2
    for p in paragraphs:
        for c in p:
            if c.isspace():continue
            words.append({'text':c,'start':t,'end':t+.14,'source':'OFFLINE_TEST_ONLY'})
            t+=.17
    return words,t+.3


class TTS2Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.path=Path(cls.tmp.name)
        audio=cls.path/'TEST_tone_not_Doubao.mp3'
        subprocess.run([FF,'-v','error','-f','lavfi','-i','sine=frequency=440:duration=3',
            '-ar','48000','-c:a','libmp3lame',str(audio)],check=True,capture_output=True)
        cls.audio=audio.read_bytes()
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()

    def test_request_has_only_2_model_contract(self):
        body=Settings().request('你好。');r=body['req_params']
        self.assertEqual(r['speaker'],'zh_male_youyoujunzi_uranus_bigtts')
        self.assertEqual(r['audio_params']['speech_rate'],8)
        self.assertEqual(r['audio_params']['loudness_rate'],0)
        self.assertTrue(r['audio_params']['enable_subtitle'])
        self.assertNotIn('model_id',r);self.assertNotIn('voice_settings',r)
        add=json.loads(r['additions']);self.assertTrue(add['aigc_watermark'])
        self.assertTrue(add['aigc_metadata']['enable'])
    def test_v3_voice_rejected(self):
        with self.assertRaises(TTSError):Settings(speaker='multi_male_youyoujunzi_v3_uranus_bigtts')
    def test_audible_rhythm_option_keeps_metadata_and_partitions_cache(self):
        with tempfile.TemporaryDirectory() as d:
            transport=FixtureTransport(self.audio)
            legacy=Client(d,Settings(),transport).synthesize('你好。')
            settings=Settings(audible_watermark=False)
            quiet=Client(d,settings,transport).synthesize('你好。')
            again=Client(d,settings,transport).synthesize('你好。')
            self.assertEqual(transport.calls,2)
            self.assertNotEqual(legacy['directory'],quiet['directory'])
            self.assertTrue(again['cache_hit'])
            self.assertFalse(quiet['metadata']['watermark_requested'])
            self.assertTrue(quiet['metadata']['implicit_metadata_requested'])
            additions=json.loads(quiet['metadata']['request']['req_params']['additions'])
            self.assertFalse(additions['aigc_watermark'])
            self.assertTrue(additions['aigc_metadata']['enable'])
    def test_audible_rhythm_requires_boolean(self):
        for value in ['false',0,None]:
            with self.assertRaises(TTSError):Settings(audible_watermark=value)
    def test_stream_reassembles_utf8_and_base64(self):
        out=io.BytesIO();sentences,usage=assemble(FixtureTransport(self.audio).chunks({}),out)
        self.assertEqual(out.getvalue(),self.audio)
        self.assertEqual(sentences[0]['text'],'你好。');self.assertEqual(usage['text_words'],3)
    def test_terminal_does_not_wait_for_eof(self):
        def chunks():
            yield canonical({'code':0,'data':base64.b64encode(b'audio').decode()})+b'\n'
            yield canonical({'code':20000000})+b'\n'
            raise AssertionError('must not await EOF')
        assemble(chunks(),io.BytesIO())
    def test_truncated_or_provider_error_blocks_audio(self):
        for value in [{'code':0,'data':'YQ=='},{'code':45000000,'message':'SECRET_should_not_escape'}]:
            with self.assertRaises(TTSError) as error:assemble([canonical(value)],io.BytesIO())
            self.assertNotIn('SECRET',str(error.exception))
    def test_official_timestamps_and_quota_cached_once(self):
        with tempfile.TemporaryDirectory() as d:
            transport=FixtureTransport(self.audio);client=Client(d,transport=transport)
            first=client.synthesize('你好。');second=client.synthesize('你好。')
            self.assertEqual(transport.calls,1);self.assertTrue(second['cache_hit'])
            self.assertFalse(first['metadata']['live'])
            self.assertEqual(json.loads((first['directory']/'words.json').read_text())[0]['start'],.2)
    def test_cache_tamper_blocks_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            client=Client(d,transport=FixtureTransport(self.audio));result=client.synthesize('你好。')
            (result['directory']/'audio.wav').write_bytes(b'changed')
            with self.assertRaises(TTSError):client.synthesize('你好。')
    def test_failed_request_not_automatically_retried(self):
        class Failed:
            live=False;calls=0
            def chunks(self,body):
                self.calls+=1;raise TTSError('transport_failed')
        with tempfile.TemporaryDirectory() as d:
            t=Failed();client=Client(d,transport=t)
            for _ in range(2):
                with self.assertRaises(TTSError):client.synthesize('你好。')
            self.assertEqual(t.calls,1)
    def test_missing_key_fails_before_cache_attempt(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{},clear=True):
            with self.assertRaises(TTSError):Client(d).synthesize('你好。')
            self.assertFalse(list(Path(d).glob('*.attempt.json')))
    def test_new_console_headers_no_appid_or_old_token(self):
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read1(self,n):return b''
        class Opener:
            request=None
            def open(self,request,timeout):self.request=request;return Response()
        opener=Opener()
        with patch.dict(os.environ,{KEY_ENV:'LOCAL_TEST_PLACEHOLDER_NOT_A_KEY'}),patch('urllib.request.build_opener',return_value=opener):
            list(HTTPTransport().chunks(Settings().request('你好。')))
        headers={k.lower():v for k,v in opener.request.header_items()}
        self.assertEqual(headers['x-api-resource-id'],'seed-tts-2.0')
        self.assertIn('x-api-key',headers);self.assertNotIn('x-api-app-id',headers);self.assertNotIn('x-api-access-key',headers)
        self.assertNotIn('LOCAL_TEST',opener.request.data.decode())
    def test_basic_default_and_failure_preserve_legacy(self):
        self.assertEqual(optional_voiceover('你好。',lambda:'LEGACY'),'LEGACY')
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{},clear=True):
            self.assertEqual(optional_voiceover('你好。',lambda:'LEGACY','doubao2',cache=d),'LEGACY')
    def test_scene_and_caption_time_come_from_words(self):
        words,duration=fixture_words(NARRATION);timeline,srt=make_timeline(NARRATION,words,duration)
        for scene in timeline['scenes'][1:]:self.assertEqual(scene['start'],scene['words'][0]['start'])
        for c in timeline['cues']:
            self.assertEqual(c['start'],c['words'][0]['start']);self.assertEqual(c['end'],c['words'][-1]['end'])
        self.assertIn('-->',srt)
    def test_text_mismatch_blocks_fake_alignment(self):
        words,duration=fixture_words(NARRATION)
        words[0]['text']='伪'
        with self.assertRaises(TTSError):make_timeline(NARRATION,words,duration)
    def test_semantic_graphic_trigger_matches_actual_word(self):
        words,duration=fixture_words(NARRATION);timeline,_=make_timeline(NARRATION,words,duration)
        s=timeline['scenes'][1];at=phrase_time(s,'发行价');points=graphic_anchors(s)
        self.assertAlmostEqual(graphic_age(points,at),5.4)
    @unittest.skipUnless((TASK/'01_Sources/facts.json').is_file(), 'historical render requires private task fixtures, not published')
    def test_voiced_scene_5_captions_are_light_at_new_time(self):
        words,duration=fixture_words(NARRATION);timeline,_=make_timeline(NARRATION,words,duration)
        renderer=VoicedRenderer(TASK,timeline)
        c=next(c for c in timeline['cues'] if c['scene']==5)
        layer=renderer.caption_layers[c['id']]
        colors=[p[:3] for p in layer.getdata() if p[3]>250]
        self.assertIn((242,237,228),colors)
        self.assertEqual(renderer.frame(c['start']+.1).size,(1080,1920))
    @unittest.skipUnless((TASK/'01_Sources/facts.json').is_file(), 'historical render requires private task fixtures, not published')
    def test_voiced_scene_failure_keeps_current_caption_once(self):
        words,duration=fixture_words(NARRATION);timeline,_=make_timeline(NARRATION,words,duration)
        renderer=VoicedRenderer(TASK,timeline);t=timeline['scenes'][2]['start']+.7
        self.assertEqual(renderer.frame(t,fail_scenes={3}).tobytes(),renderer.frame(t,'basic').tobytes())


if __name__=='__main__':unittest.main()
