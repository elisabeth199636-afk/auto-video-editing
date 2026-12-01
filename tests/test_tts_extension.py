"""Offline tests only; synthetic PCM fixtures are not a Doubao voice preview."""
import base64
import concurrent.futures
import contextlib
import io
import json
import math
import os
import struct
import tempfile
import threading
import time
import unittest
import urllib.error
import wave
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from tts_extension.client import Settings,TTSClient,TTSError,HTTPTransport,jsonl_events,assemble,FINAL_REASON,KEY_ENV,canonical,wrap_wav
from tts_extension.timing import aligned_words,subtitle_artifacts
from tts_extension.workflow import synthesize_or_fallback,pilot_receipt,export_new,validate_pilot
from tts_extension.__main__ import main


def pcm(seconds=.3):
    return b''.join(struct.pack('<h',round(900*math.sin(i*.13))) for i in range(round(seconds*48000)))


def event_bytes(events):
    return b'\n'.join(canonical(e) for e in events)+b'\n'


def events(audio=None):
    audio=pcm() if audio is None else audio
    return [{'event':'ready','session_id':'TEST-ONLY'},
        {'event':'audio','audio':base64.b64encode(audio[:177]).decode()},
        {'event':'alignment','text':'测试。','words':[{'word':'测','startTime':.02,'endTime':.10},{'word':'试','startTime':.10,'endTime':.20},{'word':'。','startTime':.20,'endTime':.20}],'phonemes':[]},
        {'event':'audio','audio':base64.b64encode(audio[177:]).decode()},
        {'event':'final','is_final':True,'reason':FINAL_REASON}]


class FixtureTransport:
    """The client must mark this as a non-live transport even if it claims live."""
    live=True
    def __init__(self,failure=None):self.calls=0;self.failure=failure;self.requests=[];self.lock=threading.Lock()
    def chunks(self,url,body,settings):
        with self.lock:self.calls+=1;self.requests.append((url,body))
        time.sleep(.01)
        if self.failure:raise TTSError(self.failure)
        data=event_bytes(events())
        for i in range(0,len(data),137):yield data[i:i+137]


class TTSCase(unittest.TestCase):
    def setUp(self):self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
    def tearDown(self):self.temp.cleanup()
    def assertCode(self,code,call):
        with self.assertRaises(TTSError) as error:call()
        self.assertEqual(error.exception.code,code)

    def test_exact_v3_default_contract(self):
        s=Settings();request=s.request('测试')
        self.assertEqual(s.voice_id,'multi_male_youyoujunzi_v3_uranus_bigtts')
        self.assertEqual(request['model_id'],'doubao-seed-tts-3.0')
        self.assertEqual(request['output_format'],{'format':'pcm','sample_rate':48000})
        self.assertEqual(request['voice_settings']['speed'],1.08)
        self.assertIsInstance(request['voice_settings']['instructions'],list)
        self.assertTrue(request['enable_subtitle'])
        self.assertTrue(request['watermark']['aigc_watermark'])
        self.assertTrue(request['watermark']['aigc_metadata']['enable'])
        self.assertNotIn('app',request);self.assertNotIn('req_params',request)

    def test_parameter_validation_and_no_legacy_model(self):
        for kwargs in [{'speed':0},{'speed':float('nan')},{'volume':True},{'pitch':1.2},{'instructions':'不要传字符串'}, {'model_id':'seed-tts-2.0'},{'aigc_watermark':False},{'pcm_channels':2}]:
            with self.subTest(kwargs=kwargs),self.assertRaises(TTSError):Settings(**kwargs)

    def test_key_not_allowed_in_config(self):
        p=self.root/'config.json';p.write_text('{"api_key":"TEST_ONLY_NOT_A_REAL_KEY"}')
        self.assertCode('unknown_or_secret_config_field',lambda:Settings.load(p))

    def test_every_byte_fragment_and_utf8(self):
        data=event_bytes(events());decoded=list(jsonl_events([bytes([x]) for x in data]))
        self.assertEqual(decoded,events())

    def test_multiple_lines_crlf_and_final_without_newline(self):
        data=event_bytes(events()).replace(b'\n',b'\r\n').rstrip()
        self.assertEqual(len(list(jsonl_events([b'\n',data]))),5)

    def test_audio_chunks_join_in_exact_order(self):
        output=io.BytesIO();align,counts=assemble([event_bytes(events())],output)
        self.assertEqual(output.getvalue(),pcm());self.assertEqual(counts['audio'],2)
        self.assertEqual(len(align),1)

    def test_truncated_stream_is_not_success(self):
        self.assertCode('truncated_stream',lambda:assemble([event_bytes(events()[:-1])],io.BytesIO()))

    def test_closed_final_does_not_wait_for_http_eof(self):
        def chunks():
            yield event_bytes(events())
            raise AssertionError('Must stop on final CLOSED, not wait for EOF')
        output=io.BytesIO();assemble(chunks(),output)
        self.assertEqual(output.getvalue(),pcm())

    def test_error_after_partial_audio_discards_request(self):
        e=events()[:-1]+[{'event':'error','error':{'message':'TEST_ONLY sensitive body never printed'}}]
        self.assertCode('provider_error_event',lambda:assemble([event_bytes(e)],io.BytesIO()))

    def test_invalid_final_reason(self):
        e=events();e[-1]['reason']='FLUSHED'
        self.assertCode('unsuccessful_final',lambda:assemble([event_bytes(e)],io.BytesIO()))

    def test_oversize_and_corrupt_json_and_base64(self):
        self.assertCode('stream_line_too_large',lambda:list(jsonl_events([b'x'*25],max_line=10)))
        self.assertCode('invalid_jsonl',lambda:list(jsonl_events([b'{bad}\n'])))
        e=events();e[1]['audio']='not-valid-base64!'
        self.assertCode('invalid_audio_base64',lambda:assemble([event_bytes(e)],io.BytesIO()))

    def test_no_audio_or_alignment_silently_fabricated(self):
        self.assertCode('alignment_missing',lambda:aligned_words([],1))
        self.assertCode('empty_audio',lambda:assemble([event_bytes([events()[0],events()[-1]])],io.BytesIO()))

    def test_alignment_cumulative_duplicate_and_punctuation(self):
        a=events()[2];words=aligned_words([a,a],.3)
        self.assertEqual(len(words),2)
        srt,timeline=subtitle_artifacts(words,.3)
        self.assertIn('测试。',srt)
        self.assertIn('00:00:00,020 --> 00:00:00,200',srt)
        self.assertEqual(timeline['durationInFrames'],9)
        self.assertEqual(timeline['cues'][0]['words'][0]['start'],.02)

    def test_alignment_reset_and_audio_bounds_rejected(self):
        a=events()[2]
        b={'event':'alignment','text':'新','words':[{'word':'新','startTime':0,'endTime':.1}]}
        self.assertCode('alignment_clock_reset_or_overlap',lambda:aligned_words([a,b],1))
        self.assertCode('alignment_outside_audio',lambda:aligned_words([a],.1))

    def test_english_word_spaces_are_preserved(self):
        a={'words':[{'word':'AI','startTime':0,'endTime':.1},{'word':'growth','startTime':.1,'endTime':.2}]}
        srt,_=subtitle_artifacts(aligned_words([a],.3),.3)
        self.assertIn('AI growth',srt)

    def test_wav_keeps_pcm_and_adds_identification(self):
        a=self.root/'a.pcm';b=self.root/'a.wav';a.write_bytes(pcm())
        self.assertAlmostEqual(wrap_wav(a,b,Settings()),.3)
        with wave.open(str(b),'rb') as w:
            self.assertEqual(w.getframerate(),48000);self.assertEqual(w.readframes(w.getnframes()),pcm())
        self.assertIn(b'AI-generated voice',b.read_bytes())

    def test_cache_avoids_repeat_cost_and_invalidates_changed_parameters(self):
        transport=FixtureTransport();client=TTSClient(self.root/'cache',transport=transport)
        first=client.synthesize('测试');second=client.synthesize('测试')
        self.assertFalse(first['cache_hit']);self.assertTrue(second['cache_hit']);self.assertEqual(transport.calls,1)
        changed=TTSClient(self.root/'cache',replace(Settings(),speed=1.10),transport).synthesize('测试')
        self.assertNotEqual(first['metadata']['cache_key'],changed['metadata']['cache_key']);self.assertEqual(transport.calls,2)
        self.assertFalse(first['metadata']['live_http_transport'])

    def test_concurrent_identical_requests_bill_once(self):
        transport=FixtureTransport()
        def run(_):return TTSClient(self.root/'cache',transport=transport).synthesize('测试')
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,range(4)))
        self.assertEqual(transport.calls,1);self.assertEqual(sum(not r['cache_hit'] for r in results),1)

    def test_broken_cache_never_triggers_new_charge(self):
        transport=FixtureTransport();client=TTSClient(self.root/'cache',transport=transport);r=client.synthesize('测试')
        (r['directory']/'audio.wav').write_bytes(b'corrupt')
        self.assertCode('cache_integrity_failed',lambda:client.synthesize('测试'));self.assertEqual(transport.calls,1)

    def test_failed_request_journal_blocks_automatic_retry(self):
        transport=FixtureTransport('transport_failed');client=TTSClient(self.root/'cache',transport=transport)
        self.assertCode('transport_failed',lambda:client.synthesize('测试'))
        self.assertCode('previous_attempt_requires_explicit_retry',lambda:client.synthesize('测试'));self.assertEqual(transport.calls,1)
        key=next((self.root/'cache').glob('*.attempt.json')).name.split('.')[0]
        client.allow_explicit_retry(key)
        self.assertCode('transport_failed',lambda:client.synthesize('测试'));self.assertEqual(transport.calls,2)

    def test_api_key_is_never_serialized(self):
        secret='TEST_ONLY_KEY_DO_NOT_PERSIST_123'
        with patch.dict(os.environ,{KEY_ENV:secret}):TTSClient(self.root/'cache',transport=FixtureTransport()).synthesize('测试')
        for path in (self.root/'cache').rglob('*'):
            if path.is_file():self.assertNotIn(secret.encode(),path.read_bytes())

    def test_default_mode_never_loads_cloud_client(self):
        calls=[]
        with patch('tts_extension.workflow.TTSClient',side_effect=AssertionError('Cloud must remain off')):
            result=synthesize_or_fallback('测试',lambda:calls.append(1) or 'old-result')
        self.assertEqual(calls,[1]);self.assertEqual(result['result'],'old-result')

    def test_missing_pilot_falls_back_once_without_request(self):
        transport=FixtureTransport();calls=[]
        result=synthesize_or_fallback('测试',lambda:calls.append(1) or 'old',mode='doubao_seed_tts_3',cache_root=self.root/'cache',output_root=self.root/'out',transport=transport)
        self.assertTrue(result['fallback']);self.assertEqual(calls,[1]);self.assertEqual(transport.calls,0)

    def test_api_failure_uses_whole_legacy_narration(self):
        transport=FixtureTransport('http_503');calls=[]
        with patch('tts_extension.workflow.validate_pilot',return_value=None):
            result=synthesize_or_fallback('测试',lambda:calls.append(1) or 'entire-old-audio',mode='doubao_seed_tts_3',cache_root=self.root/'cache',output_root=self.root/'out',transport=transport)
        self.assertEqual(result['result'],'entire-old-audio');self.assertEqual(calls,[1]);self.assertFalse((self.root/'out').exists())

    def test_test_fixture_cannot_approve_pilot(self):
        result=TTSClient(self.root/'cache',transport=FixtureTransport()).synthesize('测试')
        self.assertCode('test_transport_cannot_approve_live_pilot',lambda:pilot_receipt(result,self.root/'pilot'))

    def test_export_does_not_overwrite(self):
        result=TTSClient(self.root/'cache',transport=FixtureTransport()).synthesize('测试')
        directory=export_new(result,self.root/'out');before=(directory/'audio.wav').read_bytes()
        with self.assertRaises(FileExistsError):export_new(result,directory)
        self.assertEqual((directory/'audio.wav').read_bytes(),before)

    def test_missing_key_makes_no_network_request_or_failed_journal(self):
        with patch.dict(os.environ,{},clear=True),patch('urllib.request.build_opener',side_effect=AssertionError('No network')):
            self.assertCode('missing_api_key',lambda:TTSClient(self.root/'cache').synthesize('测试'))
        self.assertEqual(list((self.root/'cache').glob('*.attempt.json')),[])

    def test_http_v3_headers_and_no_old_auth(self):
        captured={}
        class Response:
            status=200
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read1(self,size):return b''
        class Opener:
            def open(self,request,timeout):captured['request']=request;return Response()
        with patch.dict(os.environ,{KEY_ENV:'TEST_KEY'}),patch('urllib.request.build_opener',return_value=Opener()):
            list(HTTPTransport().chunks(Settings().url,Settings().request('测试'),Settings()))
        request=captured['request'];headers={k.lower():v for k,v in request.headers.items()}
        self.assertEqual(headers['x-api-key'],'TEST_KEY')
        self.assertNotIn('authorization',headers);self.assertNotIn('x-api-app-id',headers);self.assertNotIn('x-api-resource-id',headers)
        self.assertEqual(request.get_method(),'POST');self.assertIn('/api/v3/text-to-speech/',request.full_url)

    def test_cli_missing_key_is_honest(self):
        output=io.StringIO()
        with patch.dict(os.environ,{},clear=True),contextlib.redirect_stdout(output):
            status=main(['preview','--cache',str(self.root/'cache'),'--out',str(self.root/'pilot')])
        value=json.loads(output.getvalue());self.assertEqual(status,2);self.assertEqual(value['code'],'missing_api_key')
        self.assertFalse((self.root/'pilot').exists())


if __name__=='__main__':unittest.main(verbosity=2)
