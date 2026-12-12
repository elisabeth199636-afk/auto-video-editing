"""Measured boxes and slot geometry shared across visual components."""
from dataclasses import dataclass
from math import hypot

@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int
    @property
    def right(self): return self.x+self.w
    @property
    def bottom(self): return self.y+self.h
    @property
    def rect(self): return (self.x,self.y,self.right,self.bottom)
    @property
    def center(self): return (self.x+self.w/2,self.y+self.h/2)
    @property
    def area(self): return self.w*self.h
    def shift(self,dx=0,dy=0): return Box(round(self.x+dx),round(self.y+dy),self.w,self.h)
    def pad(self,p): return Box(self.x-p,self.y-p,self.w+2*p,self.h+2*p)
    def intersect(self,other):
        x,y=max(self.x,other.x),max(self.y,other.y)
        return Box(x,y,max(0,min(self.right,other.right)-x),max(0,min(self.bottom,other.bottom)-y))

def safe_at(polygon,left,right,padding):
    """Find the padded vertical interval shared by both ends of a text row."""
    def at(x):
        points=[]
        for (x1,y1),(x2,y2) in zip(polygon,polygon[1:]+polygon[:1]):
            if x1!=x2 and min(x1,x2)<=x<=max(x1,x2):
                points.append(y1+(y2-y1)*(x-x1)/(x2-x1))
        return (min(points),max(points))
    spans=[at(x) for x in (left,right)]
    return max(y[0] for y in spans)+padding, min(y[1] for y in spans)-padding

def boundary(box,towards):
    x,y=box.center
    dx,dy=towards[0]-x,towards[1]-y
    if not hypot(dx,dy):return None
    k=1/max(abs(dx)/max(1,box.w/2),abs(dy)/max(1,box.h/2))
    return round(x+dx*k),round(y+dy*k)

def geometry(family,stage,weight=.6):
    """Return two independently reusable slots. Weight controls the principal subject."""
    x,y,w,h=stage.x,stage.y,stage.w,stage.h
    weight=max(.52,min(.73,float(weight)))
    if family=='split-horizontal':
        half=round(w*(1-weight))
        return Box(x+half+32,y+92,w-half-32,h-180),Box(x,y+160,half-16,h-192)
    if family=='split-vertical':
        half=round(h*(weight-.04))
        return Box(x,y,w,half),Box(x+40,y+half,w-80,h-half)
    if family in {'bleed','close-up'}:
        return Box(0,0,x*2+w,round(h*.71)),Box(x,y+round(h*.71),w,round(h*.29))
    if family=='document-focus':
        return Box(x+48,y+260,w-48,h-440),Box(x,y,w,250)
    if family=='sequence':
        return Box(x,y+290,w,h-415),Box(x,y,w,270)
    return Box(x+40,y+round(h*.32),w-40,round(h*.49)),Box(x,y,w,round(h*.31))
