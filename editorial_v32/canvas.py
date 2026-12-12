from PIL import ImageDraw
from editorial_v3.scenes import Canvas, ease
from editorial_v31.canvas import Canvas31
from editorial_v31.layout import Box


class Stage(Canvas31):
    def photo_at(self, im, key, *args, **kwargs):
        super().photo_at(im,key,*args,**kwargs)
        self.drawn.add(key)

    def picture_tile(self, key, *args, **kwargs):
        tile = super().picture_tile(key,*args,**kwargs)
        self.drawn.add(key)
        return tile

    def mark(self, im, key, *args, **kwargs):
        # Legacy fixed marks have no reliable anchors. Keep actual artwork.
        if key not in ('ink-arrow','ink-circle','ink-underline'):
            super().mark(im,key,*args,**kwargs)
            self.drawn.add(key)

    def document_stage(self, im, t):
        key = self.pick('evidence')
        row = self.lib.json(key)
        d = ImageDraw.Draw(im)
        if self.shot.get('accent'):
            d.polygon([(0,0),(1080,0),(1080,360),(0,505)],fill=self.color['gold'])
        hero = self.shot.get('hero')
        if hero:
            self.label(im,self.header,Box(65,135,460,100),'headline-source','label')
            self.label(im,self.title,Box(65,251,460,370),'headline','heading')
            tile = self.picture_tile(hero,474,474,False,0)
            self.put(im,tile,540,116,'hero','image')
        else:
            self.heading(im,t,y=220,size=98)
        if self.shot.get('emblem'):
            tile = self.picture_tile(self.shot['emblem'],320,320,False,0)
            self.put(im,tile,690,147,'emblem','image')
        base = 962 if self.shot.get('plot') else 646 if hero else 516
        y = base + round(24*(1-ease(t/.45)))
        ink = self.color['ink']
        d.polygon([(55,y+30),(994,y-22),(1020,y+516),(74,y+550)],fill=self.color['shadow'])
        paper = Box(80,y,918,513)
        self.panel(im,paper,self.color['white'],'document','decor',True)
        self.label(im,row['publisher'],Box(122,y+38,820,70),'publisher','label',ink)
        self.label(im,row['date']+'   /   来源摘要',Box(122,y+97,840,48),'date','source',self.color['green'])
        d.line((122,y+150,945,y+150),fill=self.color['faint'],width=2)
        self.label(im,row['title'],Box(122,y+178,831,184),'doc-title','heading',ink)
        quote = self.measured_text(row['quote'],804,106,'body',ink)
        box = Box(128,y+378,quote.width,quote.height)
        self.elements['quote'] = (box,'text',False)
        self.draw_marks(im,t,only='highlight')
        self.put(im,quote,box.x,box.y,'quote','text')
        if not all(name in self.elements for name in ('publisher','doc-title','quote','date')):
            raise ValueError('证据层级不完整')
        self.drawn.add(key)
        return row['note']

    def detail(self, im, beat, progress, top=1100):
        # Reveal a new layer inside the reserved information band.
        color = self.color
        d = ImageDraw.Draw(im)
        x = self.stage.x
        w = self.stage.w
        y = top + round(40*(1-progress))
        if beat.get('image'):
            tile = self.picture_tile(beat['image'],435,315,False,0)
            self.put(im,tile,x,y,'inset','image')
            x += tile.width+32
            w -= tile.width+32
        d.rectangle((x,y,x+round((w-1)*progress),y+11),fill=color['gold'])
        tile = self.measured_text(beat['text'],w, self.stage.bottom-y-40,'heading',self.ink)
        self.put(im,tile,x,y+36,'advance','text')

    def frame(self, frame, video=None):
        t = frame/self.plan['fps']
        self.elements,self.annotation_state,self.measures = {},[],[]
        self.drawn = set()
        im = self.base.copy()
        shot = self.shot
        now = next(b for b in reversed(shot['beats']) if b['frame']<=frame)
        elapsed = (frame-now['frame'])/self.plan['fps']
        q = ease(elapsed/now['animation_seconds'])
        scene = self.scene
        if shot.get('treatment')=='opening':
            self.opening(im,t,video)
        elif scene=='type':
            self.slant(im,t)
        elif scene=='document' and self.lib.path(self.pick('evidence')).suffix=='.json':
            note = self.document_stage(im,t)
            if shot.get('plot'):
                self.line_chart(im,Box(66,476,950,482),t*.56, self.lib.json(shot['plot']))
                self.drawn.add(shot['plot'])
            else:
                detail = dict(text=note) if now['animation']=='establish' else now
                self.detail(im,detail,q,top=1240 if shot.get('hero') else 1100)
        else:
            painter = {'data':Canvas.data,'collage':Canvas.collage,'broll':Canvas.broll,
                       'concept':Canvas.concept,'document':Canvas.document}[scene]
            painter(self,im,t,video)
            if scene=='data':
                self.drawn.add(self.pick('data'))
        if now['animation']=='reveal' and ('document' not in self.elements or shot.get('plot')):
            # Keep the original subject in place and replace only its title band.
            dark = scene in ('type','broll')
            band = Box(54,107 if scene!='broll' else 1110,969,362 if scene!='type' else 272)
            if scene=='broll':
                band = Box(60,1150,963,155)
            fill = self.color['ink' if dark else 'gold']
            tile = self.measured_text(now['text'],band.w-70,band.h-36,'heading',
                                      self.color['gold' if dark else 'ink'])
            layer = im.copy()
            ImageDraw.Draw(layer).rectangle(band.rect,fill=fill)
            layer.paste(tile,(band.x+34,band.y+(band.h-tile.height)//2),tile)
            right = band.x+round(q*band.w)
            if right>band.x:
                rect=(band.x,band.y,right,band.bottom)
                im.paste(layer.crop(rect),rect)
        self.draw_marks(im,t)
        self.transition(im,t)
        clock = (shot['start_frame']+frame)/self.plan['fps']
        cap = next((img for start,end,img in self.caption_items if start<=clock<end),None)
        if cap:
            self.put(im,cap,(self.W-cap.width)//2,self.rules['caption_top'],'caption','caption',allow=True)
        self.label(im,'AI生成配音',Box(self.stage.x,1790,300,62),'ai-label','source',allow=True)
        return im
