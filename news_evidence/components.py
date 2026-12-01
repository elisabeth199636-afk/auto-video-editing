"""Screenshot motion components built on the existing Pillow typography."""
import json,math
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image,ImageDraw,ImageChops
from news_production.render import EditorialRenderer,ease

def load_tokens(path=None):
    tokens=json.loads(Path(path or Path(__file__).with_name('tokens.json')).read_text())
    if tokens['body_y']+tokens['body_height']+tokens.get('clear_padding',0)>tokens['subtitle_safe_region'][1]:raise ValueError('component_overlaps_subtitle_region')
    if not tokens.get('font'):
        from local_runtime import FONT
        tokens['font']=FONT
    if not Path(tokens['font']).is_file():raise ValueError('licensed_font_missing')
    if tokens['easing'] not in ['linear','ease_out_cubic']:raise ValueError('unsupported_easing')
    return tokens

class Painter(EditorialRenderer):
    def __init__(self,tokens):self.theme={'font':tokens['font'],'ink':tokens['ink']};self.fonts={};self.layers={}
    def lines(self,text,size,width):
        result=[]
        for paragraph in str(text).split('\n'):
            row=''
            for c in paragraph:
                if row and self.sprite(row+c,size,self.theme['ink']).width>width:result.append(row);row=''
                row+=c
            if row:result.append(row)
        return result
    def text(self,image,text,xy,size,width,color,max_lines=10):
        for i,row in enumerate(self.lines(text,size,width)[:max_lines]):self.put(image,row,(xy[0],xy[1]+round(i*size*1.45)),size,color)

def perspective(image,angle):
    """Project a real card around the Y axis; solve inverse homography locally."""
    w,h=image.size;cx=w/2;cy=h/2;a=math.radians(angle);distance=max(w,h)*3
    source=[(0,0),(w,0),(w,h),(0,h)];dest=[]
    for x,y in source:
        xx=x-cx;yy=y-cy;z=-xx*math.sin(a);scale=distance/(distance+z)
        dest.append((cx+xx*math.cos(a)*scale,cy+yy*scale))
    matrix=[]
    for (x,y),(u,v) in zip(dest,source):
        matrix.append([x,y,1,0,0,0,-u*x,-u*y,u]);matrix.append([0,0,0,x,y,1,-v*x,-v*y,v])
    for col in range(8):
        pivot=max(range(col,8),key=lambda row:abs(matrix[row][col]));matrix[col],matrix[pivot]=matrix[pivot],matrix[col]
        factor=matrix[col][col]
        if abs(factor)<1e-10:return image
        matrix[col]=[v/factor for v in matrix[col]]
        for row in range(8):
            if row==col:continue
            factor=matrix[row][col];matrix[row]=[a-factor*b for a,b in zip(matrix[row],matrix[col])]
    return image.transform((w,h),Image.Transform.PERSPECTIVE,[matrix[i][8] for i in range(8)],Image.Resampling.BICUBIC)

class Components:
    def __init__(self,store,tokens=None,release=True):
        self.store=store;self.t=load_tokens() if tokens is None else tokens;self.p=Painter(self.t);self.release=release;self.cache={};self.decisions=[]

    def progress(self,x):return max(0,min(1,x)) if self.t['easing']=='linear' else ease(x)

    def image(self,asset,view_id):
        key=(asset['asset_id'],view_id)
        if key not in self.cache:
            if self.release and not self.store.can_publish(asset,view_id):
                self.decisions.append({'asset_id':asset['asset_id'],'view_id':view_id,'action':'original_summary','reason':'rights_or_integrity_not_approved'})
                self.cache[key]=(None,None);return None,None
            view=next((v for v in asset.get('views',[]) if v['view_id']==view_id),None)
            if not view:return None,None
            path=self.store.path(view['file'])
            from .store import sha
            if sha(path)!=view['sha256']:raise ValueError('screenshot_integrity_failed')
            with Image.open(path) as image:self.cache[key]=(image.convert('RGBA'),view)
        return self.cache[key]

    def base(self,binding,label):
        t=self.t;im=Image.new('RGBA',(t['body_width'],t['body_height']),t['background'])
        if not self.release:label='研究预览 · 未确认素材授权'
        self.p.put(im,label,(0,4),t['source_size'],t['accent'])
        title=binding.get('display_title') or binding.get('narration','')[:26]
        self.p.text(im,title,(0,62),t['title_size'],im.width-10,t['ink'],max_lines=3)
        return im

    def source(self,im,asset,y=None):
        t=self.t;y=im.height-88 if y is None else y
        date=(asset.get('published_at') or '日期未核验')[:10]
        name=asset.get('author') if asset.get('asset_type')=='x_screenshot' else asset.get('publisher')
        self.p.text(im,(name or urlsplit(asset['source_url']).hostname or '原始来源')+' · '+date,(0,y),t['source_size'],im.width,t['muted'],max_lines=1)
        self.p.text(im,urlsplit(asset['source_url']).hostname or '原始链接已记录',(0,y+39),t['source_size'],im.width,t['muted'],max_lines=1)

    def paste_card(self,im,card,x,y):
        t=self.t;card=card.copy();mask=Image.new('L',card.size,0)
        ImageDraw.Draw(mask).rounded_rectangle((0,0,card.width-1,card.height-1),t['radius'],fill=255)
        card.putalpha(ImageChops.multiply(card.getchannel('A'),mask))
        shadow=Image.new('RGBA',card.size,(0,0,0,0));ImageDraw.Draw(shadow).rounded_rectangle((0,0,card.width-1,card.height-1),t['radius'],fill=(0,0,0,t['shadow_opacity']))
        im.alpha_composite(shadow,(x+5,y+8));im.alpha_composite(card,(x,y))

    def summary(self,binding,asset,reason='unapproved_or_unavailable'):
        verified=asset.get('summary_verified') is True
        safe_binding=binding if verified else {**binding,'display_title':'新闻来源待核验'}
        im=self.base(safe_binding,'新闻摘要 · 原创整理（非网页截图）');t=self.t
        text=asset.get('summary') if verified else '该来源尚未取得可展示的证据素材。\n事实或使用权限仍待核验，未展示原始截图。'
        self.p.text(im,text,(24,290),t['text_size'],im.width-48,t['ink'],max_lines=9)
        self.p.text(im,'已核对的事实摘要' if verified else '来源待核验 / 未获展示许可',(24,744),t['source_size'],im.width-48,t['accent'],max_lines=2)
        self.source(im,asset);return im

    def marked_image(self,image,view,binding,age):
        t=self.t;at=binding.get('highlight_at',binding['start_time']+.85)-binding['start_time']
        q=self.progress((age-at)/t['highlight_seconds']);marked=image.copy()
        overlay=Image.new('RGB',image.size,'white');draw=ImageDraw.Draw(overlay)
        regions=binding.get('highlight_regions') or view.get('highlight_regions',[])
        for r in regions:
            if r.get('coordinate_space')!='view_pixels':continue
            x,y,w,h=[float(r[k]) for k in ['x','y','width','height']]
            if x<0 or y<0 or w<=0 or h<=0 or x+w>image.width+2 or y+h>image.height+2:continue
            if q>0:draw.rectangle((x,y,x+w*q,y+h),fill=t['highlight'])
        # Multiply leaves black glyphs legible instead of painting over the text.
        rgb=ImageChops.multiply(marked.convert('RGB'),overlay);rgb.putalpha(marked.getchannel('A'));return rgb

    def NewsHighlight(self,binding,assets,age,static=False):
        asset=assets[0];image,view=self.image(asset,binding.get('view_id','title'))
        if image is None:return self.summary(binding,asset)
        label='本地组件测试页 · 非真实新闻' if asset.get('capture_origin')=='local_test_fixture' else '真实新闻截图 · DOM定位'
        im=self.base(binding,label);t=self.t
        if binding.get('key_takeaway'):
            self.p.put(im,'原文要点 · 中文整理',(0,202),t['source_size'],t['muted'])
            self.p.text(im,binding['key_takeaway'],(0,254),binding.get('takeaway_size',60),im.width,t['accent'],max_lines=2)
        source=self.marked_image(image,view,binding,1000 if static else age)
        width=im.width-2*t['padding'];height=530
        scale=min(width/source.width,height/source.height)
        fit=source.resize((max(1,round(source.width*scale)),max(1,round(source.height*scale))),Image.Resampling.LANCZOS)
        height=min(530,max(220,fit.height+48))
        # Smooth zoom, bounded inside a fixed paper viewport. Raw file stays intact.
        duration=max(1,binding['end_time']-binding['start_time']);z=1 if static else 1+(t['zoom_max']-1)*max(0,min(age/duration,1))
        focus=next((r for r in view.get('highlight_regions',[]) if r['keyword']==binding.get('focus_keyword')),None)
        focus_progress=0 if static or focus is None else self.progress((age-2.0)/2.0)
        if focus:z=1+.65*focus_progress
        enlarged=fit.resize((round(fit.width*z),round(fit.height*z)),Image.Resampling.BICUBIC)
        x=(width-enlarged.width)/2;y=(height-enlarged.height)/2
        if focus:
            wanted=width/2-(focus['x']+focus['width']/2)*scale*z
            wanted=max(min(0,width-enlarged.width),min(max(0,width-enlarged.width),wanted));x=x*(1-focus_progress)+wanted*focus_progress
        paper=Image.new('RGBA',(width,height),t['paper']);paper.alpha_composite(enlarged,(round(x),round(y)))
        entrance=1 if static else self.progress(age/t['entrance_seconds']);y=330+(460-height)//2+round(25*(1-entrance))
        self.paste_card(im,paper,t['padding'],y);self.source(im,asset)
        return im

    def TweetCard(self,binding,assets,age,static=False):
        asset=assets[0];image,view=self.image(asset,binding.get('view_id','post'))
        if image is None:return self.summary(binding,asset)
        label='组件测试页 · 非X推文' if asset.get('capture_origin')=='local_test_fixture' else ('真实推文截图' if asset.get('asset_type')=='x_screenshot' else '导入截图 · 来源记录保留')
        im=self.base(binding,label);t=self.t
        source=self.marked_image(image,view,binding,1000 if static else age)
        paragraphs=view.get('paragraph_regions',[])
        if not static and len(paragraphs)>1:
            mask=Image.new('L',source.size,255);draw=ImageDraw.Draw(mask);times=binding.get('paragraph_reveal_times')
            for index,paragraph in enumerate(paragraphs):
                at=(times[index]-binding['start_time']) if times and index<len(times) else self.t['entrance_seconds']+index*self.t.get('paragraph_step_seconds',1.2)
                if age>=at:continue
                for r in paragraph['regions']:draw.rectangle((r['x'],r['y'],r['x']+r['width'],r['y']+r['height']),fill=0)
            source.putalpha(ImageChops.multiply(source.getchannel('A'),mask))
        scale=min((im.width-40)/source.width,570/source.height)
        card=source.resize((max(1,round(source.width*scale)),max(1,round(source.height*scale))),Image.Resampling.LANCZOS)
        q=1 if static else self.progress(age/t['entrance_seconds'])
        if not static:card=perspective(card,t['perspective_degrees']*math.sin(age*.7)*q)
        x=(im.width-card.width)//2+round(55*(1-q));y=270
        # Reveal the actual card rather than typesetting a counterfeit post.
        reveal=Image.new('L',card.size,0);ImageDraw.Draw(reveal).rectangle((0,0,card.width,round(card.height*q)),fill=255)
        card.putalpha(ImageChops.multiply(card.getchannel('A'),reveal));self.paste_card(im,card,x,y);self.source(im,asset)
        return im

    def NewsCollage(self,binding,assets,age,static=False):
        im=self.base(binding,'报道资料对照 · 来源分别记录');t=self.t
        view_ids=binding.get('view_ids',[])
        for index,asset in enumerate(assets[:3]):
            view_id=view_ids[index] if index<len(view_ids) else 'title';image,view=self.image(asset,view_id)
            width=im.width-40;height=176
            paper=Image.new('RGBA',(width,height),t['paper'])
            if image is None:
                self.p.put(paper,'新闻摘要 · 非截图',(18,15),22,t['accent'])
                text=asset.get('summary') if asset.get('summary_verified') else '原始素材未获展示许可'
                self.p.text(paper,text,(18,57),27,width-36,t['ink'],max_lines=2)
            else:
                marked=self.marked_image(image,view,binding,1000 if static else age)
                marked.thumbnail((width-28,height-45),Image.Resampling.LANCZOS);paper.alpha_composite(marked,((width-marked.width)//2,5))
                label=(asset.get('publisher') or '原始来源')+' · '+(asset.get('published_at') or '日期未核验')[:10]
                self.p.put(paper,label,(15,height-32),21,t['muted'])
            q=1 if static else self.progress((age-index*.65)/t['entrance_seconds'])
            if q<=0:continue
            x=20+round((1-q)*(70 if index%2==0 else -70));y=252+index*196
            shadow=Image.new('RGBA',paper.size,(0,0,0,t['shadow_opacity']));im.alpha_composite(shadow,(x+5,y+8));im.alpha_composite(paper,(x,y))
        self.p.text(im,'完整URL、原始日期与截图时间见素材清单',(0,865),t['source_size'],im.width,t['muted'],max_lines=2)
        return im

    def render(self,binding,age,static=False):
        ids=binding.get('asset_ids') or [binding['asset_id']]
        assets=[self.store.get(i) for i in ids]
        component=binding.get('animation_type','NewsHighlight')
        if component not in ['NewsHighlight','TweetCard','NewsCollage']:raise ValueError('component_not_in_phase2')
        return getattr(self,component)(binding,assets,age,static)
