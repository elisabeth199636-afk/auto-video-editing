"""No installation: delegates capture to AutoClip's existing Python if needed."""
import argparse,importlib.util,json,os,subprocess,sys
from pathlib import Path
from .store import Store,write

PYTHON='/Applications/AutoClip Desktop.app/Contents/Resources/resources/python/bin/python3.13'

def main():
    p=argparse.ArgumentParser(description='News Evidence Engine — optional, local, no paid API')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor')
    c=sub.add_parser('collect');c.add_argument('--request',type=Path,required=True);c.add_argument('--store',type=Path,required=True);c.add_argument('--storage-state',type=Path)
    a=sub.add_parser('approve');a.add_argument('--store',type=Path,required=True);a.add_argument('--asset-id',required=True);a.add_argument('--receipt',type=Path,required=True)
    i=sub.add_parser('import');i.add_argument('--store',type=Path,required=True);i.add_argument('--url',required=True);i.add_argument('--image',type=Path,required=True);i.add_argument('--metadata',type=Path)
    r=sub.add_parser('render');r.add_argument('--store',type=Path,required=True);r.add_argument('--bindings',type=Path,required=True);r.add_argument('--input',type=Path,required=True);r.add_argument('--output',type=Path,required=True);r.add_argument('--enable',action='store_true');r.add_argument('--tokens',type=Path);r.add_argument('--research-preview',action='store_true')
    args=p.parse_args()
    if args.command in ['collect','doctor'] and not importlib.util.find_spec('playwright') and Path(PYTHON).is_file():
        env=dict(os.environ);env.pop('VOLCENGINE_TTS_API_KEY',None)
        return subprocess.call([PYTHON,'-B','-m','news_evidence',*sys.argv[1:]],env=env)
    if args.command=='doctor':
        from news_production.render import FF,FP
        print(json.dumps({'playwright':bool(importlib.util.find_spec('playwright')),'trafilatura_optional':bool(importlib.util.find_spec('trafilatura')),'chrome':Path('/Applications/Google Chrome.app').is_dir(),'ffmpeg':Path(FF).is_file(),'ffprobe':Path(FP).is_file(),'python':sys.executable,'new_packages_installed':False,'api_calls':0},indent=2));return 0
    store=Store(args.store)
    if args.command=='collect':
        from .browser import collect
        requests=json.loads(args.request.read_text());results=[]
        for index,request in enumerate(requests['sources']):
            try:
                asset=collect(store,request['url'],request.get('kind','news'),request.get('keywords',[]),request.get('summary'),request.get('summary_verified',False),str(args.storage_state) if args.storage_state else None)
                results.append({k:asset.get(k) for k in ['asset_id','source_url','capture_status','error_code','failure_stage']})
            except Exception as error:
                store.log('request','invalid_source_request',source_index=index,error_type=type(error).__name__)
                results.append({'source_index':index,'capture_status':'invalid_request','error_code':type(error).__name__})
        write(store.root/'last-collection.json',results);print(json.dumps(results,ensure_ascii=False));return 0
    if args.command=='approve':print(json.dumps(store.approve(args.asset_id,json.loads(args.receipt.read_text())),ensure_ascii=False));return 0
    if args.command=='import':
        metadata=json.loads(args.metadata.read_text()) if args.metadata else None
        print(json.dumps(store.import_screenshot(args.url,args.image,metadata),ensure_ascii=False));return 0
    if args.command=='render':
        from .video import enhance_video
        result=enhance_video(args.input,args.output,store,json.loads(args.bindings.read_text()),enabled=args.enable,release=not args.research_preview,tokens=args.tokens)
        print(json.dumps(result,ensure_ascii=False,indent=2));return 0 if result['status'] in ['disabled','enhanced'] else 2

if __name__=='__main__':raise SystemExit(main())
