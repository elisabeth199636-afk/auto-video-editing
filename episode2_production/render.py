"""Episode 2 adapter. Reuses the working typography, timing and MP4 encoder."""
import json,math,re
from pathlib import Path
from PIL import Image,ImageDraw
from episode_production.render import Renderer as BaseRenderer,cover as series_cover
from episode_production.content import THEME as BASE_THEME
from news_production.render import ease
from tts2_extension.timeline import make_timeline,phrase_time
from tts_extension.timing import _stamp
from .content import TASK,PARAGRAPHS,READING_DURATIONS,NAMES,DARK_SCENES,save

THEME={**BASE_THEME,'font':str(TASK/'06_Graphics/NotoSansSC-Medium.ttf')}
TRIGGERS={
 1:['最新事实','你的材料','可靠计算'],
 2:['模型本身','工具刚刚','新的证据'],
 3:['今天','原演示','主办方公告'],
 4:['请查','未确认','点开原链接'],
 5:['具体文件','概括结构','段落或页码','没有说明'],
 6:['上传产品说明书','标注页码','未说明','漏读'],
 7:['计算器或代码','一百二十','八十','五十','二百五十'],
 8:['缺失数据','来源对不对','数据有没有漏','计算假设','事实'],
 9:['最新事实','手头材料','精确计算','仍由你复核'],
}

def reading_timeline():
    t=0;scenes=[];cues=[]
    for i,(p,d) in enumerate(zip(PARAGRAPHS,READING_DURATIONS),1):
        scenes.append({'scene':i,'start':t,'end':t+d,'narration':p,'timing_source':'editorial_reading_NOT_audio_alignment'})
        parts=re.findall(r'[^，。；？！]+[，。；？！]?',p);total=sum(map(len,parts));start=t
        for part in parts:
            end=start+d*len(part)/total
            cues.append({'id':len(cues)+1,'scene':i,'start':start,'end':end,'text':part});start=end
        t+=d
    return {'episode':2,'duration':t,'durationInFrames':round(t*30),'fps':30,'scenes':scenes,'cues':cues,'timingSource':'editorial_reading_NOT_audio_alignment'}

def official_timeline(words,duration):
    timeline,srt=make_timeline(PARAGRAPHS,words,duration)
    end=math.ceil((duration+.7)*30)/30
    timeline.update(episode=2,duration=end,durationInFrames=round(end*30),targetDurationMet=120<=end<=180)
    timeline['scenes'][-1].update(end=end,endFrame=round(end*30))
    return timeline,srt

def srt_text(timeline,offset=0):
    return '\n\n'.join(f"{n+1}\n{_stamp(c['start']+offset)} --> {_stamp(c['end']+offset)}\n{c['text']}" for n,c in enumerate(timeline['cues']))+'\n'

class Renderer(BaseRenderer):
    def __init__(self,timeline,voiced=False):
        self.theme=dict(THEME);self.fonts={};self.layers={};self.timeline=timeline;self.voiced=voiced
        self.errors=[];self.fallback_scenes=set();self.triggers={};self.captions={}
        for s in timeline['scenes']:
            for j,p in enumerate(TRIGGERS[s['scene']]):
                self.triggers[(s['scene'],p)]=(phrase_time(s,p)-s['start']) if s.get('words') else (j+1)*(s['end']-s['start'])/(len(TRIGGERS[s['scene']])+2)
        for c in timeline['cues']:
            color=THEME['background'] if c['scene'] in DARK_SCENES else THEME['ink']
            layer=Image.new('RGBA',(820,208))
            rows=self.rows(c['text'],43,800)
            if len(rows)>3:raise ValueError('caption exceeds safe area')
            for n,row in enumerate(rows):
                sprite=self.sprite(row,43,color);layer.paste(sprite,((820-sprite.width)//2,10+n*59),sprite)
            self.captions[c['id']]=layer

    def stage(self,s,age,static=False):
        i=s['scene'];dark=i in DARK_SCENES;c=self.theme;fg=c['background'] if dark else c['ink']
        muted='#BDB8AF' if dark else c['muted'];accent=c['light_brand'] if dark else c['brand']
        im=Image.new('RGB',(1080,1920),c['dark'] if dark else c['background']);d=ImageDraw.Draw(im)
        p=lambda delay=0,length=.6:1 if static else ease((age-delay)/length)
        cue=lambda text:self.triggers[(i,text)]
        self.put(im,'AI / PRACTICE',(80,130),28,accent)
        self.put(im,'KARPATHY  ·  实操拆解 02',(80,195),30,fg)
        d.line((80,270,900,270),fill=muted,width=2)
        self.put(im,f'{i:02d}  /  {NAMES[i-1]}',(80,322),28,accent)
        def title(a,b=None):
            self.put(im,a,(80,438),84,fg,progress=p())
            if b:self.put(im,b,(80,550),55,accent,progress=p(.3))
        def row(y,label,text,q=1,number=None):
            fill='#272C2D' if dark else '#FFFCF7'
            d.rounded_rectangle((80,y,900,y+154),18,fill=fill,outline=accent if q>.95 else muted,width=2)
            if number:self.put(im,number,(110,y+35),30,accent,progress=q)
            self.put(im,label,(185 if number else 112,y+23),48,fg,progress=q)
            self.put(im,text,(185 if number else 112,y+93),29,muted,progress=q)
        if i==1:
            title('别只和 AI 聊天','先给它选对工具')
            for n,(a,b,phrase) in enumerate([('搜索','要最新事实','最新事实'),('文件','要读你的材料','你的材料'),('程序','要做可靠计算','可靠计算')]):
                row(705+n*190,a,b,p(cue(phrase)),f'0{n+1}')
        elif i==2:
            title('知识，不等于新证据')
            row(650,'模型已有知识','来自训练；不保证覆盖最新事件',p(cue('模型本身')))
            d.line((490,825,490,875),fill=accent,width=3)
            d.line((478,858,490,875,502,858),fill=accent,width=3)
            row(900,'工具带回结果','网页 / 文档内容 / 运行结果',p(cue('工具刚刚')))
            self.put(im,'回到证据，再形成回答',(100,1180),58,accent,progress=p(cue('新的证据')))
        elif i==3:
            title('带时间的问题','先检查是否需要搜索')
            for n,text in enumerate(['今天','最新','最近']):
                x=80+n*280;q=p(cue('今天')+n*.25)
                d.rounded_rectangle((x,700,x+250,820),15,outline=accent,width=3)
                self.put(im,text,(x+44,732),56,fg,progress=q)
            self.put(im,'原演示：追剧的更新日期',(80,904),44,muted,progress=p(cue('原演示')))
            self.panel(im,(80,1020,900,1254),edge=c['brand'])
            self.put(im,'原创示例',(112,1050),28,c['brand'])
            self.put(im,'下周活动，几点开始？',(112,1125),57,progress=p(cue('主办方公告')))
            self.put(im,'去找主办方公告，而非凭印象回答',(80,1300),31,muted)
        elif i==4:
            title('让答案带上来源')
            self.panel(im,(80,630,900,1000),edge=c['brand'])
            self.put(im,'可以直接这样问',(112,660),28,c['brand'])
            text='查主办方官网，确认时间、地点。列出来源和更新时间；找不到就写“未确认”。'
            count=len(text) if static else round(len(text)*p(cue('请查'),2.5))
            self.paragraph(im,text[:count],(112,733),47,745,c['ink'])
            q=p(cue('未确认'));d.rectangle((112,938,112+round(740*q),944),fill=c['brand'])
            row(1060,'点开原链接','检查正文、日期、发布主体',p(cue('点开原链接')))
            self.put(im,'原创提示词示例 · 非实际搜索结果',(80,1300),28,muted)
        elif i==5:
            title('你有材料，就交文件')
            # A document travels into the evidence tray; no fabricated product UI.
            q=p(cue('具体文件'));x=round(80+40*(1-q))
            d.rounded_rectangle((x,635,x+220,910),12,fill='#FFFCF7',outline=c['line'],width=3)
            self.put(im,'PDF',(x+32,675),55,c['brand'])
            for n in range(4):d.line((x+30,785+n*25,x+185,785+n*25),fill=c['line'],width=4)
            for n,(text,phrase) in enumerate([('先概括结构','概括结构'),('定位段落 / 页码','段落或页码'),('列出未说明事项','没有说明')]):
                self.put(im,f'0{n+1}',(365,650+n*100),28,c['brand'])
                self.put(im,text,(430,644+n*100),39,progress=p(cue(phrase)))
            row(1050,'答案能回到原文','不要把资料空白补成事实',p(cue('没有说明')))
            self.put(im,'文档图形为原创示意',(80,1300),28,muted)
        elif i==6:
            title('有结论，也有出处')
            self.panel(im,(80,630,900,845));self.put(im,'提示词',(112,660),27,c['brand'])
            self.paragraph(im,'支持哪些功能？每条标页码；没提到的写“未说明”。',(112,723),43,745)
            q=p(cue('标注页码'))
            for n,(a,b) in enumerate([('支持功能 A','第 3 页'),('未提到功能 B','未说明')]):
                y=900+n*155
                d.line((80,y+120,900,y+120),fill=c['line'],width=2)
                self.put(im,a,(95,y+24),43,progress=q if n==0 else p(cue('未说明')))
                self.put(im,b,(670,y+30),36,c['brand'],progress=q if n==0 else p(cue('未说明')))
            self.put(im,'示意文档 · 页码非真实产品资料',(80,1260),29,muted)
            self.put(im,'扫描件 / 表格 / 图片 → 抽查识别',(80,1310),29,c['brand'],progress=p(cue('漏读')))
        elif i==7:
            title('算账，让程序来做','结果之外，还要有过程')
            values=[120,80,50];phrases=['一百二十','八十','五十']
            for n,(v,phrase) in enumerate(zip(values,phrases)):
                x=80+n*280;q=p(cue(phrase))
                d.rounded_rectangle((x,700,x+250,850),16,fill='#E8DFD2')
                self.put(im,str(v),(x+38,738),72,c['ink'],progress=q)
            d.rounded_rectangle((80,930,900,1100),16,fill='#22282A')
            self.put(im,'Python / 计算示意',(110,953),25,c['light_brand'])
            self.put(im,'sum([120, 80, 50])',(110,1010),54,c['background'],progress=p(cue('计算器或代码')))
            result=round(250*p(cue('二百五十'),1.0))
            self.put(im,'=',(95,1160),66,fg);self.put(im,str(result),(210,1133),130,c['light_brand'])
            self.put(im,'测试数据 · 非真实账单',(530,1207),30,muted)
        elif i==8:
            title('工具也会犯错','缺失值，不应偷偷补齐')
            q=p(cue('缺失数据'))
            for n,text in enumerate(['有数据','缺失','有数据']):
                x=80+n*280;d.rounded_rectangle((x,700,x+250,820),15,outline=accent if n==1 else muted,width=3)
                self.put(im,text,(x+35,738),44,fg,progress=q)
            for n,(text,phrase) in enumerate([('来源是否正确','来源对不对'),('数据是否完整','数据有没有漏'),('假设是否改变','计算假设')]):
                y=900+n*112;qq=p(cue(phrase))
                d.ellipse((90,y+8,126,y+44),outline=accent,width=3)
                if qq>.8:d.line((98,y+26,107,y+35,120,y+15),fill=accent,width=4)
                self.put(im,text,(160,y),49,fg,progress=qq)
            self.put(im,'事实  /  推断  /  未知',(80,1295),39,accent,progress=p(cue('事实')))
        else:
            title('先选工具，再看证据')
            for n,(a,b,phrase) in enumerate([('最新事实','搜索','最新事实'),('手头材料','文件','手头材料'),('精确计算','程序','精确计算')]):
                y=680+n*175;qq=p(cue(phrase));row(y,a,b,qq,f'0{n+1}')
            self.put(im,'重要结论，由你复核',(80,1250),51,accent,progress=p(cue('仍由你复核')))
            self.put(im,'下期：连成可检查的工作流',(80,1325),29,muted)
        d.line((80,1366,900,1366),fill=muted,width=2)
        self.put(im,'来源：Karpathy · How I use LLMs',(80,1618),28,muted)
        self.put(im,'原视频 2025.02 · 原创操作示意',(80,1663),27,muted)
        self.put(im,'AI生成配音 · 咪仔2.0' if self.voiced else '无配音阅读预览 · 尚未对齐声音',(80,1738),25,muted)
        self.put(im,f'{i:02d} / 09',(785,1738),25,muted)
        d.rectangle((80,1810,900,1814),fill=muted)
        return im

    def frame(self,t,mode='motion',fail_scenes=()):
        s=next((s for s in self.timeline['scenes'] if s['start']<=t<s['end']),self.timeline['scenes'][-1])
        try:
            if s['scene'] in fail_scenes:raise RuntimeError('injected_scene_failure')
            im=self.stage(s,t-s['start'],mode=='basic')
        except Exception:
            self.fallback_scenes.add(s['scene']);im=self.stage(s,0,True)
        cue=next((c for c in self.timeline['cues'] if c['start']<=t<c['end']),None)
        if cue:
            layer=self.captions[cue['id']];im.paste(layer,(80,1395),layer)
        ImageDraw.Draw(im).rectangle((80,1810,80+round(820*t/self.timeline['duration']),1814),fill=THEME['light_brand'] if s['scene'] in DARK_SCENES else THEME['brand'])
        return im

    def previews(self):
        sheet=Image.new('RGB',(972,1728))
        for n,s in enumerate(self.timeline['scenes']):
            im=self.frame(s['start']+(s['end']-s['start'])*.92)
            im.save(TASK/f'09_Storyboard/scene-{n+1}.png');im.thumbnail((324,576));sheet.paste(im,(n%3*324,n//3*576))
        sheet.save(TASK/'09_Storyboard/分镜总览.png')

def cover():
    series_cover(2,TASK/'10_Output/封面_深色方法论_第02期_1080x1920.png',editorial_dark=True,subtitle='给 AI 选对工具')

def preview():
    timeline=reading_timeline();r=Renderer(timeline);r.previews();cover()
    save(TASK/'06_Graphics/theme.json',THEME);save(TASK/'storyboard.json',timeline)
    save(TASK/'08_Subtitles/阅读预览_非配音对齐.srt',srt_text(timeline))
    save(TASK/'09_Storyboard/preflight.json',{'facts':'passed','media':'original_only','source_footage_used':False,'voice':'pending_local_key','scenes':9})
    demo=r.encode(TASK/'09_Storyboard/15秒动效测试_无配音.mp4',duration=15)
    full=r.encode(TASK/'10_Output/01_第二期_无配音预览.mp4')
    save(TASK/'10_Output/preview-render-report.json',[demo,full]);print(json.dumps(full,ensure_ascii=False),flush=True)

if __name__=='__main__':preview()
