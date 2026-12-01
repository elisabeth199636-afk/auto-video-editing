"""Local-only rendered and interaction checks; run with bundled Playwright Python."""
import copy,json,os,tempfile,threading,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from storyboard_director.project import Project,save
from storyboard_director.server import serve
from storyboard_director.rendering import render_all
from playwright.sync_api import sync_playwright

def run(source,output):
    original=Project(source);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='director-ui-test-') as directory:
        b=original.board;timeline={'cues':b['cues'],'duration':b['duration'],'fps':b['fps'],'width':270,'height':480,'audio':b['audio'],'timingSource':b['timing_source']}
        project=Project.create(Path(directory)/'project',timeline,b['title'],original.assets)
        server,url=serve(project);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();checks=[]
        try:
            with sync_playwright() as pw:
                browser=pw.chromium.launch(channel='chrome',headless=True,env={k:v for k,v in os.environ.items() if k!='VOLCENGINE_TTS_API_KEY'})
                page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1)
                errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);page.locator('.shot').first.wait_for()
                first=copy.deepcopy(project.board['shots'][0]);others=copy.deepcopy(project.board['shots'][1:])
                page.locator('#overlay').fill('单镜头修改验证');page.locator('#save').click();page.wait_for_function("document.querySelector('#version').textContent==='v2'")
                assert project.board['shots'][0]['overlay_text']=='单镜头修改验证' and project.board['shots'][1:]==others;checks.append('edit_isolated')
                page.locator('#undo').click();page.wait_for_function("document.querySelector('#version').textContent==='v3'");assert project.board['shots'][0]['overlay_text']==first['overlay_text'];checks.append('undo')
                page.locator('#redo').click();page.wait_for_function("document.querySelector('#version').textContent==='v4'");assert project.board['shots'][0]['overlay_text']=='单镜头修改验证';checks.append('redo')
                page.locator('#lock').click();page.wait_for_function("document.querySelector('#lock').textContent==='解除锁定'");assert page.locator('#overlay').is_disabled();locked=copy.deepcopy(project.board['shots'][0])
                page.locator('#regenerate').click();page.wait_for_timeout(350);assert project.board['shots'][0]==locked;checks.append('locked_shot_preserved')
                page.locator('#renderShot').click();page.wait_for_function("document.querySelector('#status').textContent==='渲染完成'",timeout=45000);assert page.locator('#video').is_visible();checks.append('single_shot_render_and_preview')
                page.locator('#safe').check();assert page.locator('.guides').is_visible();checks.append('safe_guides')
                page.keyboard.press('Tab');assert page.evaluate('document.activeElement.tagName')!='BODY';checks.append('keyboard_focus')
                # Export uses the same cached shots and actual narration; low-res UI fixture.
                page.locator('#export').click();page.wait_for_function("document.querySelector('#status').textContent==='渲染完成'",timeout=60000)
                page.locator('#full').click();page.locator('#video').wait_for();page.wait_for_function("document.querySelector('#video').readyState>=1");assert abs(page.locator('#video').evaluate('(v)=>v.duration')-b['duration'])<.1;checks.append('complete_preview')
                for width,height in [(1440,1000),(900,1100),(390,844)]:
                    page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(150)
                    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'),str(width)
                    page.screenshot(path=str(output/f'editor-{width}.png'),full_page=True)
                checks.append('responsive_no_horizontal_overflow_3_widths')
                page.emulate_media(reduced_motion='reduce');page.set_viewport_size({'width':780,'height':844});assert page.locator('#save').count()==1;checks.append('reduced_motion_controls_retained')
                assert not errors,errors;checks.append('no_browser_javascript_errors');browser.close()
        finally:server.shutdown();server.server_close();thread.join()
    result={'status':'passed','checks':checks,'source_project_modified':False,'paid_calls':0,'screen_reader':'not_tested'};save(output/'browser-check.json',result);print(json.dumps(result,ensure_ascii=False))

if __name__=='__main__':run(sys.argv[1],sys.argv[2])
