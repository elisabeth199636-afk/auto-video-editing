"""Existing voiced technology sample, not a new paid production or news release."""
import copy,json,math,subprocess
from pathlib import Path
from .project import Project,save,digest
from .rendering import render_all
from tts2_extension.client import FF

def prepare(output):
    from local_runtime import WORKSPACE
    root=WORKSPACE;sample=root/'outputs/2026-11-28_Karpathy_AI实操_第01期'
    timeline=json.loads((sample/'09_Storyboard/第一期_咪仔2.0_实际时间轴.json').read_text())
    cues=[c for c in timeline['cues'] if c['end']<=44]
    timeline.update(cues=cues,duration=math.ceil((cues[-1]['end']+.3)*30)/30)
    timeline['audio']={'src':str(next(sample.glob('07_Audio/**/完整配音/audio.wav'))),'source_start':0,'speed':1}
    source=sample/'10_Output/02_第一期_咪仔2.0_有声版.mp4'
    asset={'asset_id':'OWN-VIDEO-01','asset_type':'video','local_path':str(source),'description':''.join(c['text'] for c in cues[:2]),'keywords':['AI','上下文','套话'],'source_url':None,'source_in':10,'source_crop':[60,400,900,930],
      'license_status':'approved','permission_verified':True,'context_verified':True,'license_basis':'本项目此前生成的原创图形视频，仅复用自己的无声画面','sha256':digest(source)}
    project=Project.create(output,timeline,'分镜导演 / 既有科技解说验收',[asset])
    project.board['preview_label']='工程验收预览 · 复用既有配音 · 非新新闻发布'
    project.persist('label_engineering_preview')
    return project

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('output');p.add_argument('--render',action='store_true');args=p.parse_args();project=prepare(args.output)
    print(json.dumps(render_all(project) if args.render else {'project':str(project.root),'duration':project.board['duration']},ensure_ascii=False))

if __name__=='__main__':main()
