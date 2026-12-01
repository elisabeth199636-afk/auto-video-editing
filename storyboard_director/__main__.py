import argparse,json
from pathlib import Path
from .project import Project,save
from .planning import read_srt,validate

def main():
    p=argparse.ArgumentParser(description='映刻可选分镜导演；不调用TTS或外部模型')
    sub=p.add_subparsers(dest='action',required=True)
    new=sub.add_parser('plan');new.add_argument('--timeline',type=Path);new.add_argument('--srt',type=Path);new.add_argument('--audio',type=Path);new.add_argument('--output',type=Path,required=True);new.add_argument('--title',required=True);new.add_argument('--assets',type=Path);new.add_argument('--script',type=Path)
    for name in ['render','serve','check']:
        cmd=sub.add_parser(name);cmd.add_argument('project',type=Path)
        if name=='render':cmd.add_argument('--shot')
    imp=sub.add_parser('import-plan');imp.add_argument('project',type=Path);imp.add_argument('proposal',type=Path)
    args=p.parse_args()
    if args.action=='plan':
        if args.timeline:timeline=json.loads(args.timeline.read_text())
        elif args.srt and args.audio:
            from .rendering import probe
            timeline={'cues':read_srt(args.srt),'duration':float(probe(args.audio)['format']['duration']),'fps':30,'timingSource':'user_supplied_audio_aligned_srt','audio':{'src':str(args.audio.resolve())}}
        else:p.error('需要--timeline，或--srt与--audio')
        if args.audio:timeline['audio']={'src':str(args.audio.resolve())}
        assets=json.loads(args.assets.read_text())['assets'] if args.assets else []
        project=Project.create(args.output,timeline,args.title,assets,args.script.read_text() if args.script else None)
        print(json.dumps({'project':str(project.root),'shots':len(project.board['shots']),'duration':project.board['duration']},ensure_ascii=False))
    else:
        project=Project(args.project)
        if args.action=='import-plan':project.import_plan(json.loads(args.proposal.read_text()));print('聊天分镜已导入，时钟与锁定检查通过')
        elif args.action=='render':
            from .rendering import render_all,render_shot
            result=render_shot(project,next(s for s in project.board['shots'] if s['shot_id']==args.shot)) if args.shot else render_all(project)
            print(json.dumps(result,ensure_ascii=False))
        elif args.action=='check':validate(project.board);print('连续时钟、字幕归属与镜头结构检查通过')
        else:
            from .server import serve
            server,url=serve(project);print(url,flush=True);server.serve_forever()

if __name__=='__main__':main()
