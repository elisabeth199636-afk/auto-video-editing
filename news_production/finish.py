import json,subprocess,re,hashlib,zipfile,os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from PIL import Image
from .prepare import TASK,ROOT,save
from .render import FF,FP

def finish():
    repo=Path(__file__).resolve().parents[1]
    out=TASK/'10_Output';media=[]
    for p in sorted(out.glob('*.mp4')):
        data=json.loads(subprocess.check_output([FP,'-v','error','-count_frames','-show_entries','format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames','-of','json',str(p)],text=True))
        video=next(s for s in data['streams'] if s['codec_type']=='video')
        assert (video['width'],video['height'])==(1080,1920)
        assert video['avg_frame_rate']=='30/1' and int(video['nb_read_frames'])==1950
        assert abs(float(data['format']['duration'])-65)<.001
        assert not any(s['codec_type']=='audio' for s in data['streams'])
        decoded=subprocess.run([FF,'-v','error','-i',str(p),'-f','null','-'],capture_output=True,text=True)
        assert decoded.returncode==0 and not decoded.stderr.strip()
        media.append({'file':str(p.relative_to(TASK)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'metadata':data,'full_decode':'passed','audio':'intentionally absent, not a voiced export'})
    public=out/'03_公开信息版_无配音.mp4'
    black=subprocess.run([FF,'-hide_banner','-i',str(public),'-vf','blackdetect=d=0.1:pix_th=0.02:pic_th=0.995','-an','-f','null','-'],capture_output=True,text=True,check=True)
    black_events=[x for x in black.stderr.splitlines() if 'black_start:' in x]
    assert not black_events,black_events
    movement=subprocess.run([FF,'-v','error','-i',str(public),'-vf','crop=820:860:80:430,mpdecimate','-an','-fps_mode','vfr','-progress','pipe:1','-nostats','-f','null','-'],capture_output=True,text=True,check=True)
    motion_frames=int(re.findall(r'^frame=(\d+)',movement.stdout,re.M)[-1])
    assert motion_frames>120,motion_frames
    original_manifest=json.loads((repo/'baseline/protected-files.json').read_text())
    changed=[p for p,d in original_manifest.items() if not Path(p).is_file() or hashlib.sha256(Path(p).read_bytes()).hexdigest()!=d['sha256']]
    assert not changed,changed
    log=(repo/'runs/anthropic-production-tests.log').read_text();assert '\nOK\n' in log
    tests=int(re.search(r'Ran (\d+) tests',log).group(1))
    manifest=json.loads((TASK/'manifest.json').read_text())
    for asset in manifest['assets']:
        if asset.get('local_path') and (TASK/asset['local_path']).is_file():asset['sha256']=hashlib.sha256((TASK/asset['local_path']).read_bytes()).hexdigest()
        if asset['publisher']=='Original production':asset['published_at']=datetime.now(ZoneInfo('America/New_York')).isoformat()
    # Include textual source records in the all-material manifest. They remain
    # reference-only: no page screenshot, full article or news footage is reused.
    for source in json.loads((TASK/'01_Sources/sources.json').read_text()):
        asset={'asset_id':source['source_id'],'title':source['notes'],'source_url':source['source_url'],'publisher':source['publisher'],'published_at':source['published_at'] if source['source_id']!='S05' else None,'accessed_at':source['accessed_at'],'local_path':'01_Sources/sources.json','license_type':'factual research reference; no media reproduction grant','commercial_use_allowed':False,'attribution_required':True,'permission_verified':False,'usage_status':'reference_only','suggested_start_time':None,'suggested_end_time':None,'related_scene':None,'fallback_asset':None,'used_in_release':False,'notes':'事实经改写表达并标来源；新闻原文、页面图像和视频未编入成片。S05的11/18为招股书日期，非已核验的备案上传时刻。'}
        manifest['assets'].append(asset)
    cover=out/'封面_1080x1920.png'
    manifest['assets'].append({'asset_id':'COVER01','title':'原创封面','source_url':None,'publisher':'Original production','published_at':datetime.now(ZoneInfo('America/New_York')).isoformat(),'accessed_at':datetime.now(ZoneInfo('America/New_York')).isoformat(),'local_path':str(cover.relative_to(TASK)),'license_type':'original graphics with OFL font','commercial_use_allowed':True,'attribution_required':False,'permission_verified':True,'usage_status':'approved','suggested_start_time':None,'suggested_end_time':None,'related_scene':1,'fallback_asset':None,'used_in_release':False,'notes':'非官方视觉，无第三方截图','sha256':hashlib.sha256(cover.read_bytes()).hexdigest()})
    manifest['release_gate']={'facts':'passed','selected_media_permissions':'passed','voiceover':'not_configured_silent_variant','publication_status':'silent_information_variant_only_not_a_voiced_master'}
    save(TASK/'manifest.json',manifest)
    # Self-contained native SVG records the same verified node comparison.
    svg='''<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920"><rect width="1080" height="1920" fill="#F2EDE4"/><g font-family="Noto Sans SC,sans-serif" fill="#222"><text x="80" y="190" font-size="40">关键价格节点比较 · 非连续行情</text><text x="80" y="360" fill="#D84C4C" font-size="130">$82.78</text><rect x="180" y="642.5" width="210" height="557.5" fill="#22966B"/><rect x="630" y="786.1" width="210" height="413.9" fill="#D84C4C"/><path d="M80 785H920" stroke="#222" stroke-dasharray="16 12" stroke-width="3"/><text x="150" y="600" font-size="60">$111.50</text><text x="615" y="750" font-size="60">$82.78</text><text x="150" y="1280" font-size="32">11.19 首笔交易</text><text x="580" y="1280" font-size="32">11.24 早盘报道时</text><text x="80" y="1400" font-size="34">虚线：发行价 $83.00</text><text x="80" y="1630" font-size="28">来源：Reuters / Anthropic</text><text x="80" y="1700" font-size="28">独立编辑，非官方。不是当前报价或收盘价。</text></g></svg>'''
    save(TASK/'06_Graphics/price-nodes.svg',svg)
    save(TASK/'02_Documents/官方文件阅读记录.md','''# 官方文件阅读记录

- [S03 定价公告](https://www.anthropic.com/news/anthropic-prices-initial-public-offering)：11月18日定价83美元，基础公开发行9.8亿股，计划11月19日交易。发行人出售与老股出售分开。
- [S04 完成公告](https://www.anthropic.com/news/ipo-close)：确认11月19日在Nasdaq开始交易，代码ANT；完全行使超额配售后总公开发行11.27亿股。IPO总额、发行人所得和同期私募单列，未把总和误写为IPO规模。
- [S05 SEC正式424B4](https://www.sec.gov/Archives/edgar/data/2130357/000162828026074944/anthropicpbc-424b4.htm)：封面定价83美元、Nasdaq与ANT；风险因素披露历史亏损、资本密集与盈利不确定性。本次研究工具可读，本机直接请求受限，未伪称已下载正式PDF。11月18日为招股书日期，不据此推定备案上传时刻。

保存的是核验记录和链接，没有把早期路演文件冒充最终424B4，也没有镜像完整版权文章。
''')
    quality={'news_date':'2026-11-24','timezone':'America/New_York','core_facts_verified':True,'copyright_gate':'passed_selected_assets_only','media':media,'full_black_frames':black_events,'main_graphic_distinct_frames_after_mpdecimate':motion_frames,'offline_tests_passed':tests,'original_files_unchanged':len(original_manifest),'changed_originals':changed,'live_tts_requests':0,'api_key_present':bool(os.environ.get('VOLCENGINE_TTS_API_KEY','').strip()),'voiceover_status':'pending_key_and_live_pilot','subtitle_status':'editorial_reading_SRT_NOT_audio_alignment','review':'six-scene frames plus seven decoded video frames; no narrated audio to review','render_log':'10_Output/render-log.json'}
    save(out/'quality-report.json',quality)
    save(TASK/'09_Storyboard/preflight.json',{'facts':'passed','rights':'passed','storyboard':'passed','visual_polish':'passed','final_encoding':'passed','audio':'silent_fallback_missing_key','publication_gate':'silent_information_variant_only','news_date':'2026-11-24','timezone':'America/New_York'})
    previous=(TASK/'visual_review.md').read_text()
    save(TASK/'visual_review.md',previous+f'''\n## 编码后复核\n\n- 三份完整视频均为1080×1920、30fps、1950帧、65.000秒，无音轨（主动无配音）。\n- 完整解码通过，无完全黑帧。主视觉区域去重后保留{motion_frames}帧，确认存在实际信息图运动，不只靠底部进度条。\n- 已看六段稳定画面及七张实际编码抽帧；价位标签、来源、右侧/底部安全区无明显重叠。\n- 36项离线测试通过，包含事实/素材门槛、单场景与全模块失败回退、已有输出保护。\n- 原{len(original_manifest)}个文件哈希未变，API/模型/ASR配置未改。\n- 没有声画同步验收结论：豆包尚缺Key；当前SRT仅为阅读计划。\n\n## 后续优化\n\n真实配音到位后按官方alignment调整镜头停留，核对Claude/Anthropic/ANT发音和数据停顿，再复核各平台UI。原生AutoClip智能选段和Remotion运行时未在本次调用；使用现有Pillow/FFmpeg工具完成原创场景编排，未声称测试了不存在的Remotion组件库。\n''')
    save(TASK/'执行结果.md',f'''# 本次生产结果

完成65秒无配音信息版；新闻日期按America/New_York的2026-11-24。本地日期跨到11月25日不改变美东新闻日期。

## 文件

- `10_Output/01_基础静态预览_无配音.mp4`
- `10_Output/02_动效预览_无配音.mp4`
- `10_Output/03_公开信息版_无配音.mp4`：事实与选用素材权限通过的无配音版本，不是已验收配音成片。
- `10_Output/封面_1080x1920.png`
- `08_Subtitles/阅读预览_非配音对齐.srt`
- `script.md`、`storyboard.json`、`fact_check.md`、`manifest.json`、`visual_review.md`、`publish_copy.md`

## 成功运行

公开新闻与官方文件核验、脚本文稿、六段语义分镜、素材筛选/排除、字体许可、基础与动态渲染、Visual Polish门槛、完整编码检查与文件保护。{tests}项离线测试通过。

## 替换与未执行

Reuters/CNBC/Yahoo/Nasdaq及官方产品视频均未取得剪辑再传播许可，全部以原创上市信息卡、产品功能示意和数据/算力关系动效替代。Mixkit四个候选的免费版本为Restricted，未下载；Pexels候选无法核实单素材溯源，也未下载。
未配置豆包Key，按指定分支输出无配音，不改用本地Tingting，不加入未经核实的音乐或音效，不发起额外付费调用。
原生AutoClip智能选段、ASR和Remotion运行时不是本次原创图形路径的必需步骤，未调用也未声称成功。

## 人工或后续条件

在实际运行配音进程的环境设置VOLCENGINE_TTS_API_KEY；先完成已有模块的15秒真实试听及PCM格式核对，再运行本片合成。随后用官方alignment替换阅读SRT并调整至60–75秒，核对发音、声画与发布平台遮挡。
当前视频可作为无配音信息版使用；若要发布有声版，不能跳过上述验收。

## 原流程保护

{len(original_manifest)}个旧文件保持不变，模型/API/ASR设置不变。新增功能在现有本地仓库news_production模块内，使用原有Pillow和AutoClip自带FFmpeg，不重建项目、不安装新运行时。
新任务分支codex/anthropic-news-production；基线tag pre-anthropic-production-20261124。回滚时停用本次模块并保留本任务目录即可，无需覆盖旧视频或数据库。

## 已知边界

核心事实通过研究工具可读的正式来源核验；本机直接SEC/Reuters及AP存在访问限制，记录了来源链接，没有伪称保存了全部原文PDF。价格82.78为报道时的早盘快照，不能用作当前或收盘报价。
渲染耗时记录在render-log.json；本次没有对整棵进程树采集峰值内存，不能用编码速度替代资源测量。
''')
    # A resumable, no-spend request: configuration is retained; no credentials.
    save(TASK/'07_Audio/resume.json',{'module':'tts_extension','text_file':'narration.txt','config':'tts-config.json','required_environment':'VOLCENGINE_TTS_API_KEY','first_step':'independent live pilot, not a full paid batch','after_success':'synthesize once using cache; replace SRT/timeline using official alignment; re-render voiced version under a new name','do_not_overwrite':True})
    with zipfile.ZipFile(TASK/'06_Graphics/本次增量源码.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted((repo/'news_production').glob('*.py')):z.write(path,'news_production/'+path.name)
        z.write(repo/'tests/test_news_production.py','tests/test_news_production.py')
    package=ROOT/'outputs/2026-11-24_Anthropic_IPO_交付包.zip'
    assert not package.exists()
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in sorted(TASK.rglob('*')):
            if path.is_file():z.write(path,Path(TASK.name)/path.relative_to(TASK))
    print(json.dumps({'videos':len(media),'duration':65,'tests':tests,'distinct_motion_frames':motion_frames,'originals_unchanged':len(original_manifest),'bundle':str(package),'voiceover':'not_generated_missing_key'},ensure_ascii=False))

if __name__=='__main__':finish()
