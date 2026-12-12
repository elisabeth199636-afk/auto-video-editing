"""Compose editorial layers with measured reusable slots."""
from functools import lru_cache
from math import atan2, cos, sin
import re
from urllib.parse import urlsplit
from PIL import Image, ImageDraw, ImageOps
from editorial_v3.scenes import Canvas, ease
from .layout import Box, boundary, geometry, safe_at

class Canvas31(Canvas):
    def __init__(self, library, font, plan, shot):
        self.palette=plan['profile']['visual']
        self.rules=plan['profile']['layout']
        self.family=shot['layout_family']
        self.component=shot['component_type']
        super().__init__(library,font,plan,shot)
        self.W,self.H=self.rules['base_canvas']
        self.color=self.palette['colors']
        self.dark=shot['background_type']=='dark'
        self.ink=self.color['paper' if self.dark else 'ink']
        texture=self.palette['textures'][shot['background_type']]
        self.base=library.image(texture).resize((self.W,self.H),Image.Resampling.BILINEAR).convert('RGB')
        pad=self.rules['margin']
        top=self.rules['top_margin']
        self.stage=Box(pad,top,self.W-pad*2,self.rules['content_bottom']-top)
        self.elements={}
        self.annotation_state=[]
        self.measures=[]
        self.caption_items=[(c['start'],c['end'],self.caption(c['text'])) for c in plan['cues']
                            if c['end']>=shot['start_frame']/plan['fps'] and c['start']<=shot['end_frame']/plan['fps']]

    @lru_cache(maxsize=15)
    def caption(self,text):
        cfg=self.palette['caption']
        width=self.rules['caption_max_width']
        tile=self.measured_text(text.replace('\n',''), width-42, 240,'caption',cfg['text'])
        plate=Image.new('RGBA',(tile.width+42,tile.height+26),cfg['background'])
        plate.putalpha(cfg['alpha'])
        plate.alpha_composite(tile,(21,13))
        return plate

    @lru_cache(maxsize=72)
    def measured_text(self,text,width,height,role,color):
        size=self.palette['typography'][role]
        floor={'title':62,'metric':76,'heading':38,'caption':36,'body':30,'label':24,'source':22}[role]
        best=None
        for px in range(size,floor-1,-4):
            family='serif' if role=='heading' and text.isascii() and ' ' in text else 'cn'
            font=self.face(px,family)
            lines=[]
            for line in text.splitlines():
                units=re.findall(r"[A-Za-z0-9$+%.-]+(?: [?&][A-Za-z0-9]+)?|.",line)
                fitted=""
                for unit in units:
                    trial=fitted+unit
                    if fitted and font.getlength(trial)>width-8 and unit not in "，。；：、？！）》”":
                        lines.append(fitted.rstrip())
                        fitted=unit.lstrip()
                    else:
                        fitted=trial
                lines.append(fitted.rstrip())
            step=round(px*self.palette['typography']['line_height'])+self.rules['line_gap']
            w=round(max(font.getlength(line) for line in lines))+16
            if w>width+12:
                continue
            tile=Image.new('RGBA',(max(16,w),step*len(lines)+10))
            d=ImageDraw.Draw(tile)
            for i,line in enumerate(lines):
                d.text((6,2+i*step),line,font=font,fill=color,anchor='lt',stroke_width=1 if px>=80 else 0)
            alpha=tile.getbbox()
            if alpha:
                best=tile.crop(alpha)
                if best.width<=width and best.height<=height:
                    return best
        if best is not None and best.width<=width and best.height<=height:
            return best
        raise ValueError(f'文字组无法在限定字号排入 {role}: {text[:28]}')

    def put(self,im,tile,x,y,key,kind,*,allow=False,bbox=None):
        box=Box(round(x),round(y),tile.width,tile.height)
        im.paste(tile,(box.x,box.y),tile if tile.mode=='RGBA' else None)
        self.elements[key]=(bbox or box,kind,allow)
        return box

    def label(self,im,text,box,key,role='body',color=None,allow=False):
        if not text:return None
        tile=self.measured_text(text,box.w,box.h,role,color or self.ink)
        return self.put(im,tile,box.x,box.y,key,'text',allow=allow)

    def title_group(self,im,slot,*,role='title',title=None,kicker=None):
        kicker=self.header if kicker is None else kicker
        title=self.title if title is None else title
        g=self.rules['title_subtitle_gap']
        top=slot.y
        if kicker:
            a=self.label(im,kicker,Box(slot.x,top,slot.w,126),'kicker','label')
            top=a.bottom+g
        return self.label(im,title,Box(slot.x,top,slot.w,slot.bottom-top),'title',role)

    @lru_cache(maxsize=10)
    def picture_tile(self,key,w,h,full,stage):
        image=self.lib.image(key)
        if image.mode=='RGBA':
            alpha=image.getbbox()
            if not alpha:raise ValueError(f'空白素材 {key}')
            image=image.crop(alpha)
        if full and image.mode!='RGBA':
            return ImageOps.fit(image,(w,h),Image.Resampling.BILINEAR,centering=(.45+.015*stage,.5))
        return ImageOps.contain(image,(w,h),Image.Resampling.LANCZOS)

    def panel(self,im,box,fill,id,kind='object',allow=False):
        ImageDraw.Draw(im).rectangle(box.rect,fill=fill)
        self.elements[id]=(box,kind,allow)
        return box

    def image_node(self,im,slot,t,video,opening=False):
        key=self.shot.get('asset') or self.pick('photo') or self.pick('object') or self.pick('video')
        if not key:raise ValueError('主体图像不存在')
        bleed=self.family in {'bleed','close-up'}
        stage=round(min(1,t/3)*6)
        if self.shot['camera_behavior']=='detail':stage+=2
        if video is not None:
            tile=ImageOps.fit(video,(slot.w,slot.h),Image.Resampling.BILINEAR)
        else:
            tile=self.picture_tile(key,slot.w,slot.h,bleed,stage)
        dx=(slot.w-tile.width)//2
        dy=0 if opening else (slot.h-tile.height)//2
        x=slot.x+dx
        y=slot.y+dy
        if not bleed:
            x=max(self.stage.x+8,min(self.stage.right-14-tile.width,x))
            y=max(self.stage.y+8,min(self.stage.bottom-16-tile.height,y))
        if bleed:
            return self.put(im,tile,x,y,'subject','image',allow=True)
        frame=Box(x,y,tile.width,tile.height).pad(8)
        self.panel(im,frame.shift(6,8),self.color['shadow'],'photo-shadow','decor',True)
        self.panel(im,frame,self.color['white'],'photo-border','decor',True)
        self.put(im,tile,x,y,'subject','image',bbox=Box(frame.x,frame.y,frame.w+6,frame.h+8))
        return self.elements['subject'][0]

    def source_note(self,im,main,note='',source='',x=None,width=None,role='body'):
        x=self.stage.x if x is None else x
        width=self.stage.right-x if width is None else width
        bottom=main.bottom
        if note:
            top=bottom+self.rules['image_caption_gap']
            label=self.label(im,note,Box(x,top,width,self.stage.bottom-top),'description',role)
            self.measures.append({'metric':'image_caption_gap','actual':label.y-bottom,'expected':self.rules['image_caption_gap']})
            bottom=label.bottom
        if source:
            top=bottom+self.rules['body_source_gap']
            label=self.label(im,source,Box(x,top,width,self.stage.bottom-top),'source','source')
            self.measures.append({'metric':'body_source_gap','actual':label.y-bottom,'expected':self.rules['body_source_gap']})

    def opening(self,im,t,video):
        d=ImageDraw.Draw(im)
        d.polygon([(0,840),(803,597),(1080,745),(1080,1510),(0,1500)],fill=self.color['gold'])
        d.polygon([(0,1238),(466,1098),(1080,1270),(1080,1513),(0,1513)],fill='#c9c8b5')
        self.title_group(im,Box(self.stage.x,164,self.stage.w,535))
        chart=self.image_node(im,Box(73,730,780,505),t,video,opening=True)
        chip=self.pick('object')
        if chip:
            tile=self.picture_tile(chip,302,302,False,0)
            # The chip intentionally overlaps the right side of the chart frame.
            self.put(im,tile,758+round(42*(1-ease(t/.5))),927,'chip','image',allow=True)
        self.source_note(im,chart,self.sub,self.shot.get('source_label','行情底图 · Yahoo Finance'),role='body')

    def slant(self,im,t):
        c=self.color
        old=[(0,690),(1080,483),(1080,1240),(0,1450)]
        d=ImageDraw.Draw(im)
        d.polygon(old,fill=c['gold'])
        d.line((68,432,1014,432),fill=c['rule'],width=2)
        self.label(im,self.header,Box(self.stage.x,267,self.stage.w,130),'kicker','label')
        lines=self.title.splitlines()
        tiles=[self.measured_text(line, min(self.stage.w-50,900),330,'metric',c['ink']) for line in lines]
        xs=[self.stage.x+(48 if i else 0) for i in range(len(tiles))]
        total=sum(tile.height for tile in tiles)+self.rules['line_gap']*(len(tiles)-1)
        lo,hi=safe_at(old,min(xs),max(x+tile.width for x,tile in zip(xs,tiles)),self.rules['container_padding'])
        if total>hi-lo:raise ValueError('斜切区域放不下完整文字组')
        start=round(lo+(hi-lo-total)*self.rules['optical_balance'])
        self.measures.append({'metric':'optical_balance','actual':round((start-lo)/max(1,hi-lo-total),4),
                              'expected':self.rules['optical_balance'],'safe':[round(lo),round(hi)],'group':[start,start+total]})
        y=start
        for i,(tile,x) in enumerate(zip(tiles,xs)):
            q=ease((t-i*.20)/self.palette['motion']['enter_seconds'])
            if q>0:
                fragment=tile.crop((0,0,max(1,round(tile.width*q)),tile.height))
                self.put(im,fragment,x,y,'title' if i==0 else f'title-{i+1}','text')
            y+=tile.height+self.rules['line_gap']

    def evidence(self,im,slot,t):
        key=self.shot.get('asset') or self.pick('evidence')
        if not key:raise ValueError('证据未登记')
        if self.lib.path(key).suffix.lower()!='.json':
            return self.image_node(im,slot,t,None)
        row=self.lib.json(key)
        p=self.rules['container_padding']
        top=slot.y
        width=slot.w-2*p
        header=self.measured_text(row['publisher']+' · '+row['date'],width,170,'source',self.color['green'])
        title=self.measured_text(row['title'],width,340,'heading',self.color['ink'])
        excerpt=self.measured_text(row['quote'],width,260,'body',self.color['ink'])
        gap=self.rules['title_subtitle_gap']
        height=header.height+title.height+excerpt.height+2*p+gap*3
        if height>slot.h:raise ValueError('证据文字超过可用区域')
        top+=round((slot.h-height)*.21)+round((1-ease(t/.45))*25)
        box=Box(slot.x,top,slot.w,height)
        self.panel(im,box.shift(10,14),self.color['shadow'],'doc-shadow','decor',True)
        self.panel(im,box,self.color['white'],'document','decor',True)
        x=box.x+p
        y=top+p
        self.put(im,header,x,y,'publisher','text')
        y+=header.height+gap
        self.put(im,title,x,y,'doc-title','text')
        y+=title.height+gap*2
        quote=Box(x,y,excerpt.width,excerpt.height)
        # Target geometry is registered before the highlight is composed behind it.
        self.elements['quote']=(quote,'text',False)
        self.draw_marks(im,t,only='highlight')
        self.put(im,excerpt,x,y,'quote','text')
        return box.shift(0,14)

    def data(self,im,slot,t):
        key=self.shot.get('asset') or self.pick('data')
        if not key:raise ValueError('数据未登记')
        data=self.lib.json(key)
        points=data.get('points',[])
        if not data.get('verified') or not data.get('source_url') or len(points)<2:
            raise ValueError('缺少经核验的数据与来源')
        kind=data.get('mode')
        if all(isinstance(v.get('value'),(int,float)) for v in points) and kind not in {'line','timeline'}:
            return self.legacy(im,slot,t,template='T05',data=data)
        line=data.get('mode')=='line'
        if line:return self.line_chart(im,slot,t,data)
        width=slot.w
        step=max(1,len(points))
        vertical=width/step<330
        shared=Box(slot.x,slot.y+44,width,slot.h-44)
        d=ImageDraw.Draw(im)
        if not vertical:
            center=shared.y+min(230,shared.h//2)
            d.line((shared.x+10,center,shared.right-10,center),fill=self.ink,width=4)
        cursor=shared.y
        for i,p in enumerate(points):
            stagger=ease((t-i*.16)/self.palette['motion']['enter_seconds'])
            if stagger==0:continue
            x=shared.x+14+(0 if vertical else i*(width//step))
            y=cursor if vertical else shared.y
            ww=width-30 if vertical else width//step-26
            value=self.label(im,str(p['value']),Box(x,y,ww,152),f'value-{i+1}','metric' if vertical and self.shot.get('dominant_visual')!='timeline' else 'heading')
            yy=value.bottom+self.rules['title_subtitle_gap']
            label=self.label(im,p['label'],Box(x,yy,ww,min(180,shared.bottom-yy)),f'legend-{i+1}','body')
            if vertical:
                cursor=label.bottom+self.rules['module_gap']
        return shared

    def line_chart(self,im,slot,t,data):
        values=[float(p['value']) for p in data['points']]
        low,high=min(values),max(values)
        gap=self.rules['container_padding']
        frame=Box(slot.x,slot.y+24,slot.w,slot.h-48)
        self.panel(im,frame,self.color['ink'],'chart','decor',True)
        d=ImageDraw.Draw(im)
        axis_pad=86
        x=frame.x+gap+axis_pad;y=frame.y+gap
        w=frame.w-2*gap-axis_pad;h=frame.h-2*gap-90
        for i in range(4):
            yy=round(y+i*h/3)
            d.line((x,yy,x+w,yy),fill=self.color['rule'],width=2)
            self.label(im,f'{high-(high-low)*i/3:.0f}',Box(frame.x+gap,yy-12,axis_pad-9,50),
                       f'axis-{i}','source',self.color['paper'],True)
        pts=[(round(x+i*w/(len(values)-1)),round(y+h*(1-(v-low)/max(high-low,1)))) for i,v in enumerate(values)]
        q=ease((t+.12)/2.2)
        n=max(2,round(q*len(pts)))
        d.line(pts[:n],fill=self.color['gold'],width=7,joint='curve')
        for i in data.get('highlights',[]):
            if i>=n:continue
            xx,yy=pts[i]
            d.ellipse((xx-9,yy-9,xx+9,yy+9),fill=self.color['paper'],outline=self.color['gold'],width=4)
        for i in (0,len(pts)-1):
            date=str(data['points'][i]['label'])[-5:]
            xx=x if i==0 else x+w-84
            self.label(im,date,Box(xx,y+h+19,84,50),f'date-{i}','source',self.color['paper'],True)
        caption=data.get('caption','收盘价（美元） · Yahoo Finance')
        self.label(im,caption,Box(frame.x+gap,frame.bottom-55,frame.w-2*gap,46),
                   'chart-label','source',self.color['paper'],True)
        return frame

    def legacy(self,im,slot,t,template=None,data=None):
        mode=template or self.shot.get('legacy_template','T10')
        painter=self.chart_painter()
        painter.t.update(background=self.color['paper'],ink=self.color['ink'],accent=self.color['gold'],
                         up=self.color['green'],down=self.color['ink'],line=self.color['faint'],muted=self.color['ink'],
                         radius=0)
        bounds={}
        image=painter.frame({'title':'','cues':[],'duration':20,'preview_label':''},
            {'narration':self.shot.get('legacy_text',self.shot.get('narration','')),
             'visual_items':self.shot.get('legacy_items'),'asset_type':'original_graphic',
             'shot_id':'D','start_time':0,'template_id':mode,'data':data,'overlay_text':'',
             'animation':{'speed':1},'narrative_role':'explanation','layout':'stacked',
             'suppress_connectors':True,'element_bounds':bounds},t)
        crop={'T05':(68,770,926,1376),'T06':(68,710,926,1220),'T07':(68,770,926,1265),
              'T10':(68,730,926,1320),'T12':(68,750,926,1310)}[mode]
        tile=ImageOps.contain(image.crop(crop),(slot.w,slot.h),Image.Resampling.LANCZOS)
        image_box=self.put(im,tile,slot.x,slot.y+(slot.h-tile.height)//2,'subject','legacy',allow=bool(bounds))
        sx=image_box.w/(crop[2]-crop[0])
        sy=image_box.h/(crop[3]-crop[1])
        for key,(x,y,right,bottom) in bounds.items():
            self.elements[key]=(Box(image_box.x+round((x-crop[0])*sx),image_box.y+round((y-crop[1])*sy),
                                    round((right-x)*sx),round((bottom-y)*sy)),'node',False)
        return image_box

    def draw_marks(self,im,t,only=None):
        d=ImageDraw.Draw(im)
        ink=self.color['gold'] if self.dark else self.color['ink']
        for mark in self.shot.get('annotations',[]):
            kind=mark['annotation_type']
            if (only and kind!=only) or (not only and kind=='highlight'):continue
            target=self.elements.get(mark['target_id'])
            source=self.elements.get(mark.get('source_id'))
            if not mark['start_time']<=t<mark['end_time'] or not target or (mark.get('source_id') and not source):
                continue
            box=target[0]
            if box.intersect(self.stage).area!=box.area or box.area==0:
                continue
            if source and (not source[0].area or source[0].intersect(self.stage).area!=source[0].area):
                continue
            q=ease((t-mark['start_time'])/self.palette['motion']['annotation_seconds'])
            if q<=0:continue
            anchor={'target_box':box.rect}
            if kind=='highlight':
                if box.pad(8).intersect(self.stage).area!=box.pad(8).area:continue
                d.rectangle((box.x-8,box.y-7,box.x+round(box.w*q)+8,box.bottom+7),fill=self.color['gold'])
            elif kind=='underline':
                if box.bottom+14>self.stage.bottom:continue
                d.line((box.x,box.bottom+11,box.x+round(box.w*q),box.bottom+11),fill=ink,width=5)
            elif kind=='circle':
                ring=box.pad(12)
                if ring.intersect(self.stage).area!=ring.area:continue
                d.arc(ring.rect,30,30+round(q*360),fill=ink,width=6)
            elif kind in {'arrow','connector','pointer'}:
                if kind!='pointer' and not source:continue
                if source and source[0].intersect(box).area:continue
                if source:
                    origin=boundary(source[0],box.center)
                else:
                    origin=(box.x-36,round(box.center[1])) if box.x-36>=self.stage.x else (box.right+36,round(box.center[1]))
                if not origin:continue
                endpoint=boundary(box,origin)
                if not endpoint or not all(self.stage.x<=x<=self.stage.right and self.stage.y<=y<=self.stage.bottom
                                            for x,y in (origin,endpoint)):continue
                x=round(origin[0]+(endpoint[0]-origin[0])*q)
                y=round(origin[1]+(endpoint[1]-origin[1])*q)
                d.line((*origin,x,y),fill=ink,width=5)
                if kind!='connector' and q>=.98:
                    a=atan2(y-origin[1],x-origin[0])
                    for side in (-1,1):
                        d.line((x,y,round(x-22*cos(a+side*.50)), round(y-22*sin(a+side*.50))),fill=ink,width=5)
                anchor.update(source=origin,target=endpoint)
            elif kind=='label':
                space=Box(box.x,box.bottom+12,min(box.w,280),self.stage.bottom-box.bottom-12)
                if space.h<42:continue
                self.label(im,mark.get('label',''),space,mark['annotation_id'],'source')
            else:continue
            self.annotation_state.append({'id':mark['annotation_id'],'anchor_position':anchor})

    def standard(self,im,t,video):
        main,head=geometry(self.family,self.stage,self.shot.get('primary_weight',.6))
        component=self.component
        if component=='type':
            c=self.color
            tile=Box(self.stage.x-16,self.stage.y+round(self.stage.h*.32),
                     self.stage.w+32,round(self.stage.h*.42))
            self.panel(im,tile,c['gold'],'field','decor',True)
            pad=self.rules['container_padding']
            banner=Box(tile.x+pad,tile.y+pad,tile.w-2*pad,tile.h-2*pad)
            if self.family=='split-horizontal':
                banner=Box(main.x,tile.y+pad,main.w-pad,tile.h-2*pad)
            offset=18 if self.family=='offset' else 0
            title=self.measured_text(self.title,banner.w-offset,banner.h,'title',c['ink'])
            self.put(im,title,banner.x+offset,banner.y+(banner.h-title.height)//2,'title','text')
            self.label(im,self.header,head,'kicker','label')
            return
        if self.family=='split-vertical':
            head=head.shift(dy=self.rules['module_gap'])
        self.title_group(im,head,role='heading' if head.w<540 or self.family=='document-focus'
                         else 'title')
        if component=='evidence':box=self.evidence(im,main,t)
        elif component=='data':box=self.data(im,main,t)
        elif component=='legacy':box=self.legacy(im,main,t)
        else:box=self.image_node(im,main,t,video)
        if self.family in {'split-horizontal','split-vertical','bleed','close-up'}:
            return
        note=self.shot.get('note',self.sub)
        key=self.shot.get('asset') or self.pick('evidence') or self.pick('data') or self.pick('photo')
        entry=self.lib.assets.get(key,{})
        if component=='evidence' and self.lib.path(key).suffix.lower()=='.json':
            note=note or self.lib.json(key).get('note','')
        source=self.shot.get('source_label') or entry.get('author') or urlsplit(entry.get('source','')).netloc
        if (note or source) and box.bottom<self.stage.bottom-175:
            self.source_note(im,box,note,source,role='body')

    def frame(self,frame,video=None):
        t=frame/self.plan['fps']
        self.elements,self.annotation_state,self.measures={},[],[]
        im=self.base.copy()
        if self.shot.get('treatment')=='opening':
            self.opening(im,t,video)
        elif self.shot.get('treatment')=='slant':
            self.slant(im,t)
        else:
            self.standard(im,t,video)
        self.draw_marks(im,t)
        self.transition(im,t)
        clock=(self.shot['start_frame']+frame)/self.plan['fps']
        cap=next((img for begin,end,img in self.caption_items if begin<=clock<end),None)
        if cap:
            self.put(im,cap,(self.W-cap.width)//2,self.rules['caption_top'],'caption','caption',allow=True)
        self.label(im,'AI生成配音',Box(self.stage.x,1790,300,62),'ai-label','source',allow=True)
        return im
