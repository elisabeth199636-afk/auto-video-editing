"""Original parameterized editorial components; no third-party template code."""
import json, math, re
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageOps
from news_evidence.components import Painter, load_tokens

def theme(path=None):
    t=json.loads(Path(path or Path(__file__).with_name('theme.json')).read_text())
    if not t.get('font'):t['font']=load_tokens()['font']
    if not Path(t['font']).is_file():raise ValueError('licensed_font_missing')
    if t['easing'] not in ['linear','ease_out_cubic'] or t['transition']!='cut':raise ValueError('unsupported_theme_animation')
    if not 0<t['animation_seconds']<=5:raise ValueError('invalid_animation_duration')
    if not 1360<=t['caption_y']<t['caption_bottom']<=1670:raise ValueError('unsafe_caption_region')
    return t

class Templates:
    def __init__(self,t=None):
        self.t=t or theme();self.p=Painter({'font':self.t['font'],'ink':self.t['ink']});self.images={}

    def text(self,im,text,xy,size=None,width=820,color=None,lines=5):
        self.p.text(im,str(text),xy,size or self.t['body_size'],width,color or self.t['ink'],max_lines=lines)

    def panel(self,im,box,fill=None):
        ImageDraw.Draw(im).rounded_rectangle(box,self.t['radius'],fill=fill or '#FFFCF7',outline=self.t['line'],width=self.t['stroke'])

    def frame(self,board,shot,age,video_frame=None,static=False):
        t=self.t;dark=shot['template_id']=='T01';bg=t['dark'] if dark else t['background'];fg=t['background'] if dark else t['ink']
        im=Image.new('RGB',(1080,1920),bg);d=ImageDraw.Draw(im)
        speed=shot['animation'].get('speed',1);q=1 if static or shot['animation'].get('style')=='static' else max(0,min(1,age*speed/t['animation_seconds']))
        if t['easing']=='ease_out_cubic':q=1-(1-q)**3
        x=t['safe_left'];accent='#ED9A79' if dark else t['accent']
        self.text(im,board['title'][:32],(x,165),28,color=fg,lines=2)
        d.line((x,280,900,280),fill=t['line'],width=2)
        role_labels={'hook':'开场','comparison':'对比','technical_explanation':'流程与原理','official_announcement':'官方消息','core_data':'核心数据','news_event':'事件','market_impact':'市场影响','quote':'观点','product':'产品资料','background':'背景','explanation':'方法解释','instructions':'操作要点','takeaways':'总结'}
        self.text(im,shot['shot_id']+'  /  '+role_labels.get(shot['narrative_role'],'内容'),(x,316),26,color=accent,lines=1)
        title=shot['overlay_text'];kind=shot['template_id'];text=shot['narration']
        title_y=round(440+(1-q)*45)
        self.text(im,title,(x,title_y),t['title_size'],color=fg,lines=3 if kind=='T01' else 2)
        parts=[p.strip() for p in re.split(r'[。；！？]',text) if p.strip()]
        visual_items=shot.get('visual_items')
        if visual_items and (not isinstance(visual_items,list) or any(not isinstance(v,str) or len(v)>180 for v in visual_items)):raise ValueError('invalid_visual_items')
        asset_path=shot.get('local_asset_path');is_image=asset_path and Path(asset_path).suffix.lower() in ['.png','.jpg','.jpeg','.webp']
        if kind in ['T02','T03','T08','T09']:
            label={'T02':'原始报道截图','T03':'原始推文 / 公告','T08':'产品与资料','T09':'来源视频切片'}[kind]
            if kind=='T02' and shot['asset_type']!='news_screenshot':label='图片素材 · 非新闻网页截图'
            if kind=='T03' and shot['asset_type']!='x_screenshot':label='图片素材 · 非推文截图'
            card=video_frame
            if card is None and is_image:
                if asset_path not in self.images:
                    with Image.open(asset_path) as src:self.images[asset_path]=src.convert('RGB')
                card=self.images[asset_path]
            if card is not None:
                layout=shot.get('layout','stacked');box=(x,730,470,1250) if layout=='split' else (x,730,900,1330 if layout=='full' else 1250)
                bw=box[2]-box[0];bh=box[3]-box[1];self.panel(im,box);fit=ImageOps.contain(card,(bw-40,bh-40));xx=x+(bw-fit.width)//2;yy=box[1]+(bh-fit.height)//2
                im.paste(fit,(xx,yy))
                if layout=='split':self.text(im,text,(520,780),40,width=380,lines=7)
                # Regions are anchored to the original screenshot's pixels.
                if shot.get('highlight_regions') and age>.6:
                    for r in shot['highlight_regions']:
                        if r.get('coordinate_space')!='view_pixels':continue
                        rx,ry,rw,rh=[r[k] for k in ['x','y','width','height']]
                        if min(rx,ry)<0 or min(rw,rh)<=0 or rx+rw>card.width or ry+rh>card.height:continue
                        sx=fit.width/card.width;sy=fit.height/card.height
                        d.rectangle((xx+rx*sx,yy+ry*sy,xx+(rx+rw)*sx,yy+(ry+rh)*sy),outline=t['accent'],width=4)
            else:
                label='原创摘要 · 非网页截图' if kind in ['T02','T03'] else '原创功能示意'
                if shot.get('layout')=='split':
                    self.panel(im,(x,755,475,1230));self.panel(im,(505,755,900,1230));chunks=re.split(r'[，。；]',text,maxsplit=1)
                    for i,part in enumerate(chunks):self.text(im,part,(x+25+i*425,800),40,width=345,lines=6)
                else:self.panel(im,(x,755,900,1330 if shot.get('layout')=='full' else 1230));self.text(im,text,(x+30,800),46,width=750,lines=6 if shot.get('layout')=='full' else 5)
            self.text(im,label,(x,665),28,color=t['accent'],lines=1)
        elif kind=='T04':
            m=re.search(r'(\d[\d,.]*)(\s*(?:%|美元|亿元|万|亿|倍|元))?',text)
            if m:
                number=m[1];digits=len(number.split('.')[-1]) if '.' in number else 0
                target=float(number.replace(',',''));shown=f'{target*q:,.{digits}f}'+(m[2] or '')
                self.text(im,shown,(x,830),128,width=820,color=t['accent'],lines=2)
                self.text(im,'数值来自本段口播；动画过程不代表历史行情',(x,1215),26,color=t['muted'],lines=2)
            else:self.text(im,text,(x,820),58,lines=5)
        elif kind=='T05':
            data=shot.get('data') or {};points=data.get('points',[])
            if not data.get('verified') or not data.get('source_url') or len(points)<2:
                self.text(im,'暂无经核验的数据序列',(x,820),48,color=t['accent']);self.text(im,text,(x,950),44,lines=4)
            else:
                vals=[float(p['value']) for p in points];top=max(max(vals),0);bottom=min(min(vals),0);span=top-bottom or 1
                yy=lambda v:1220-(v-bottom)/span*390
                zero=yy(0);d.line((x,zero,900,zero),fill=t['line'],width=2)
                for n,p in enumerate(points):
                    xx=x+n*820/len(points)+10;v=float(p['value'])*q
                    d.rectangle((xx,min(zero,yy(v)),xx+min(110,650/len(points)),max(zero,yy(v))+1),fill=t['up'] if v>=0 else t['down'])
                    self.text(im,p['label'],(xx,1250),24,width=160,lines=2);self.text(im,str(p['value']),(xx,yy(v)-50),30,width=160,lines=1)
                self.text(im,'数据来源：'+urlsplit(data['source_url']).netloc,(x,1340),24,color=t['muted'],lines=1)
        elif kind=='T06':
            bits=visual_items or re.split(r'相比|但是|但|而|分别|，',text,maxsplit=1)
            if len(bits)<2:bits=[text[:len(text)//2],text[len(text)//2:]]
            for n,b in enumerate(bits[:2]):
                stacked=shot.get('layout')=='stacked';xx=x if stacked else x+n*420;yy=770+n*235 if stacked else 790;ww=820 if stacked else 390
                self.panel(im,(xx,yy,xx+ww,yy+(205 if stacked else 450)));self.text(im,b,(xx+25,yy+30),42,width=ww-50,lines=2 if stacked else 6)
                d.rectangle((xx,yy-15,xx+ww*q,yy-9),fill=t['accent'])
        elif kind=='T07':
            items=parts[:3] or [text]
            d.line((115,800,115,1260),fill=t['line'],width=3)
            for n,b in enumerate(items):
                y=800+n*155;d.ellipse((103,y,127,y+24),fill=t['accent']);self.text(im,b,(155,y-5),42,width=730,lines=2)
        elif kind=='T10':
            items=(visual_items or [p.strip() for p in re.split(r'[，。；]',text) if p.strip()])[:4]
            for n,b in enumerate(items):
                y=750+n*145;self.panel(im,(x,y,900,y+105));self.text(im,b,(x+25,y+18),40,width=760,lines=1)
                bounds=shot.get('element_bounds')
                if bounds is not None:
                    bounds[f'legacy-node-{n+1}']=(x,y,900,y+105)
                if n+1<len(items) and not shot.get('suppress_connectors'):
                    self.text(im,'↓',(475,y+103),32,color=t['accent'],lines=1)
        elif kind=='T11':
            self.text(im,'观点整理 · 非逐字引述',(x,730),28,color=t['accent'],lines=1)
            d.line((x,800,x,1240),fill=t['accent'],width=7);self.text(im,text,(x+45,805),58,width=750,lines=5)
        elif kind=='T12':
            for n,b in enumerate((visual_items or parts or [text])[:3]):
                y=775+n*170;self.text(im,f'{n+1:02d}',(x,y),45,color=t['accent'],width=100,lines=1)
                self.text(im,b,(x+115,y),46,width=700,lines=2)
        source=urlsplit(shot.get('source_url') or '').netloc
        if source:self.text(im,'来源：'+source,(x,1340),t['source_size'],color=t['muted'],lines=1)
        # One subtitle layer, driven by the original global cue clock.
        clock=shot['start_time']+age
        cue=next((c for c in board['cues'] if c['start']<=clock<c['end']),None)
        if cue:
            d.rectangle((65,t['caption_y']-15,920,t['caption_bottom']),fill=bg)
            self.text(im,cue['text'],(80,t['caption_y']),t['caption_size'],color=fg,lines=3)
        self.text(im,board.get('preview_label','AI生成配音 · 原创信息图'),(x,1730),24,color=fg if dark else t['muted'],lines=2)
        d.rectangle((x,1810,x+820*min(1,clock/board['duration']),1814),fill=accent)
        return im
