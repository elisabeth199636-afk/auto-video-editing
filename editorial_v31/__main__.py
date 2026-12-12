import argparse
import json
from pathlib import Path
from .profile import agent_files,load

def main():
    parser=argparse.ArgumentParser(description='AutoClip V3.1 视觉规范和后处理')
    commands=parser.add_subparsers(dest='command',required=True)
    guide=commands.add_parser('read-guide')
    guide.add_argument('--library')
    tokens=commands.add_parser('tokens')
    tokens.add_argument('--library')
    tokens.add_argument('--output',type=Path)
    view=commands.add_parser('render')
    for name in ('original','timeline','output','work','assets','beats','font'):
        view.add_argument('--'+name,type=Path,required=name in {'original','timeline','output','work'})
    view.add_argument('--edition',choices=['3.1','3.2'],default='3.1')
    view.add_argument('--limit',type=float)
    view.add_argument('--library')
    args=parser.parse_args()
    if args.command=='read-guide':
        for path in agent_files(args.library):
            print(str(path)+'\n'+path.read_text(encoding='utf-8'))
        return
    if args.command=='tokens':
        text=json.dumps(load(args.library),ensure_ascii=False,indent=2)
        if args.output:
            with args.output.open('x',encoding='utf-8') as f:f.write(text)
        else: print(text)
        return
    from .run import render
    from editorial_v3.director import read
    from editorial_v3.render import DEFAULT_INDEX
    info=render(args.original,read(args.timeline),args.output,args.work,index=args.assets or DEFAULT_INDEX,
                beats=read(args.beats) if args.beats else None,font=str(args.font) if args.font else None,
                limit=args.limit,library=args.library,edition=args.edition)
    print(json.dumps({k:info[k] for k in ('output','run','duration','status')},ensure_ascii=False))

if __name__=='__main__':main()
