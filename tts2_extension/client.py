"""Documented HTTP streaming API for seed-tts-2.0, not Seed TTS 3.0.

Only the HTTP API protocol version is v3. Credentials never enter config/cache.
No third party SDK, retry, new service purchase, or fallback provider call.
"""
import base64
import fcntl
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from tts_extension.client import TTSError, canonical, digest, write_json, _NoRedirect
from tts_extension.timing import aligned_words

KEY_ENV = 'VOLCENGINE_TTS_API_KEY'
URL = 'https://openspeech.bytedance.com/api/v3/tts/unidirectional'
RESOURCE = 'seed-tts-2.0'
DOC = 'https://docs.volcengine.com/docs/doubao-voice/unidirectional-streaming-text-to-speech-http?lang=zh'
from local_runtime import FF,FP


@dataclass(frozen=True)
class Settings:
    speaker: str = 'zh_male_youyoujunzi_uranus_bigtts'
    speed: float = 1.08
    volume: float = 1.0
    pitch: int = 0
    instruction: str = '理性沉稳，自然口语化，重点数据适度重读，避免新闻播报腔。'
    sample_rate: int = 48000
    audible_watermark: bool = True

    def __post_init__(self):
        if not re.fullmatch(r'zh_[A-Za-z0-9_]+_uranus_bigtts', self.speaker):
            raise TTSError('tts2_voice_required')
        for name in ['speed', 'volume']:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not .5 <= value <= 2:
                raise TTSError('invalid_' + name)
        if type(self.pitch) is not int or not -12 <= self.pitch <= 12:
            raise TTSError('invalid_pitch')
        if not isinstance(self.instruction, str) or not self.instruction.strip() or len(self.instruction) > 1000:
            raise TTSError('invalid_instruction')
        if self.sample_rate != 48000:
            raise TTSError('sample_rate_must_be_48000')
        if type(self.audible_watermark) is not bool:
            raise TTSError('invalid_audible_watermark')

    def request(self, text):
        if not isinstance(text, str) or not text.strip() or len(text) > 3000:
            raise TTSError('invalid_text_length')
        # MP3 preserves provider metadata and avoids guessing PCM bit depth.
        # The original MP3 is retained; a 48kHz PCM WAV is decoded locally.
        identity_settings = asdict(self)
        # Preserve the exact legacy request/cache identity for the default.
        # Turning off the optional audible rhythm must use a separate cache.
        if self.audible_watermark:
            identity_settings.pop('audible_watermark')
        additions = {
            'explicit_language': 'zh-cn',
            'context_texts': [self.instruction],
            'post_process': {'pitch': self.pitch},
            'max_length_to_filter_parenthesis': 0,
            'aigc_watermark': self.audible_watermark,
            'aigc_metadata': {
                'enable': True, 'content_producer': 'Volcengine Doubao TTS 2.0',
                'content_propagator': 'AutoClip local video production',
                'produce_id': digest(text.encode())[:24],
                'propagate_id': digest(canonical(identity_settings))[:24],
            },
        }
        return {'user': {'uid': 'autoclip-local'}, 'namespace': 'BidirectionalTTS', 'req_params': {
            'text': text, 'speaker': self.speaker,
            'audio_params': {
                'format': 'mp3', 'sample_rate': 48000, 'bit_rate': 160000,
                'speech_rate': round((self.speed - 1) * 100),
                'loudness_rate': round((self.volume - 1) * 100),
                'enable_subtitle': True,
            },
            # API requires a JSON serialized string here, not an object.
            'additions': canonical(additions).decode(),
        }}


def json_objects(chunks, max_line=4*1024*1024):
    pending = b''
    for chunk in chunks:
        if not isinstance(chunk, bytes):
            raise TTSError('invalid_stream_chunk')
        pending += chunk
        while b'\n' in pending:
            line, pending = pending.split(b'\n', 1)
            if len(line) > max_line:
                raise TTSError('stream_line_too_large')
            if line.strip():
                yield decode_line(line)
        if len(pending) > max_line:
            raise TTSError('stream_line_too_large')
    if pending.strip():
        yield decode_line(pending)


def decode_line(line):
    try:
        value = json.loads(line.decode('utf-8'))
    except (ValueError, UnicodeError):
        raise TTSError('invalid_jsonl') from None
    if not isinstance(value, dict) or type(value.get('code')) is not int:
        raise TTSError('invalid_tts2_response')
    return value


def assemble(chunks, output):
    sentences = []; total = 0; usage = {}; done = False
    for value in json_objects(chunks):
        if value['code'] not in [0, 20000000]:
            # Raw provider messages are deliberately excluded from all logs.
            raise TTSError('tts2_provider_code_' + str(value['code']))
        if value.get('data'):
            try:
                audio = base64.b64decode(value['data'], validate=True)
            except Exception:
                raise TTSError('invalid_audio_base64') from None
            total += len(audio)
            if total > 30*1024*1024:
                raise TTSError('audio_too_large')
            output.write(audio)
        sentence = value.get('sentence')
        if sentence:
            if not isinstance(sentence, dict) or not isinstance(sentence.get('words'), list):
                raise TTSError('invalid_tts2_subtitle')
            if sentence['words']:
                sentences.append(sentence)
        if value['code'] == 20000000:
            raw_usage = value.get('usage', {})
            if isinstance(raw_usage, dict):
                usage = {k:v for k,v in raw_usage.items() if k == 'text_words' and type(v) is int and v >= 0}
            done = True
            break  # terminal code, no wait for persistent HTTP EOF
    if not done:
        raise TTSError('truncated_stream')
    if not total:
        raise TTSError('empty_audio')
    return sentences, usage


class HTTPTransport:
    live = True

    def chunks(self, body):
        key = os.environ.get(KEY_ENV, '').strip()
        if not key:
            raise TTSError('missing_api_key')
        if any(ord(c) < 33 or ord(c) > 126 for c in key) or len(key) > 4096:
            raise TTSError('invalid_api_key_format')
        request = urllib.request.Request(URL, data=canonical(body), method='POST', headers={
            'X-Api-Key': key, 'X-Api-Resource-Id': RESOURCE,
            'X-Api-Request-Id': str(uuid.uuid4()), 'Content-Type': 'application/json',
            'X-Control-Require-Usage-Tokens-Return': '*',
        })
        started = time.monotonic()
        try:
            with urllib.request.build_opener(_NoRedirect()).open(request, timeout=30) as response:
                if response.status != 200:
                    raise TTSError('unexpected_http_status')
                while True:
                    if time.monotonic() - started > 180:
                        raise TTSError('stream_total_timeout')
                    data = response.read1(65536)
                    if not data:
                        break
                    yield data
        except TTSError:
            raise
        except urllib.error.HTTPError as error:
            code = error.code; error.close()
            raise TTSError('http_' + str(code)) from None
        except Exception:
            raise TTSError('transport_failed') from None


def probe(path):
    try:
        data = json.loads(subprocess.check_output([FP, '-v', 'error', '-show_entries',
            'format=duration:stream=sample_rate,channels,codec_type', '-of', 'json', str(path)], stderr=subprocess.DEVNULL))
        seconds = float(data['format']['duration'])
        audio = [s for s in data['streams'] if s['codec_type'] == 'audio']
        if len(audio) != 1 or int(audio[0]['sample_rate']) != 48000 or not 1 < seconds <= 180:
            raise ValueError()
        return seconds
    except Exception:
        raise TTSError('invalid_audio_probe') from None


class Client:
    def __init__(self, cache, settings=None, transport=None):
        self.cache = Path(cache); self.cache.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.cache.chmod(0o700)
        self.settings = settings or Settings(); self.transport = transport or HTTPTransport()

    def synthesize(self, text):
        body = self.settings.request(text)
        key = digest(canonical({'schema': 'doubao2-http-1', 'resource': RESOURCE, 'request': body}))
        target = self.cache/key; journal = self.cache/(key+'.attempt.json')
        with (self.cache/(key+'.lock')).open('a+b') as lock:
            os.chmod(lock.name, 0o600); fcntl.flock(lock, fcntl.LOCK_EX)
            if target.exists():
                metadata = json.loads((target/'metadata.json').read_text())
                for name, expected in metadata['hashes'].items():
                    if digest((target/name).read_bytes()) != expected:
                        raise TTSError('cache_integrity_failed')
                return {'directory': target, 'metadata': metadata, 'cache_hit': True}
            if journal.exists():
                raise TTSError('previous_attempt_requires_explicit_retry_review')
            if self.transport.live and not os.environ.get(KEY_ENV, '').strip():
                raise TTSError('missing_api_key')
            tmp = Path(tempfile.mkdtemp(prefix='.partial-', dir=self.cache))
            started = time.monotonic()
            write_json(journal, {'status': 'attempt_started', 'cache_key': key, 'live': self.transport.live})
            try:
                with (tmp/'provider.mp3').open('wb') as audio:
                    sentences, usage = assemble(self.transport.chunks(body), audio)
                subprocess.run([FF, '-v', 'error', '-i', str(tmp/'provider.mp3'), '-map_metadata', '0',
                    '-c:a', 'pcm_s16le', '-ar', '48000', str(tmp/'audio.wav')],
                    check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                duration = probe(tmp/'audio.wav')
                # Subtitle events can arrive asynchronously. Their timestamps,
                # not response order or received audio byte count, define time.
                rows = [w for event in sentences for w in event['words']]
                if any(not isinstance(w, dict) or not isinstance(w.get('startTime'), (int,float)) for w in rows):
                    raise TTSError('invalid_tts2_subtitle')
                rows.sort(key=lambda w:(w['startTime'], w.get('endTime', w['startTime'])))
                words = aligned_words([{'words': rows}], duration)
                for w in words:
                    w['source'] = 'provider_seed_tts_2_subtitle'
                write_json(tmp/'words.json', words); write_json(tmp/'alignment.json', sentences)
                (tmp/'narration.txt').write_text(text)
                metadata = {'provider':'doubao_seed_tts_2', 'speaker':self.settings.speaker,
                    'resource_id':RESOURCE, 'endpoint':URL, 'request':body, 'live':self.transport.live,
                    'cache_key':key, 'duration_seconds':duration, 'usage':usage,
                    'sample_rate':48000, 'ai_label':'AI生成配音',
                    'provider_mp3_retained':True, 'watermark_requested':self.settings.audible_watermark,
                    'implicit_metadata_requested':True,
                    'elapsed_seconds':round(time.monotonic()-started, 3),
                    'hashes':{p.name:digest(p.read_bytes()) for p in tmp.iterdir() if p.is_file()}}
                write_json(tmp/'metadata.json', metadata)
                for p in tmp.iterdir():
                    p.chmod(0o600)
                tmp.rename(target)
                write_json(journal, {'status':'completed', 'cache_key':key, 'live':self.transport.live})
                return {'directory':target, 'metadata':metadata, 'cache_hit':False}
            except Exception as error:
                shutil.rmtree(tmp, ignore_errors=True)
                code = error.code if isinstance(error, TTSError) else 'local_audio_processing_failed'
                write_json(journal, {'status':'failed_no_automatic_retry', 'code':code,
                    'cache_key':key, 'may_have_consumed_quota':True, 'live':self.transport.live})
                raise TTSError(code) from None
