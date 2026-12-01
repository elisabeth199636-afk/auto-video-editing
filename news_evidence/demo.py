"""Verified historical NASA news: 84s visual acceptance, no TTS/network call."""
import argparse,json,re,shutil
from pathlib import Path
from PIL import Image,ImageDraw
from episode_production.render import Renderer as BaseRenderer
from news_production.render import ease
from tts_extension.timing import _stamp
from .store import Store,write
from .components import load_tokens,Painter
from .integration import attach
from .video import enhance_video,probe

PARAGRAPHS=[
 'AI上太空，不是给卫星装一个聊天框。把NASA几项公开演示放在一起看，它们解决的任务，其实并不一样。',
 '第一类，是在轨挑选拍摄目标。NASA在2025年7月24日报道，Dynamic Targeting让卫星先观察前方，再判断哪里适合拍地面，减少云层挡住镜头的情况。',
 '报道说，这个过程大约需要六十到九十秒，测试不需要地面人员介入。但测试成功，不等于所有卫星都已经普及了这项能力。',
 '第二类，是让多颗卫星协作。NASA在2025年2月4日介绍的Starling演示，使用四颗CubeSat小卫星，测试自主协作和运行。重点在协同，而不是聊天。',
 '第三类，是把模型送上轨道。2026年5月7日，NASA介绍Prithvi地理空间基础模型在两处在轨平台上的演示。这与选择拍摄目标，属于不同的任务。',
 '所以，看AI航天新闻，要分清：运行的是什么系统，实际完成什么测试，哪些能力还不能据此推断。模型、拍摄调度和多星协作，别混成同一个故事。',
]
DURATIONS=[10,16,14,15,15,14]
TITLES=['AI上太空，三种不同任务','第一种：选择拍摄目标','这次测试，做到了什么','第二种：多颗卫星协作','第三种：模型在轨演示','别把不同能力混在一起']
URLS=[
 'https://www.nasa.gov/science-research/earth-science/how-nasa-is-testing-ai-to-make-earth-observing-satellites-smarter/',
 'https://www.nasa.gov/centers-and-facilities/ames/nasa-demonstrates-software-brains-shared-across-satellite-swarms/',
 'https://science.nasa.gov/science-research/ai-foundation-model-in-orbit/',
]

def timeline():
    result={'duration':sum(DURATIONS),'durationInFrames':sum(DURATIONS)*30,'fps':30,'scenes':[],'cues':[],'timingSource':'editorial_reading_NOT_audio_alignment'};t=0
    for i,(text,duration) in enumerate(zip(PARAGRAPHS,DURATIONS),1):
        result['scenes'].append({'scene':i,'start':t,'end':t+duration,'narration':text,'title':TITLES[i-1]})
        parts=re.findall(r'[^，。；？！]+[，。；？！]?',text);length=sum(map(len,parts));start=t
        for part in parts:
            end=start+duration*len(part)/length;result['cues'].append({'id':len(result['cues'])+1,'scene':i,'start':start,'end':end,'text':part});start=end
        t+=duration
    return result

class Renderer(BaseRenderer):
    def __init__(self,story,tokens,labels=None):
        self.timeline=story;self.theme={**tokens,'background':tokens['background'],'dark':'#171717','brand':tokens['accent'],'light_brand':'#E9C4AF','green':'#227D60','line':tokens['border']};self.fonts={};self.layers={};self.errors=[];self.fallback_scenes=set();self.export_comment='NASA原始日期报道回顾；原创信息图与已审阅文字截图；无配音画面验收版'
        self.captions={}
        self.labels=labels or {'tag':'SCIENCE / EVIDENCE','heading':'NASA公开报道回顾 · 2025—2026','source':'来源：NASA · 原始日期随截图标注','credit':'独立编辑 · 非NASA官方作品','status':'画面验收 · 无配音 · 阅读时间轴'}
        for c in story['cues']:
            im=Image.new('RGBA',(820,208))
            for i,row in enumerate(self.rows(c['text'],43,800)):
                s=self.sprite(row,43,self.theme['ink']);im.paste(s,((820-s.width)//2,10+i*59),s)
            self.captions[c['id']]=im
    def frame(self,t,mode='motion',**kwargs):
        c=self.theme;s=next((s for s in self.timeline['scenes'] if s['start']<=t<s['end']),self.timeline['scenes'][-1]);age=t-s['start'];q=1 if mode=='basic' else ease(age/.7)
        im=Image.new('RGB',(1080,1920),c['background']);d=ImageDraw.Draw(im)
        self.put(im,self.labels['tag'],(80,130),28,c['brand']);self.put(im,self.labels['heading'],(80,195),30)
        d.line((80,270,900,270),fill=c['line'],width=2)
        self.put(im,f'{s["scene"]:02d} / {len(self.timeline["scenes"]):02d}',(80,322),28,c['brand'])
        self.paragraph(im,s['title'],(80,460),73,820,leading=1.45)
        items=[('模型在轨','Prithvi'),('拍摄调度','Dynamic Targeting'),('多星协作','Starling')]
        for i,(a,b) in enumerate(items):
            y=740+i*170;self.panel(im,(80,y,900,y+135))
            self.put(im,a,(110,y+23),47,progress=q);self.put(im,b,(500,y+51),27,c['brand'],progress=q)
        self.put(im,'原创信息卡 · 对照原始报道',(80,1300),28,c['muted'])
        d.line((80,1366,900,1366),fill=c['line'],width=2)
        cue=next((c for c in self.timeline['cues'] if c['start']<=t<c['end']),None)
        if cue:im.paste(self.captions[cue['id']],(80,1395),self.captions[cue['id']])
        self.put(im,self.labels['source'],(80,1618),28,c['muted'])
        self.put(im,self.labels['credit'],(80,1663),27,c['muted'])
        self.put(im,self.labels['status'],(80,1738),25,c['muted'])
        d.rectangle((80,1810,900,1814),fill=c['line']);d.rectangle((80,1810,80+round(820*t/self.timeline['duration']),1814),fill=c['brand'])
        return im

def bindings(story,assets):
    specs=[(0,'NewsCollage','title',assets[0]['title']),(0,'NewsHighlight','paragraph-1','look ahead along its orbital path'),(0,'NewsHighlight','paragraph-9','60 to 90 seconds'),(1,'NewsHighlight','paragraph-6','four CubeSat satellites'),(2,'NewsHighlight','paragraph-1','two in-orbit platforms')]
    result=[]
    for s,(n,component,view,evidence) in zip(story['scenes'],specs):
        a=assets[n]
        if evidence not in a['evidence_text']+'\n'+a['title']:raise ValueError('demo_claim_not_in_primary_source')
        b={'scene_id':s['scene'],'narration':s['narration'],'start_time':s['start'],'end_time':s['end'],'asset_type':a['asset_type'],'asset_id':a['asset_id'],'source_url':a['source_url'],'evidence_text':evidence,'relevance_score':1.0,'context_verified':True,'match_method':'editorial_context_review_not_ML_probability','source_start_time':None,'source_end_time':None,'highlight_regions':next(v['highlight_regions'] for v in a['views'] if v['view_id']==view),'animation_type':component,'rights_status':a['usage_status'],'fallback_asset':'original_summary','view_id':view,'display_title':s['title']}
        if s['scene']==1:b.update(asset_ids=[a['asset_id'] for a in assets],view_ids=['title']*3)
        if s['scene']==2:b.update(key_takeaway='先观察，再决定拍哪里',highlight_regions=[r for r in b['highlight_regions'] if r['keyword']=='AI'])
        if s['scene']==3:b.update(focus_keyword='90 seconds',key_takeaway='60—90 秒',takeaway_size=100)
        if s['scene']==4:b.update(focus_keyword='four CubeSat',key_takeaway='4颗卫星，自主协作')
        if s['scene']==5:b.update(focus_keyword='Prithvi',key_takeaway='2处在轨平台')
        result.append(b)
    return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--task',type=Path,required=True);args=p.parse_args();task=args.task.resolve();store=Store(task/'06_Graphics/evidence')
    if any((task/name).exists() for name in ['storyboard.json','script.txt','10_Output/01_Basic_无配音.mp4']):raise FileExistsError('Demo requires a fresh task containing captures only; existing project protected.')
    assets=[next(a for a in reversed(store.data['assets']) if a['source_url']==url and a['capture_status']=='captured') for url in URLS]
    for d in ['01_Sources','02_Documents','03_Reference','04_Footage','05_Stock','06_Graphics','07_Audio','08_Subtitles','09_Storyboard','10_Output']:(task/d).mkdir(exist_ok=True)
    story=timeline();mapping=bindings(story,assets);tokens=load_tokens();write(task/'06_Graphics/evidence-tokens.json',tokens)
    write(task/'storyboard.json',story);write(task/'09_Storyboard/evidence-bindings.json',mapping)
    write(task/'07_Audio/narration.txt','\n\n'.join(PARAGRAPHS));write(task/'script.txt','AI上太空：三种不同任务\n\n'+'\n\n'.join(PARAGRAPHS))
    write(task/'08_Subtitles/阅读预览_非配音对齐.srt','\n\n'.join(f"{c['id']}\n{_stamp(c['start'])} --> {_stamp(c['end'])}\n{c['text']}" for c in story['cues'])+'\n')
    selected=[{'asset_id':a['asset_id'],'url':a['source_url'],'published_at':a['published_at'],'rights_scope':(a.get('rights_receipt') or {}).get('allowed_views',[])} for a in assets]
    if not all(store.can_publish(a,'title') for a in assets):raise ValueError('demo_title_rights_not_approved')
    write(task/'01_Sources/facts.json',{'core_verified':True,'kind':'historical_technology_news_review_not_breaking_news','sources':selected,'claims':[{'scene':b['scene_id'],'source_url':b['source_url'],'exact_source_span':b['evidence_text']} for b in mapping]})
    write(task/'09_Storyboard/preflight.json',{'facts':'verified against primary texts','selected_media':'approved text crops only','full_page_captures':'research_only','source_dates':'original 2025/2026 dates displayed','voice':'not_invoked','timeline':'editorial_reading_only','third_party_clips_used':False})
    base=Renderer(story,tokens);base_report=base.encode(task/'10_Output/01_Basic_无配音.mp4',mode='basic')
    attach(base,store,mapping,enabled=True,release=True)
    demo_report=base.encode(task/'09_Storyboard/15秒新闻证据动效测试.mp4',duration=15)
    main_report=enhance_video(task/'10_Output/01_Basic_无配音.mp4',task/'10_Output/02_新闻证据增强_84秒_无配音.mp4',store,mapping,enabled=True,release=True)
    if main_report['status']!='enhanced':raise ValueError('demo_enhancement_failed_original_preserved')
    sheet=Image.new('RGB',(972,1152))
    for i,s in enumerate(story['scenes']):
        image=base.frame(s['start']+(s['end']-s['start'])*.7);image.save(task/f'09_Storyboard/scene-{i+1}.png');image.thumbnail((324,576));sheet.paste(image,(i%3*324,i//3*576))
    sheet.save(task/'09_Storyboard/分镜总览.png')
    cover=Image.new('RGB',(1080,1920),'#111517');painter=Painter(tokens)
    painter.put(cover,'AI 上太空',(90,480),138,'#F4F0E8');painter.put(cover,'三种不同路线',(90,720),116,'#E7875D')
    ImageDraw.Draw(cover).line((90,950,980,950),fill='#394144',width=3)
    for i,text in enumerate(['模型在轨','拍摄调度','多星协作']):painter.put(cover,text,(100,1090+i*145),64,'#F4F0E8')
    cover.save(task/'10_Output/封面_1080x1920.png')
    write(task/'10_Output/render-summary.json',{'basic':base_report,'15s':demo_report,'evidence':main_report,'api_calls':0,'new_models_downloaded':0,'audio_status':'silent visual acceptance only'})
    write(task/'publish_copy.txt','AI上太空，不是同一种能力。\n\n这次回看NASA三篇公开报道：动态挑选拍摄目标、多星协作、地理空间模型在轨演示。分清测试对象、已经完成的演示和能力边界。\n\n原报道日期：2025-02-04、2025-07-24、2026-05-07。资料回顾，非即时新闻。独立编辑，非NASA官方作品。此文件为无配音画面验收版。\n\n#人工智能 #航天科技 #科技新闻 #卫星 #AI应用\n')
    print(json.dumps(main_report,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
