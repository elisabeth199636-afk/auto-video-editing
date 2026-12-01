"""Token-protected loopback storyboard editor; never serves arbitrary files."""
import json, mimetypes, secrets, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from .project import Project
from .rendering import thumbnail, render_shot, render_all
from .planning import TEMPLATES

def serve(project,port=0):
    token=secrets.token_urlsafe(32);state={'busy':False,'message':'就绪'};job_lock=threading.Lock()
    def snapshot():
        b=json.loads(json.dumps(project.board));root=project.root
        for s in b['shots']:
            p=thumbnail(project,s);s['thumbnail_url']='/file/'+str(p.relative_to(root))+'?token='+token
            from .rendering import shot_key,palette
            clip=root/'shots'/(s['shot_id']+'-'+shot_key(b,s,palette(project))+'.mp4')
            s['video_url']='/file/'+str(clip.relative_to(root))+'?token='+token if clip.exists() else None
        latest=root/'latest_export.json';b['final_url']=None
        if latest.exists():
            report=json.loads(latest.read_text());b['final_url']='/file/'+str(Path(report['video']).relative_to(root))+'?token='+token
        return {'board':b,'templates':TEMPLATES,'assets':[{'asset_id':a['asset_id'],'description':a.get('description',''),'license_status':a.get('license_status')} for a in project.assets],**state}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def respond(self,data,status=200,kind='application/json; charset=utf-8'):
            body=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
            self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(body)
        def authorized(self):return secrets.compare_digest(parse_qs(urlsplit(self.path).query).get('token',[''])[0],token)
        def do_GET(self):
            if not self.authorized():return self.respond({'error':'unauthorized'},403)
            route=urlsplit(self.path).path
            if route=='/':return self.respond(Path(__file__).with_name('editor.html').read_bytes(),kind='text/html; charset=utf-8')
            if route=='/state':
                if state['busy']:return self.respond(snapshot())
                with project.lock:return self.respond(snapshot())
            if route.startswith('/file/'):
                from urllib.parse import unquote
                p=(project.root/unquote(route[6:])).resolve()
                if project.root not in p.parents or not p.is_file() or p.suffix.lower() not in ['.mp4','.jpg','.png','.srt','.wav']:return self.respond({'error':'not_found'},404)
                raw=p.read_bytes();start=0;end=len(raw)-1;status=200;value=self.headers.get('Range','')
                if value.startswith('bytes='):
                    try:
                        parts=value[6:].split('-');start=int(parts[0]);end=min(end,int(parts[1])) if parts[1] else end
                        if start>end or start<0:raise ValueError()
                        status=206
                    except Exception:return self.respond({'error':'invalid_range'},416)
                self.send_response(status);self.send_header('Content-Type',mimetypes.guess_type(str(p))[0] or 'application/octet-stream');self.send_header('Content-Length',str(end-start+1));self.send_header('Accept-Ranges','bytes');self.send_header('Cache-Control','no-store')
                if status==206:self.send_header('Content-Range',f'bytes {start}-{end}/{len(raw)}')
                self.end_headers();self.wfile.write(raw[start:end+1]);return
            self.respond({'error':'not_found'},404)
        def do_POST(self):
            origin=self.headers.get('Origin');host=self.headers.get('Host')
            if not self.authorized() or (origin and origin!='http://'+host):return self.respond({'error':'unauthorized_origin'},403)
            length=int(self.headers.get('Content-Length',0))
            if not 0<length<65536:return self.respond({'error':'invalid_request_size'},400)
            try:
                data=json.loads(self.rfile.read(length));action=urlsplit(self.path).path
                if state['busy']:return self.respond({'error':'render_in_progress'},409)
                if action in ['/render-shot','/export']:
                    if not job_lock.acquire(False):return self.respond({'error':'render_in_progress'},409)
                    shot=next((s for s in project.board['shots'] if s['shot_id']==data.get('shot_id')),None)
                    if action=='/render-shot' and shot is None:job_lock.release();raise ValueError('unknown_shot')
                    state.update(busy=True,message='正在渲染；已完成镜头将复用缓存')
                    def work():
                        try:
                            with project.lock:
                                render_shot(project,shot) if action=='/render-shot' else render_all(project)
                            state['message']='渲染完成'
                        except Exception as e:state['message']='渲染失败，原文件保留：'+type(e).__name__
                        finally:state['busy']=False;job_lock.release()
                    threading.Thread(target=work,daemon=True).start();return self.respond({'accepted':True},202)
                if action=='/edit':project.edit(data['shot_id'],data['changes'],data.get('version'))
                elif action=='/regenerate':project.regenerate(data.get('shot_id'))
                elif action=='/undo':project.undo()
                elif action=='/redo':project.redo()
                elif action=='/boundary':project.boundary(data['shot_id'],data['end_time'])
                else:raise ValueError('unknown_action')
                return self.respond(snapshot())
            except (ValueError,KeyError,StopIteration,TypeError) as e:return self.respond({'error':str(e) or type(e).__name__},400)
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler);return server,'http://127.0.0.1:'+str(server.server_port)+'/?token='+token

def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('project');args=p.parse_args();server,url=serve(Project(args.project));print(url,flush=True);server.serve_forever()

if __name__=='__main__':main()
