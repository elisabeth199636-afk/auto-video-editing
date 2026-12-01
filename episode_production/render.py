"""Original UI motion, using existing Pillow typography and bundled FFmpeg."""
import json,math,re,subprocess,time,uuid,hashlib
from pathlib import Path
from PIL import Image,ImageDraw
from news_production.render import EditorialRenderer,ease,FF,FP
from tts2_extension.timeline import make_timeline,phrase_time
from tts_extension.timing import _stamp
from .content import TASK,THEME,PARAGRAPHS,READING_DURATIONS,NAMES,save


def reading_timeline():
    t=0;scenes=[];cues=[]
    for i,(p,d) in enumerate(zip(PARAGRAPHS,READING_DURATIONS),1):
        scenes.append({'scene':i,'start':t,'end':t+d,'narration':p,'timing_source':'editorial_reading_NOT_audio_alignment'})
        parts=re.findall(r'[^，。；？！]+[，。；？！]?',p);total=sum(len(x) for x in parts)
        start=t
        for part in parts:
            end=start+d*len(part)/total
            cues.append({'id':len(cues)+1,'scene':i,'start':start,'end':end,'text':part});start=end
        t+=d
    return {'duration':t,'durationInFrames':t*30,'fps':30,'scenes':scenes,'cues':cues,'timingSource':'editorial_reading_NOT_audio_alignment'}


def official_timeline(words,duration):
    timeline,srt=make_timeline(PARAGRAPHS,words,duration)
    # A short natural tail, never pad short narration to a target duration.
    end=math.ceil((duration+.7)*30)/30
    timeline.update(duration=end,durationInFrames=round(end*30),targetDurationMet=60<=end<=90)
    timeline['scenes'][-1].update(end=end,endFrame=round(end*30))
    return timeline,srt


class Renderer(EditorialRenderer):
    def __init__(self,timeline,voiced=False):
        self.theme=dict(THEME);self.fonts={};self.layers={};self.timeline=timeline;self.voiced=voiced
        self.errors=[];self.fallback_scenes=set();self.triggers={}
        for s in timeline['scenes']:
            patterns={1:['管理上下文'],2:['你的问题','模型的回答','工作台'],3:['只问','试着补成','七天','表格'],4:['任务是什么','背景','约束'],5:['新开一个聊天','记忆'],6:['说清任务','补足背景','写明约束']}[s['scene']]
            for j,p in enumerate(patterns):
                if s.get('words'):at=phrase_time(s,p)-s['start']
                else:at=(j+1)*(s['end']-s['start'])/(len(patterns)+2)
                self.triggers[(s['scene'],p)]=at
        self.captions={}
        for c in timeline['cues']:
            color=THEME['background'] if c['scene']==5 else THEME['ink']
            layer=Image.new('RGBA',(820,208))
            for n,row in enumerate(self.rows(c['text'],44,800)):
                sprite=self.sprite(row,44,color);layer.paste(sprite,((820-sprite.width)//2,10+n*60),sprite)
            self.captions[c['id']]=layer

    def rows(self,text,size,width):
        tokens=re.findall(r'[A-Za-z0-9]+(?:[ .-][A-Za-z0-9]+)*|.',text);rows=[];row=''
        for token in tokens:
            if row and self.sprite(row+token,size,THEME['ink']).width>width:rows.append(row);row=''
            row+=token
        if row:rows.append(row)
        return rows

    def paragraph(self,im,text,xy,size=44,width=740,color=None,leading=1.5):
        for n,row in enumerate(self.rows(text,size,width)):self.put(im,row,(xy[0],xy[1]+n*size*leading),size,color)

    def panel(self,im,box,fill='#FFFCF7',edge=None):
        d=ImageDraw.Draw(im);x,y,r,b=box
        d.rounded_rectangle((x+5,y+10,r+5,b+10),22,fill='#D8D1C5')
        d.rounded_rectangle(box,22,fill=fill,outline=edge or THEME['line'],width=2)

    def stage(self,s,age,static=False):
        i=s['scene'];dark=i==5;c=THEME;bg=c['dark'] if dark else c['background'];fg=c['background'] if dark else c['ink']
        im=Image.new('RGB',(1080,1920),bg);d=ImageDraw.Draw(im)
        self.put(im,'AI / PRACTICE',(80,130),28,c['light_brand'] if dark else c['brand'])
        self.put(im,'KARPATHY  ·  实操拆解 01',(80,195),30,fg)
        d.line((80,270,900,270),fill='#706C66' if dark else c['line'],width=2)
        self.put(im,f'{i:02d}  /  {NAMES[i-1]}',(80,322),28,c['light_brand'] if dark else c['brand'])
        p=lambda delay=0,length=.55:1 if static else ease((age-delay)/length)
        cue=lambda text:self.triggers[(i,text)]
        if i==1:
            self.put(im,'AI 总说套话？',(80,438),105,progress=p())
            for n,(text,x,y) in enumerate([('帮我做个方案',80,660),('接着上个话题',180,840),('能不能再好点',100,1020)]):
                self.panel(im,(x,y,x+650,y+130))
                self.put(im,text,(x+30,y+36),48,c['muted'],progress=p(.5+n*.45))
            if p(cue('管理上下文'))>0:
                layer=Image.new('RGBA',(860,200));ImageDraw.Draw(layer).rounded_rectangle((0,0,820,180),20,fill=c['ink'])
                self.put(layer,'先整理工作台',(38,50),82,c['background'])
                im.paste(layer,(80,round(1040+35*(1-p(cue('管理上下文'))))),layer)
        elif i==2:
            self.put(im,'每次往返',(80,440),100,progress=p())
            self.put(im,'都在延长上下文',(80,575),74,c['brand'],progress=p(.35))
            for n,(label,text) in enumerate([('YOU','你的问题'),('AI','模型的回答')]):
                delay=cue('你的问题') if n==0 else cue('模型的回答')
                y=765+n*175
                self.panel(im,(80,y,900,y+132),fill='#FFFCF7' if n==0 else '#E9DDD0')
                self.put(im,label,(112,y+45),27,c['brand'])
                self.put(im,text,(260,y+33),55,progress=p(delay))
            self.put(im,'TOKEN SEQUENCE / 词元序列',(80,1154),28,c['muted'])
            d.line((80,1244,900,1244),fill=c['line'],width=4)
            for n in range(21):
                reveal=p(.8+n*.13);x=80+n*39
                d.rectangle((x,1218,x+round(28*reveal),1270),fill=c['brand'] if n%3 else c['ink'])
            self.put(im,'简化示意：气泡背后是连续的词元序列',(80,1300),27,c['muted'])
        elif i==3:
            self.put(im,'把需求说具体',(80,438),94,progress=p())
            self.panel(im,(80,612,900,790));self.put(im,'只有一句',(112,640),27,c['muted'])
            self.put(im,'帮我做学习计划',(112,700),49,progress=p(cue('只问')))
            y=835+round(35*(1-p(cue('试着补成'))))
            self.panel(im,(80,y,900,y+425),edge=c['brand'])
            self.put(im,'补充上下文',(112,y+30),29,c['brand'])
            text='我刚入门，每天20分钟，想用7天学会用AI整理资料。请用表格列出练习和成果。'
            count=len(text) if static else round(len(text)*p(cue('试着补成'),max(2,s['end']-s['start']-cue('试着补成')-2)))
            self.paragraph(im,text[:count],(112,y+100),49,750)
            self.put(im,'原创提示词示例 · 非真实模型输出',(80,1300),27,c['muted'])
        elif i==4:
            self.put(im,'把三件事补齐',(80,438),96,progress=p())
            for n,(title,desc,phrase) in enumerate([('任务','学会用 AI 整理资料','任务是什么'),('背景','刚入门的上班族','背景'),('约束','7 天 / 每天 20 分钟 / 表格','约束')]):
                y=650+n*213;reveal=p(cue(phrase));self.panel(im,(80,y,900,y+177),edge=c['brand'] if reveal>.9 else c['line'])
                self.put(im,f'0{n+1}',(110,y+48),37,c['brand']);self.put(im,title,(215,y+24),58,progress=reveal)
                self.put(im,desc,(215,y+110),35,c['muted'],progress=reveal)
        elif i==5:
            self.put(im,'换话题，也整理工作台',(80,438),71,c['background'],progress=p())
            at=cue('新开一个聊天');q=p(at)
            for n,text in enumerate(['刚才在聊：旅行路线','旧的限制：海边 / 两天']):
                color='#8B857D' if q>.5 else '#CCC5B9'
                self.put(im,text,(110,640+n*95),44,color)
            d.rounded_rectangle((80,885,900,1120),22,fill='#F2EDE4')
            self.put(im,'新任务',(110,915),28,c['brand'],progress=q)
            self.put(im,'重新说明需要解决的问题',(110,994),49,c['ink'],progress=q)
            self.put(im,'新聊天 ≠ 关闭记忆功能',(80,1235),48,c['light_brand'],progress=p(cue('记忆')))
        else:
            self.put(im,'下次提问前',(80,440),105,progress=p())
            for n,(text,phrase) in enumerate([('说清任务','说清任务'),('补足背景','补足背景'),('写明约束','写明约束')]):
                y=680+n*180;q=p(cue(phrase));d.rounded_rectangle((80,y,900,y+138),18,fill='#E8DFD2')
                d.ellipse((112,y+41,162,y+91),outline=c['green'],width=3)
                if q>.8:d.line((124,y+64,136,y+77,151,y+52),fill=c['green'],width=5)
                self.put(im,text,(215,y+30),65,progress=q)
            self.put(im,'下一期：什么时候让 AI 用工具？',(80,1300),31,c['brand'])
        # Captions have their own vertical region; source labels stay visible.
        d.line((80,1366,900,1366),fill='#706C66' if dark else c['line'],width=2)
        self.put(im,'来源：Karpathy · How I use LLMs',(80,1618),28,'#BDB8AF' if dark else c['muted'])
        self.put(im,'原视频 2025.02 · 原创操作示意',(80,1663),27,'#BDB8AF' if dark else c['muted'])
        self.put(im,'AI生成配音 · 咪仔2.0' if self.voiced else '无配音阅读预览 · 时间尚未对齐声音',(80,1738),25,'#BDB8AF' if dark else c['muted'])
        self.put(im,f'{i:02d} / 06',(785,1738),25,'#BDB8AF' if dark else c['muted'])
        d.rectangle((80,1810,900,1814),fill='#706C66' if dark else c['line'])
        return im

    def frame(self,t,mode='motion',fail_scenes=()):
        s=next((s for s in self.timeline['scenes'] if s['start']<=t<s['end']),self.timeline['scenes'][-1])
        try:
            if s['scene'] in fail_scenes:raise RuntimeError('injected_scene_failure')
            im=self.stage(s,t-s['start'],mode=='basic')
        except Exception as e:
            self.fallback_scenes.add(s['scene']);im=self.stage(s,0,True)
        cue=next((c for c in self.timeline['cues'] if c['start']<=t<c['end']),None)
        if cue:
            layer=self.captions[cue['id']];im.paste(layer,(80,1395),layer)
        ImageDraw.Draw(im).rectangle((80,1810,80+round(820*t/self.timeline['duration']),1814),fill=THEME['light_brand'] if s['scene']==5 else THEME['brand'])
        return im

    def encode(self,output,audio=None,mode='motion',duration=None):
        output=Path(output)
        if output.exists():raise FileExistsError('Existing exports protected')
        duration=duration or self.timeline['duration'];count=round(duration*30)
        partial=output.with_name('.'+output.stem+'-'+uuid.uuid4().hex[:6]+'.mp4')
        args=[FF,'-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','1080x1920','-framerate','30','-i','pipe:0']
        if audio:args+=['-i',str(audio),'-map','0:v:0','-map','1:a:0','-c:a','aac','-ar','48000','-b:a','160k','-af','apad']
        else:args+=['-an']
        args+=['-frames:v',str(count),'-t',str(duration),'-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-threads','4','-movflags','+faststart','-metadata','comment='+getattr(self,'export_comment','原创操作示意；基于2025年Karpathy演示整理；AI生成配音（有声版）'),str(partial)]
        start=time.monotonic()
        with (output.parent/(output.stem+'-render.log')).open('xb') as error:
            p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=error)
            try:
                for n in range(count):p.stdin.write(self.frame(n/30,mode).tobytes())
                p.stdin.close()
                if p.wait(timeout=120):raise RuntimeError('encoding_failed')
            finally:
                if p.poll() is None:p.kill();p.wait()
        partial.rename(output)
        return {'file':str(output),'duration':duration,'elapsed_seconds':round(time.monotonic()-start,3),'mode':mode,'fallback_scenes':sorted(self.fallback_scenes),'sha256':hashlib.sha256(output.read_bytes()).hexdigest()}

    def previews(self):
        sheet=Image.new('RGB',(972,1152))
        for n,s in enumerate(self.timeline['scenes']):
            im=self.frame(s['start']+(s['end']-s['start'])*.75)
            im.save(TASK/f'09_Storyboard/scene-{n+1}.png');im.thumbnail((324,576));sheet.paste(im,(n%3*324,n//3*576))
        sheet.save(TASK/'09_Storyboard/分镜总览.png')


def cover(episode_number=None,output=None,minimal_dark=False,editorial_dark=False,subtitle='AI 提问三步法'):
    if editorial_dark:
        r=Renderer(reading_timeline());im=Image.new('RGB',(1080,1920),'#111517')
        d=ImageDraw.Draw(im);cream='#F4F0E8';orange='#E7875D';line='#394144'
        # Editorial structure: aligned title stack and a three-part diagram.
        d.line((96,250,984,250),fill=line,width=2)
        d.rectangle((96,246,244,254),fill=orange)
        for x in [912,944,976]:d.rectangle((x,210,x+8,225),fill=orange)
        r.put(im,'OpenAI',(90,332),166,cream)
        r.put(im,'联合创始人',(100,552),79,cream)
        r.put(im,'方法论',(84,700),212,orange)
        d.line((100,975,980,975),fill=line,width=2)
        r.put(im,subtitle,(100,1025),74,cream)
        r.put(im,f'（{int(episode_number or 1):02d}）',(70,1175),220,cream)
        # Three input blocks feeding a common rail echo the episode's method.
        for n in range(3):
            x=104+n*310;y=1575
            d.rounded_rectangle((x,y,x+250,y+110),12,outline=orange if n==0 else '#5B6669',width=3)
            for k in range(3):
                d.line((x+25,y+30+k*22,x+25+[145,190,116][(k+n)%3],y+30+k*22),fill=orange if n==0 else '#5B6669',width=4)
            if n<2:
                d.line((x+258,y+55,x+302,y+55),fill='#748083',width=3)
                d.line((x+291,y+45,x+302,y+55,x+291,y+65),fill='#748083',width=3)
        target=Path(output) if output else TASK/'10_Output/封面_深色方法论_第01期_1080x1920.png'
        if target.exists():raise FileExistsError('Existing covers protected')
        im.save(target)
        return
    if minimal_dark:
        r=Renderer(reading_timeline());im=Image.new('RGB',(1080,1920),'#141414')
        for text,y,size,color in [('AI 提问',580,145,'#F2EDE4'),('三步法',795,200,'#F2EDE4'),(f'（{int(episode_number or 1):02d}）',1110,248,'#D97757')]:
            sprite=r.sprite(text,size,color)
            im.paste(sprite,((1080-sprite.width)//2,y),sprite)
        target=Path(output) if output else TASK/'10_Output/封面_深色_第01期_1080x1920.png'
        if target.exists():raise FileExistsError('Existing covers protected')
        im.save(target)
        return
    r=Renderer(reading_timeline());im=Image.new('RGB',(1080,1920),THEME['background'])
    for text,y,size,color in [('AI / PRACTICE 01',160,35,THEME['brand']),('AI 总说套话？',490,104,THEME['ink']),('先把这三件事',710,86,THEME['ink']),('说清楚',865,150,THEME['brand'])]:r.put(im,text,(80,y),size,color)
    if episode_number is not None:
        r.put(im,f'（{int(episode_number):02d}）',(80,1045),80,THEME['brand'])
    for n,text in enumerate(['任务','背景','约束']):
        r.panel(im,(80+n*280,1180,330+n*280,1340));r.put(im,text,(105+n*280,1225),68)
    r.put(im,'Karpathy 实操拆解 · 第一期',(80,1510),42)
    r.put(im,'基于2025年演示整理 · 独立中文解说',(80,1630),28,THEME['muted'])
    target=Path(output) if output else TASK/'10_Output/封面_1080x1920.png'
    if output and target.exists():raise FileExistsError('Existing covers protected')
    im.save(target)


def preview():
    timeline=reading_timeline();r=Renderer(timeline);r.previews();cover()
    save(TASK/'storyboard.json',timeline)
    srt='\n\n'.join(f"{c['id']}\n{_stamp(c['start'])} --> {_stamp(c['end'])}\n{c['text']}" for c in timeline['cues'])+'\n'
    save(TASK/'08_Subtitles/阅读预览_非配音对齐.srt',srt)
    demo=r.encode(TASK/'09_Storyboard/15秒动效测试_无配音.mp4',duration=15)
    full=r.encode(TASK/'10_Output/01_第一期_无配音预览.mp4')
    save(TASK/'10_Output/preview-render-report.json',[demo,full])
    print(json.dumps(full,ensure_ascii=False),flush=True)

if __name__=='__main__':preview()
