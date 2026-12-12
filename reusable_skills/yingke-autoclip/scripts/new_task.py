#!/usr/bin/env python3
"""Create a protected task skeleton. Does not render or make network calls."""
import argparse,json,os,re,shutil
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from check_runtime import locations

def save(path,value):
    with path.open('x',encoding='utf-8') as stream:
        stream.write(json.dumps(value,ensure_ascii=False,indent=2) if isinstance(value,(dict,list)) else value)

def create(topic,episode=None,duration=None,mode='motion',output_root=None,runtime_root=None,disable_evidence=False,*,editorial_v3=False,editorial_v31=False,editorial_v32=None):
    config,root=locations(runtime_root)
    slug=re.sub(r'[^\w\u3400-\u9fff-]+','_',topic,flags=re.UNICODE).strip('_')[:72]
    if not slug:raise ValueError('topic needs at least one letter, number or Chinese character')
    if episode is not None and episode<1:raise ValueError('episode must be positive')
    if duration is not None and not 1<=duration<=3600:raise ValueError('duration must be 1–3600 seconds')
    if mode not in ['basic','motion']:raise ValueError('unknown mode')
    output=Path(output_root or config['output_root']).expanduser().resolve();output.mkdir(parents=True,exist_ok=True)
    now=datetime.now(ZoneInfo('Asia/Shanghai'));name=now.strftime('%Y-%m-%d')+'_'+slug+(f'_第{episode:02d}期' if episode else '')
    # Atomic mkdir protects existing tasks, including concurrent runs.
    for version in range(1,10000):
        task=output/(name if version==1 else name+f'_v{version:02d}')
        try:task.mkdir();break
        except FileExistsError:continue
    else:raise FileExistsError('No unused task name')
    for directory in config['output_directories']:(task/directory).mkdir()
    font=Path(config['font_source']);license_path=Path(config['font_license'])
    for source in [font,license_path]:
        if source.is_file():shutil.copy2(source,task/'06_Graphics'/source.name)
    theme={**config['theme'],'font':str(task/'06_Graphics'/font.name)}
    video={**config['video'],'mode':mode,'target_seconds':duration or config['video']['default_target_seconds']}
    job={'schema_version':'yingke-autoclip-task-1','workflow':config['display_name'],'preset_id':config['preset_id'],'topic':topic,'episode':episode,'created_at':now.isoformat(),'runtime_root':str(root),'output_directory':str(task),'video':video,'tts':dict(config['tts']),'status':'initialized_not_produced','gates':{'facts':'pending','selected_asset_rights':'pending','voice':'pending','render':'pending'},'network_calls_on_initialization':0,'prior_projects_modified':False}
    job['news_evidence']={**config.get('news_evidence',{}),'enabled':mode=='motion' and not disable_evidence}
    job['storyboard_director']={'enabled':mode=='motion','module':'storyboard_director','planner':'chat_or_explainable_rules','timing_required':'actual_audio_alignment','failure_policy':'original_video','preview_review':'optional_user_can_request'}
    if editorial_v3:
        job['editorial_v3'] = {'enabled': True}
    if editorial_v31:
        job['editorial_v31'] = {'enabled': True}
    if editorial_v32 is None:
        editorial_v32 = mode=='motion' and not (editorial_v3 or editorial_v31)
    if editorial_v32:
        job['editorial_v32'] = {'enabled': True}
    save(task/'task.json',job);save(task/'06_Graphics/theme.json',theme)
    save(task/'manifest.json',{'schema':'yingke-assets-1','assets':[],'release_gate':'pending_facts_rights_and_production'})
    save(task/'storyboard.json',{'schema':'yingke-storyboard-1','scenes':[],'cues':[],'timing_source':'not_planned'})
    save(task/'script.txt','尚未生成旁白。\n');save(task/'fact_check.txt','尚未核验本任务事实。\n')
    save(task/'visual_review.txt','尚未制作或验收视频。\n');save(task/'publish_copy.txt','尚未生成发布文案。\n')
    return task

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--topic',required=True);p.add_argument('--episode',type=int);p.add_argument('--duration',type=int)
    p.add_argument('--mode',choices=['basic','motion'],default='motion');p.add_argument('--output-root');p.add_argument('--runtime-root');p.add_argument('--disable-evidence',action='store_true')
    p.add_argument('--editorial-v3',action='store_true',help='启用可选的 V3 混合媒介画面')
    p.add_argument('--editorial-v31',action='store_true',help='启用可选的 V3.1 视觉编排与预检')
    p.add_argument('--editorial-v32',action=argparse.BooleanOptionalAction,default=None,
                   help='新 Motion 任务默认使用 V3.2，显式旧版本仍走旧流程')
    args=p.parse_args()
    task=create(args.topic,args.episode,args.duration,args.mode,args.output_root,args.runtime_root,args.disable_evidence,editorial_v3=args.editorial_v3,editorial_v31=args.editorial_v31,editorial_v32=args.editorial_v32)
    print(json.dumps({'task':str(task),'status':'initialized_not_produced','network_calls':0},ensure_ascii=False))

if __name__=='__main__':main()
