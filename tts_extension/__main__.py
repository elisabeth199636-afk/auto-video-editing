import argparse
import json
import os
import subprocess
from pathlib import Path
from .client import TTSClient,Settings,TTSError,KEY_ENV
from .workflow import pilot_receipt,validate_pilot,export_new,accept_pilot


PILOT_TEXT='先看清数据，再判断机会。短期反弹，并不等于市场已经见底。我们关注盈利变化，也保留风险条件。以上为人工智能生成配音。'


def main(argv=None):
    p=argparse.ArgumentParser(description='豆包 TTS 3.0 可选配音；Key 仅从本地环境读取。')
    p.add_argument('command',choices=['doctor','preview','synthesize','review-pilot','retry-journal'])
    p.add_argument('--config');p.add_argument('--cache',type=Path,default=Path(__file__).resolve().parent.parent/'private/tts-cache')
    p.add_argument('--out',type=Path);p.add_argument('--input',type=Path);p.add_argument('--pilot',type=Path)
    p.add_argument('--speed',type=float);p.add_argument('--volume',type=float);p.add_argument('--pitch',type=int)
    p.add_argument('--instruction',action='append',dest='instructions');p.add_argument('--voice-id')
    p.add_argument('--play',action='store_true');p.add_argument('--heard-audio',action='store_true');p.add_argument('--pcm-verified',action='store_true')
    p.add_argument('--cache-key');p.add_argument('--allow-possible-duplicate-charge',action='store_true')
    args=p.parse_args(argv)
    try:
        settings=Settings.load(args.config,speed=args.speed,volume=args.volume,pitch=args.pitch,instructions=args.instructions,voice_id=args.voice_id)
        if args.command=='doctor':
            print(json.dumps({'key_configured':bool(os.environ.get(KEY_ENV,'').strip()),'provider':'doubao_seed_tts_3','model':settings.model_id,'voice':settings.voice_id,'endpoint':settings.url,'default_workflow':'legacy','live_request_made':False},ensure_ascii=False));return 0
        client=TTSClient(args.cache,settings)
        if args.command=='retry-journal':
            if not args.allow_possible_duplicate_charge:raise TTSError('explicit_retry_charge_acknowledgement_required')
            client.allow_explicit_retry(args.cache_key or '')
            print(json.dumps({'status':'retry_unlocked_no_request_made'}));return 0
        if args.command=='review-pilot':
            if args.pilot is None:raise TTSError('pilot_receipt_required')
            accept_pilot(args.pilot,args.cache,heard_audio=args.heard_audio,pcm_verified=args.pcm_verified,settings=settings)
            print(json.dumps({'status':'pilot_review_recorded'}));return 0
        if args.out is None:raise TTSError('new_output_directory_required')
        if args.out.exists():raise TTSError('output_exists_will_not_overwrite')
        if args.command=='preview':
            text=args.input.read_text() if args.input else PILOT_TEXT
            if len(text)>120:raise TTSError('pilot_text_limit_120_characters')
        else:
            if args.input is None:raise TTSError('text_file_required')
            validate_pilot(args.pilot,client)
            text=args.input.read_text()
        result=client.synthesize(text)
        directory=pilot_receipt(result,args.out) if args.command=='preview' else export_new(result,args.out)
        print(json.dumps({'status':'success','output':str(directory),'duration_seconds':result['metadata']['duration_seconds'],'cache_hit':result['cache_hit'],'label':'AI生成配音'},ensure_ascii=False))
        if args.play:
            player=Path('/usr/bin/afplay')
            if player.exists():subprocess.run([str(player),str(directory/'audio.wav')],check=True)
            else:print(json.dumps({'playback':'open audio.wav with your audio player'}))
        return 0
    except TTSError as error:
        print(json.dumps({'status':'blocked' if error.code=='missing_api_key' else 'error','code':error.code,'key_environment_variable':KEY_ENV,'live_pilot_verified':False},ensure_ascii=False));return 2
    except Exception:
        # No request bodies, key values, server messages or raw exception repr.
        print(json.dumps({'status':'error','code':'local_io_or_configuration_failed','live_pilot_verified':False}));return 2


if __name__=='__main__':raise SystemExit(main())
