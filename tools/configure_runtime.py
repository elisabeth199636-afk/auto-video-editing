#!/usr/bin/env python3
"""Configure local paths only; no install/network/credential/API operations."""
import argparse,json,shutil,sys
from datetime import datetime
from pathlib import Path

REPO=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REPO))
from local_runtime import REPO,WORKSPACE,FF,FP,FONT,FONT_LICENSE

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace',type=Path,default=WORKSPACE);p.add_argument('--ffmpeg',default=FF);p.add_argument('--ffprobe',default=FP)
    p.add_argument('--font',default=FONT);p.add_argument('--font-license',default=FONT_LICENSE)
    p.add_argument('--install-skill',action='store_true');p.add_argument('--replace-skill',action='store_true')
    args=p.parse_args()
    values={'workspace_root':str(args.workspace.expanduser().resolve()),'ffmpeg':str(Path(args.ffmpeg).expanduser()),'ffprobe':str(Path(args.ffprobe).expanduser()),'font_source':str(Path(args.font).expanduser()),'font_license':str(Path(args.font_license).expanduser())}
    for key in ['ffmpeg','ffprobe','font_source','font_license']:
        if not Path(values[key]).is_file():raise SystemExit('Missing local requirement: '+key+'; provide its path explicitly.')
    config=REPO/'config';config.mkdir(exist_ok=True)
    profile=config/'runtime.local.json';profile.write_text(json.dumps(values,ensure_ascii=False,indent=2))
    if args.install_skill:
        source=REPO/'reusable_skills/yingke-autoclip';target=Path.home()/'.codex/skills/yingke-autoclip'
        if target.exists():
            if not args.replace_skill:raise SystemExit('Local paths saved; existing skill preserved. Use --replace-skill for an explicit backup and replacement.')
            backup=config/'skill-backups'/datetime.now().strftime('%Y%m%d-%H%M%S');backup.parent.mkdir(parents=True,exist_ok=True)
            shutil.copytree(target,backup);shutil.rmtree(target)
        shutil.copytree(source,target)
        local={**json.loads((source/'references/local-runtime.json').read_text()),**values,'runtime_root':str(REPO),'output_root':str(args.workspace.expanduser().resolve()/'outputs')}
        (target/'references/local-runtime.local.json').write_text(json.dumps(local,ensure_ascii=False,indent=2))
    print(json.dumps({'local_profile':str(profile),'credential_saved':False,'network_calls':0,'skill_installed':args.install_skill},ensure_ascii=False))

if __name__=='__main__':main()
