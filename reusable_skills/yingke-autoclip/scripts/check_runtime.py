#!/usr/bin/env python3
"""Read-only local discovery. Never prints secrets or starts an API call."""
import argparse,importlib.util,json,os,sys
from pathlib import Path

CONFIG=Path(__file__).resolve().parents[1]/'references/local-runtime.json'

def locations(runtime_root=None):
    local=CONFIG.with_name('local-runtime.local.json')
    config=json.loads((local if local.exists() else CONFIG).read_text(encoding='utf-8'))
    candidate=runtime_root or os.environ.get(config['runtime_override_env']) or config['runtime_root']
    root=Path(candidate).expanduser()
    if not root.is_absolute():root=Path(__file__).resolve().parents[3]/root
    root=root.resolve()
    if str(root) not in sys.path:sys.path.insert(0,str(root))
    from local_runtime import skill_config
    config=skill_config(config)
    return config,root


def report(runtime_root=None):
    config,root=locations(runtime_root)
    checks={name:(root/name).is_file() for name in config['required_modules']}
    tools={name:{'path':config[name],'available':os.access(config[name],os.X_OK)} for name in ['ffmpeg','ffprobe']}
    font={'path':config['font_source'],'available':Path(config['font_source']).is_file(),'license_available':Path(config['font_license']).is_file()}
    pillow=importlib.util.find_spec('PIL') is not None
    optional={name:(root/path).is_file() for name,path in config.get('optional_modules',{}).items()}
    okay=all(checks.values()) and all(t['available'] for t in tools.values()) and font['available'] and font['license_available'] and pillow
    return {'workflow':config['display_name'],'preset_id':config['preset_id'],'runtime_root':str(root),'runtime_found':root.is_dir(),'output_root':config['output_root'],'modules':checks,'optional_modules':optional,'tools':tools,'font':font,'python':sys.executable,'pillow_available':pillow,'key_present_in_this_process':bool(os.environ.get(config['tts']['key_env'],'').strip()),'key_value_reported':False,'network_calls':0,'runtime_status':'ready' if okay else 'missing_local_requirements','note':'No credential is needed for this check; API permissions and account quota are not probed.'}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--runtime-root')
    result=report(parser.parse_args().runtime_root)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    return 0 if result['runtime_status']=='ready' else 2

if __name__=='__main__':raise SystemExit(main())
