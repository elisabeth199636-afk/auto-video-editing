"""Optional frame adapter, compatible with the existing video timeline/encoder."""
from .components import Components,load_tokens

def validate_bindings(bindings):
    for b in bindings:
        if b.get('end_time',0)<=b.get('start_time',0):raise ValueError('invalid_binding_clock')
        if not b.get('scene_id') or not b.get('asset_id'):raise ValueError('binding_identity_required')
        if b.get('animation_type') not in ['NewsHighlight','TweetCard','NewsCollage']:raise ValueError('unsupported_animation_type')
        if not 0<=b.get('relevance_score',0)<=1:raise ValueError('invalid_relevance_score')
    intervals=sorted((b['start_time'],b['end_time']) for b in bindings)
    if any(a[1]>b[0]+1e-6 for a,b in zip(intervals,intervals[1:])):raise ValueError('overlapping_bindings')

class Enhancer:
    def __init__(self,store,bindings,tokens=None,release=True):
        validate_bindings(bindings);self.store=store;self.bindings=bindings;self.tokens=load_tokens(tokens);self.components=Components(store,self.tokens,release);self.failures={};self.fallbacks=set();self.applied_scenes=set();self.release=release

    def apply(self,original,t,static=False):
        binding=next((b for b in self.bindings if b['start_time']<=t<b['end_time']),None)
        if binding is None:return original
        try:
            # Weak/unverified matches preserve the actual original scene.
            if binding.get('relevance_score',0)<.6 or binding.get('context_verified') is not True:return original
            evidence=binding.get('evidence_text','').strip()
            assets=[self.store.get(i) for i in (binding.get('asset_ids') or [binding['asset_id']])]
            corpus='\n'.join((a.get('evidence_text') or '')+'\n'+(a.get('title') or '')+'\n'+((a.get('summary') or '') if a.get('summary_verified') else '') for a in assets)
            unavailable=all(a.get('capture_status')=='failed' for a in assets) and binding.get('source_url')==assets[0]['source_url']
            if not unavailable and (not evidence or evidence.casefold() not in corpus.casefold()):return original
            if original.width*1920!=original.height*1080:raise ValueError('unsupported_output_aspect')
            body=self.components.render(binding,t-binding['start_time'],static)
            canvas=original.copy();sx=original.width/self.tokens['canvas_width'];sy=original.height/self.tokens['canvas_height']
            from PIL import ImageDraw
            pad=self.tokens.get('clear_padding',0)
            ImageDraw.Draw(canvas).rectangle((round((self.tokens['body_x']-pad)*sx),round((self.tokens['body_y']-pad)*sy),round((self.tokens['body_x']+self.tokens['body_width']+pad)*sx),round((self.tokens['body_y']+self.tokens['body_height']+pad)*sy)),fill=self.tokens['background'])
            if sx!=1:body=body.resize((round(body.width*sx),round(body.height*sy)))
            canvas.paste(body,(round(self.tokens['body_x']*sx),round(self.tokens['body_y']*sy)),body)
            self.applied_scenes.add(binding['scene_id'])
            return canvas
        except Exception as error:
            scene=binding['scene_id'];self.fallbacks.add(scene)
            if scene not in self.failures:
                self.failures[scene]=type(error).__name__;self.store.log(binding['asset_id'],'scene_render_fallback',scene_id=scene,error_type=type(error).__name__)
            return original

def attach(renderer,store,bindings,enabled=False,release=True,tokens=None):
    """Opt-in only. No patches to TTS, subtitle logic, timeline or encoder."""
    if hasattr(renderer,'_news_evidence_original_frame'):detach(renderer)
    if not enabled:return renderer
    engine=Enhancer(store,bindings,tokens,release);original=renderer.frame
    def frame(t,*args,**kwargs):
        image=original(t,*args,**kwargs)
        mode=kwargs.get('mode',args[0] if args else 'motion')
        return engine.apply(image,t,mode=='basic')
    renderer._news_evidence_original_frame=original;renderer.frame=frame;renderer.news_evidence=engine
    return renderer

def detach(renderer):
    if hasattr(renderer,'_news_evidence_original_frame'):
        renderer.frame=renderer._news_evidence_original_frame;del renderer._news_evidence_original_frame
        if hasattr(renderer,'news_evidence'):del renderer.news_evidence
    return renderer
