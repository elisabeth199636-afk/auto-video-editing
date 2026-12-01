"""Additive workflow boundary. Legacy remains the default, cloud is gated.

The existing producer is supplied as a callback and is never rewritten here.
With no successful live pilot, this boundary returns the legacy result.
"""
import json
import shutil
import uuid
from pathlib import Path
from .client import TTSClient,TTSError,Settings,write_json,digest


def export_new(result,output_directory):
    destination=Path(output_directory)
    # Exclusive creation: never overwrite a previous video/project/export.
    destination.mkdir(parents=True,exist_ok=False)
    try:
        for name in ['audio.pcm','audio.wav','alignment.json','captions.srt','remotion.timeline.json','metadata.json']:
            shutil.copy2(result['directory']/name,destination/name)
        write_json(destination/'export.json',{'provider':'doubao_seed_tts_3','cache_hit':result['cache_hit'],'label':'AI生成配音','cache_key':result['metadata']['cache_key']})
    except BaseException:
        # This directory belongs exclusively to this attempted export.
        shutil.rmtree(destination)
        raise
    return destination


def pilot_receipt(result,output_directory):
    meta=result['metadata']
    if not meta['live_http_transport']:raise TTSError('test_transport_cannot_approve_live_pilot')
    directory=export_new(result,output_directory)
    duration_ok=10<=meta['duration_seconds']<=25
    # Technical transport acceptance, not a claim of listening/voice approval.
    receipt={'schema':'doubao-live-pilot-1','status':'technical_success_pending_listening' if duration_ok else 'pilot_duration_review_required',
        'live':True,'cache_key':meta['cache_key'],'settings_hash':meta['settings_hash'],
        'voice_id':meta['voice_id'],'model_id':meta['model_id'],
        'duration_seconds':meta['duration_seconds'],'duration_in_pilot_range':duration_ok,'audio_sha256':meta['artifacts']['audio.wav'],
        'listening_review':'pending','pcm_contract_review':'pending','watermark_forensics':'not_performed'}
    write_json(directory/'pilot-receipt.json',receipt)
    return directory


def validate_pilot(path,client):
    try:
        path=Path(path);receipt=json.loads(path.read_text());meta=client._cached(client.root/receipt['cache_key'],receipt['cache_key'])['metadata']
        if receipt.get('schema')!='doubao-live-pilot-1' or not receipt.get('live') or not meta['live_http_transport']:
            raise ValueError()
        if not 10<=meta['duration_seconds']<=25 or receipt['audio_sha256']!=meta['artifacts']['audio.wav']:
            raise ValueError()
        if receipt['settings_hash']!=client.settings.settings_hash or meta['settings_hash']!=client.settings.settings_hash:
            raise ValueError()
        # Raw PCM shape is not stated on the linked V3 HTTP page. Don't activate
        # the workflow before this real pilot is listened to and its WAV checked.
        if receipt.get('listening_review')!='passed' or receipt.get('pcm_contract_review')!='passed':
            raise TTSError('pilot_listening_and_pcm_review_pending')
    except TTSError:raise
    except Exception:raise TTSError('live_pilot_required') from None


def synthesize_or_fallback(text,legacy,*,mode='legacy',cache_root=None,settings=None,pilot=None,output_root=None,transport=None):
    """legacy is a zero-argument callback returning the prior pipeline's result.

    No cloud request in the default mode, on missing pilot or missing key. Any
    cloud failure delegates to legacy exactly once; failures never replace it
    with a partially synthesized or mixed-voice narration.
    """
    if mode=='legacy':return {'provider':'legacy','result':legacy(),'fallback':False}
    if mode!='doubao_seed_tts_3':raise TTSError('unknown_provider')
    try:
        if cache_root is None or output_root is None:raise TTSError('missing_extension_paths')
        client=TTSClient(cache_root,settings,transport)
        validate_pilot(pilot,client)
        result=client.synthesize(text)
        directory=export_new(result,Path(output_root)/('tts-'+uuid.uuid4().hex))
        return {'provider':'doubao_seed_tts_3','directory':directory,'metadata':result['metadata'],'fallback':False}
    except Exception as error:
        code=error.code if isinstance(error,TTSError) else 'optional_tts_failed'
        return {'provider':'legacy','result':legacy(),'fallback':True,'reason':code}


def accept_pilot(path,cache_root,*,heard_audio,pcm_verified,settings=None):
    """Explicit local post-listening action. Never called by tests or synthesis."""
    if not heard_audio or not pcm_verified:raise TTSError('pilot_review_required')
    path=Path(path);receipt=json.loads(path.read_text())
    if receipt.get('schema')!='doubao-live-pilot-1' or not receipt.get('live'):raise TTSError('live_pilot_required')
    client=TTSClient(cache_root,settings)
    result=client._cached(client.root/receipt['cache_key'],receipt['cache_key'])
    if not result['metadata']['live_http_transport']:raise TTSError('live_pilot_required')
    if digest((result['directory']/'audio.wav').read_bytes())!=receipt['audio_sha256']:raise TTSError('pilot_audio_changed')
    receipt.update(listening_review='passed',pcm_contract_review='passed',status='ready_for_optional_adapter')
    write_json(path,receipt)
