"""V3-only client, JSONL parser and private, transactional audio cache.

No third-party Python dependency. Raw PCM is preserved without resampling,
normalizing, truncating, or removing the provider's requested watermark.
"""
from __future__ import annotations

import base64
import binascii
import fcntl
import hashlib
import json
import math
import os
import re
import shutil
import struct
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Iterable

DOC_URL = 'https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-http-streaming?lang=zh'
ORIGIN = 'https://voice.cn-beijing.volces.com'
FINAL_REASON = 'TTS_STREAM_FINAL_REASON_CLOSED'
KEY_ENV = 'VOLCENGINE_TTS_API_KEY'
SCHEMA = 'doubao-http-v3-cache-1'


class TTSError(Exception):
    """Only stable, non-secret codes may cross the provider boundary."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical(value) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')


def write_json(path: Path, value):
    path.write_bytes(canonical(value))
    path.chmod(0o600)


@dataclass(frozen=True)
class Settings:
    voice_id: str = 'multi_male_youyoujunzi_v3_uranus_bigtts'
    model_id: str = 'doubao-seed-tts-3.0'
    language_code: str = 'zh'
    speed: float = 1.08
    volume: float = 1.0
    pitch: int = 0
    instructions: tuple = ('理性沉稳，自然口语化，重点数据适度重读，避免新闻播报腔。',)
    output_format: dict = field(default_factory=lambda: {'format': 'pcm', 'sample_rate': 48000})
    enable_subtitle: bool = True
    aigc_watermark: bool = True
    aigc_metadata: bool = True
    # Local interpretation only, NOT undocumented fields sent to the API.
    # The linked HTTP3 page does not specify PCM width/channels. Live acceptance
    # must validate this s16le/mono interpretation; always retain original PCM.
    pcm_sample_width: int = 2
    pcm_channels: int = 1
    timeout_seconds: float = 15
    total_timeout_seconds: float = 120

    def __post_init__(self):
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', self.voice_id):
            raise TTSError('invalid_voice_id')
        if self.model_id != 'doubao-seed-tts-3.0':
            raise TTSError('v3_model_required')
        for name in ['speed', 'volume']:
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or not .5 <= value <= 2:
                raise TTSError('invalid_' + name)
        if type(self.pitch) is not int or not -12 <= self.pitch <= 12:
            raise TTSError('invalid_pitch')
        if isinstance(self.instructions, str) or not isinstance(self.instructions, (tuple, list)) or not all(isinstance(x, str) and x.strip() for x in self.instructions):
            raise TTSError('instructions_must_be_string_array')
        object.__setattr__(self, 'instructions', tuple(self.instructions))
        if self.output_format != {'format': 'pcm', 'sample_rate': 48000}:
            raise TTSError('pcm_48000_required_for_this_adapter')
        if self.enable_subtitle is not True or self.aigc_watermark is not True or self.aigc_metadata is not True:
            raise TTSError('alignment_and_aigc_marking_required')
        if self.pcm_sample_width != 2 or self.pcm_channels != 1:
            raise TTSError('unsupported_pcm_interpretation')
        if not isinstance(self.language_code, str) or not re.fullmatch(r'[A-Za-z0-9-]{2,40}', self.language_code):
            raise TTSError('invalid_language')
        for name in ['timeout_seconds', 'total_timeout_seconds']:
            value=getattr(self,name)
            if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 1 <= value <= 600:
                raise TTSError('invalid_timeout')

    @classmethod
    def load(cls, path=None, **overrides):
        data=json.loads(Path(path).read_text()) if path else {}
        if not isinstance(data,dict) or set(data)-set(cls.__dataclass_fields__):
            raise TTSError('unknown_or_secret_config_field')
        data.update({k:v for k,v in overrides.items() if v is not None})
        return cls(**data)

    @property
    def settings_hash(self):
        data=asdict(self)
        for k in ['timeout_seconds','total_timeout_seconds']:data.pop(k)
        return digest(canonical(data))

    def request(self, text: str):
        self.__post_init__()
        if not isinstance(text,str) or not text.strip() or len(text)>10000:
            raise TTSError('invalid_text_length')
        return {
            'text':text, 'model_id':self.model_id, 'language_code':self.language_code,
            'voice_settings':{'speed':self.speed,'volume':self.volume,'pitch':self.pitch,'instructions':list(self.instructions)},
            'output_format':dict(self.output_format),'enable_subtitle':True,
            'text_normalization':True,
            'watermark':{'aigc_watermark':True,'aigc_metadata':{
                'enable':True,'content_producer':'Volcengine Doubao Seed TTS 3.0',
                'content_propagator':'AutoClip local workflow',
            }},
        }

    @property
    def url(self):
        return ORIGIN+'/api/v3/text-to-speech/'+urllib.parse.quote(self.voice_id,safe='')+'/streaming'


def jsonl_events(chunks: Iterable[bytes], max_line=4*1024*1024):
    """Split on bytes, decoding UTF-8 only after a complete JSONL line exists."""
    buffer=b''
    for chunk in chunks:
        if not isinstance(chunk,bytes):raise TTSError('invalid_stream_chunk')
        buffer+=chunk
        while b'\n' in buffer:
            line,buffer=buffer.split(b'\n',1)
            if len(line)>max_line:raise TTSError('stream_line_too_large')
            if line.strip():yield decode_event(line)
        if len(buffer)>max_line:raise TTSError('stream_line_too_large')
    if buffer.strip():yield decode_event(buffer)


def decode_event(line):
    try:value=json.loads(line.decode('utf-8'))
    except (UnicodeDecodeError,json.JSONDecodeError):raise TTSError('invalid_jsonl') from None
    if not isinstance(value,dict) or not isinstance(value.get('event'),str):
        raise TTSError('invalid_event_envelope')
    return value


def assemble(chunks, pcm_file, max_audio_bytes=100*1024*1024):
    ready=False;closed=False;size=0;alignments=[];counts={}
    for event in jsonl_events(chunks):
        kind=event['event'];counts[kind]=counts.get(kind,0)+1
        if kind=='error':raise TTSError('provider_error_event')
        if closed:raise TTSError('event_after_closed')
        if kind=='ready':
            if ready:raise TTSError('duplicate_ready')
            ready=True
        elif kind=='audio':
            if not ready:raise TTSError('audio_before_ready')
            try:part=base64.b64decode(event['audio'],validate=True)
            except (KeyError,TypeError,binascii.Error,ValueError):raise TTSError('invalid_audio_base64') from None
            size+=len(part)
            if size>max_audio_bytes:raise TTSError('audio_too_large')
            pcm_file.write(part)
        elif kind=='alignment':
            if not ready:raise TTSError('alignment_before_ready')
            if not isinstance(event.get('text'),str) or not isinstance(event.get('words'),list):
                raise TTSError('invalid_alignment_envelope')
            alignments.append(event)
        elif kind=='final':
            if not ready or event.get('is_final') is not True or event.get('reason')!=FINAL_REASON:
                raise TTSError('unsuccessful_final')
            closed=True
            # CLOSED is the protocol termination signal. Do not wait for the
            # server to close an otherwise persistent HTTP connection.
            break
        else:
            # Protocol changes are not silently treated as successful audio.
            raise TTSError('unsupported_event')
    if not closed:raise TTSError('truncated_stream')
    if not size:raise TTSError('empty_audio')
    if size%2:raise TTSError('incomplete_pcm_sample')
    return alignments,counts


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise TTSError('credential_redirect_blocked')


class HTTPTransport:
    live=True
    def chunks(self,url,body,settings):
        key=os.environ.get(KEY_ENV,'').strip()
        if not key:raise TTSError('missing_api_key')
        headers={'X-Api-Key':key,'Content-Type':'application/json','Accept':'text/plain','X-Request-Id':str(uuid.uuid4())}
        request=urllib.request.Request(url,data=canonical(body),headers=headers,method='POST')
        start=time.monotonic()
        try:
            opener=urllib.request.build_opener(_NoRedirect())
            with opener.open(request,timeout=settings.timeout_seconds) as response:
                if response.status!=200:raise TTSError('unexpected_http_status')
                while True:
                    if time.monotonic()-start>settings.total_timeout_seconds:
                        raise TTSError('stream_total_timeout')
                    data=response.read1(65536)
                    if not data:break
                    yield data
        except TTSError:raise
        except urllib.error.HTTPError as error:
            # Do not log arbitrary server bodies or exception reprs containing
            # request/credential details. No automatic network retry.
            code=error.code
            error.close()
            raise TTSError('http_'+str(code)) from None
        except Exception:raise TTSError('transport_failed') from None


def wrap_wav(pcm: Path, wav: Path, settings: Settings):
    size=pcm.stat().st_size
    if not size or size%(settings.pcm_sample_width*settings.pcm_channels):raise TTSError('invalid_pcm_length')
    with wave.open(str(wav),'wb') as output,pcm.open('rb') as raw:
        output.setnchannels(settings.pcm_channels);output.setsampwidth(settings.pcm_sample_width)
        output.setframerate(settings.output_format['sample_rate'])
        while True:
            chunk=raw.read(65536)
            if not chunk:break
            output.writeframesraw(chunk)
    # A local explicit identification tag supplements requested provider marks.
    comment='AI-generated voice | Doubao Seed TTS 3.0 | AutoClip'.encode()+b'\x00'
    info=b'ICMT'+struct.pack('<I',len(comment))+comment+(b'\x00' if len(comment)%2 else b'')
    data=b'INFO'+info
    with wav.open('ab') as output:output.write(b'LIST'+struct.pack('<I',len(data))+data)
    with wav.open('r+b') as output:output.seek(4);output.write(struct.pack('<I',wav.stat().st_size-8))
    wav.chmod(0o600)
    return size/(settings.output_format['sample_rate']*settings.pcm_sample_width*settings.pcm_channels)


class TTSClient:
    def __init__(self,cache_root,settings=None,transport=None):
        self.root=Path(cache_root);self.settings=settings or Settings()
        self.transport=transport or HTTPTransport()
        # Even a test double cannot approve deployment as a live provider call.
        self.live=type(self.transport) is HTTPTransport
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700);self.root.chmod(0o700)

    def _cached(self,path,key):
        try:
            metadata=json.loads((path/'metadata.json').read_text())
            if metadata['schema']!=SCHEMA or metadata['cache_key']!=key:raise ValueError()
            required={'audio.pcm','audio.wav','alignment.json','captions.srt','remotion.timeline.json'}
            if set(metadata['artifacts'])!=required:raise ValueError()
            if metadata['settings_hash']!=self.settings.settings_hash:raise ValueError()
            for name,sha in metadata['artifacts'].items():
                if Path(name).name!=name or digest((path/name).read_bytes())!=sha:raise ValueError()
            return {'directory':path,'metadata':metadata,'cache_hit':True}
        except Exception:raise TTSError('cache_integrity_failed') from None

    def synthesize(self,text):
        from .timing import aligned_words,subtitle_artifacts
        settings=self.settings;body=settings.request(text)
        key=digest(canonical({'schema':SCHEMA,'voice':settings.voice_id,'request':body,'pcm_width':settings.pcm_sample_width,'pcm_channels':settings.pcm_channels}))
        # Stable IDs preserve cache reuse. The API key is never part of an ID,
        # manifest, request journal, filename, or serialized request body.
        body['watermark']['aigc_metadata'].update(produce_id=key[:32],propagate_id=key[:32])
        target=self.root/key;journal=self.root/(key+'.attempt.json')
        with (self.root/(key+'.lock')).open('a+b') as lock:
            os.chmod(lock.name,0o600);fcntl.flock(lock,fcntl.LOCK_EX)
            if target.exists():return self._cached(target,key)
            # Check missing credentials before marking an attempt as billable.
            if self.live and not os.environ.get(KEY_ENV,'').strip():raise TTSError('missing_api_key')
            if journal.exists():raise TTSError('previous_attempt_requires_explicit_retry')
            write_json(journal,{'state':'in_flight','cache_key':key,'started':time.time()})
            temporary=Path(tempfile.mkdtemp(prefix='.tts-',dir=self.root))
            start=time.monotonic()
            try:
                with (temporary/'audio.pcm').open('wb') as pcm:
                    stream=self.transport.chunks(settings.url,body,settings)
                    try:alignments,counts=assemble(stream,pcm)
                    finally:
                        if hasattr(stream,'close'):stream.close()
                duration=wrap_wav(temporary/'audio.pcm',temporary/'audio.wav',settings)
                words=aligned_words(alignments,duration)
                write_json(temporary/'alignment.json',{'source':'provider_http_v3_alignment','events':alignments,'words':words})
                srt,timeline=subtitle_artifacts(words,duration)
                (temporary/'captions.srt').write_text(srt,encoding='utf-8')
                write_json(temporary/'remotion.timeline.json',timeline)
                metadata={'schema':SCHEMA,'cache_key':key,'settings_hash':settings.settings_hash,
                    'voice_id':settings.voice_id,'model_id':settings.model_id,'duration_seconds':duration,
                    'elapsed_seconds':round(time.monotonic()-start,4),'created_at':time.time(),
                    'live_http_transport':self.live,'event_counts':counts,'request':body,'source_document':DOC_URL,
                    'pcm_interpretation':{'encoding':'s16le','channels':1,'sample_rate':48000,'status':'local_assumption_pending_live_sample_validation'},
                    'ai_identification':{'label':'AI生成配音','provider_audible_watermark_requested':True,'provider_implicit_metadata_requested':True,'watermark_forensic_verification':'not_performed','retain_full_audio_tail':True},
                    'artifacts':{name:digest((temporary/name).read_bytes()) for name in ['audio.pcm','audio.wav','alignment.json','captions.srt','remotion.timeline.json']}}
                write_json(temporary/'metadata.json',metadata)
                for p in temporary.iterdir():p.chmod(0o600)
                temporary.rename(target)
                write_json(journal,{'state':'completed','cache_key':key,'completed':time.time()})
                return {'directory':target,'metadata':metadata,'cache_hit':False}
            except Exception as error:
                code=error.code if isinstance(error,TTSError) else 'synthesis_failed'
                write_json(journal,{'state':'failed_or_uncertain','cache_key':key,'code':code,'failed':time.time()})
                raise TTSError(code) from None
            finally:
                if temporary.exists():shutil.rmtree(temporary)

    def allow_explicit_retry(self,key):
        """An explicit CLI action only; archive the failed journal, never auto-retry."""
        if not re.fullmatch('[0-9a-f]{64}',key):raise TTSError('invalid_cache_key')
        with (self.root/(key+'.lock')).open('a+b') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            if (self.root/key).exists():raise TTSError('cached_audio_must_not_be_overwritten')
            old=self.root/(key+'.attempt.json')
            if not old.exists():raise TTSError('no_previous_attempt')
            old.rename(self.root/(key+'.attempt.archived-'+uuid.uuid4().hex+'.json'))
