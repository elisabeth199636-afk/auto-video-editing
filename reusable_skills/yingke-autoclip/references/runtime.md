# 本机运行参考

在新聊天第一次使用时，先运行技能的 `scripts/check_runtime.py`，再按本页选择组件。本页不含Key，不需要读取旧聊天。

## 实跑模块

| 模块 | 已有作用 | 新主题注意事项 |
| --- | --- | --- |
| `news_production/render.py` | 字体、文本sprite、ease、Pillow信息图；FFmpeg/FFprobe位置 | 新闻案例带固定TASK、6段及价格，复用绘图方法，不复用事实/数值 |
| `episode_production/render.py` | 分行、段落、卡片、逐帧编码、深色系列封面 | `Renderer.__init__`及stage固定第一集；`encode`较通用；封面支持`episode_number/output/editorial_dark/subtitle`可选参数 |
| `episode2_production/render.py` | 9段工具教程、语义触发、计数和文件/代码示意 | 固定第二集TASK、TRIGGERS与文稿；为新集创建小适配器，设置自己的theme、timeline、captions、stage |
| `tts2_extension/client.py` | 2.0 HTTP流式JSONL、音频拼接、句词事件、缓存、账本 | `Settings`全局默认是悠悠君子2.0；当前制作预设显式传入咪仔，勿改全局默认 |
| `tts2_extension/timeline.py` | 文稿一致性检查、官方字词到场景/SRT、phrase_time | 任意段数可规划；原函数有最少60秒的旧目标，单集包装应改成实际音频加约0.7秒自然尾帧，不能给短音频凑时长 |
| `tts2_extension/run.py` | copy_audio、Mac隐藏Key输入、optional_voiceover边界 | CLI主流程固定六场景，不是任意主题入口；音色与任务自定义后仍须检查这些固定假设 |
| `episode_production/voice_server.py` | 仅本机Key页、token/Origin校验、试听后继续、视频解码验证 | Production引用第一集全局TASK；新任务覆盖init/update/full或写小适配器，不直接执行旧main；make_handler支持`page=` |
| `episode2_production/voice_server.py` | 第二集自动试听缓存/配音/封面导出、offset_timeline | 全局仍固定第二集；`offset_timeline`能移动场景、cue及嵌套words，作为新任务参考 |
| `verify_protected.py` | 676个初始文件哈希保护 | 新改核心共享文件时运行；单纯添加新素材/任务不必反复全测 |

`tts_extension`是较早的3.0独立模块，不在当前2.0制作预设中。不要因HTTP路径含v3而切换语音模型。

## 任意主题从新任务开始

由Codex内部执行：

```bash
python3 -B ~/.codex/skills/yingke-autoclip/scripts/new_task.py --topic "新主题" --episode 3 --duration 150
```

输出会是一个全新目录和`task.json`，事实、素材、声音门槛均为未完成；不会调用旧单集main或API。默认输出落在原项目outputs中；需要迁移环境时显式传`--runtime-root`和/或`--output-root`。

在新目录写入来源、旁白和分镜。优先复用以上组件，为新任务单独创建适配器（例如项目的`runs/<新任务>/production.py`或新集模块）。不能直接对旧`content.py`里的全局常量做替换，否则会覆盖已有作品。

任务配置包含最新制作预设，仅在本任务生效。分镜与渲染器至少对齐以下概念；可保留既有schema，不为了统一字段名重构原系统：

```json
{
  "scenes": [{
    "scene": 1, "start": 0, "end": 10,
    "narration": "中文旁白", "component": "keyword-reveal",
    "core_point": "本段重点", "assets": [], "data_sources": [],
    "trigger_phrases": ["重点词"], "animation": {},
    "fallback": "static_original_layout",
    "timing_source": "editorial_reading_NOT_audio_alignment"
  }]
}
```

有真实配音后，`timing_source`改为官方字幕时钟，保留每词start/end。帧数依据实际音频决定。新增带封面版时：视频加1秒、音频延迟1秒、SRT和所有场景/cue/嵌套词时间同时加1秒。保留无封面版，不重复给已有带封面版叠片头。

## 配音的费用及恢复

1. `Client(cache, Settings(...)).synthesize(text)`先检查缓存完整性，缓存命中无需网络和Key。保持段落分隔、全文及参数稳定，避免无意义改字触发新合成。
2. 若无缓存且无进程Key，调用既有本地隐藏输入或受保护loopback表单，Key只留在运行进程。旧HTTP地址、session token、pid都是临时的，不能在新聊天沿用。
3. 约15秒同音色试听的旧缓存可复用；技术检查、人工试听分别记录。自动继续需遵循用户已选的流程，不凭空声称人工听过。
4. 完整稿合成一次，复制provider.mp3、audio.wav、words.json、alignment.json和metadata到本任务。Key及时清除，FFmpeg子进程不携带Key。
5. 该客户端验证音频时长最多180秒/请求，正文通常需略短于180秒以容纳停顿。更长稿先按用户分集需求拆成独立集；若确需拼接多请求，先明确将有多段现有TTS调用，并实现每段字词时钟偏移，不能直接放宽限制或重发失败请求。
6. HTTP失败、终止事件缺失或不确定计费账本时保留成功文件，不自动重试、不删除账本后盲目再发；核对缓存和已完成输出后决定恢复点。禁止把原始服务错误正文或鉴权头写日志。
7. 当前映刻制作预设使用`Settings(..., audible_watermark=False)`，对应官方可选的`additions.aigc_watermark=false`，避免末尾节奏声；`aigc_metadata.enable`仍为true，画面继续标明AI配音。客户端全局默认True及其旧缓存标识不变。新设置的缓存与旧设置隔离，不能修改旧provider.mp3/WAV来伪造无节奏源。新合成仍可能消耗额度，本次维护不调用TTS；正式出片复核最后3秒的源音频与导出音轨。官方接口文档：https://docs.volcengine.com/docs/doubao-voice/unidirectional-streaming-text-to-speech-http?lang=zh 。参数可选不代表已核验各平台的具体标识要求。

## 输出与素材记录

标准目录：01_Sources、02_Documents、03_Reference、04_Footage、05_Stock、06_Graphics、07_Audio、08_Subtitles、09_Storyboard、10_Output。

至少交付MP4、封面、SRT、旁白、时间轴、fact_check、manifest、visual_review与publish_copy。研究/草稿用.txt或现有项目约定，勿为格式重做整条链。

manifest每个素材记录：asset_id、title、source_url、publisher、published_at、accessed_at、local_path、license_type、commercial_use_allowed、attribution_required、permission_verified、usage_status、suggested_start_time、suggested_end_time、related_scene、fallback_asset、notes。状态用approved/reference_only/pending_review/rejected。未确认授权的新闻/平台视频默认reference_only，不进入公开成片。

资料已核实、选用画面权利清楚、声音/编码通过时才记录相应门槛为passed。尚未人工听过全片时如实记录pending，不以技术通过替代人工意见。原始音频及可用的无字幕中间文件优先保留。

## 检查与回滚

通过FFprobe检查1080×1920、30fps、单音轨、真实时长；FFmpeg完整解码；看关键帧的裁切、字幕/数据遮挡、字体、颜色及转场。新增共享逻辑有变时运行相关离线测试；68项是2026-12-01的历史基准，不自动当作新任务已测结果。

截至该日：第二集有声版含封面160.766667秒，MP4技术检查通过；人工全片听审单独待确认。第一、二集成品可供视觉和结构参考，不把其中AI示例当成真实工具执行截图。

回滚方式：停用新增适配器/本地配音页，继续原入口；视频分别保存，不删旧项目与缓存。技能位于用户技能目录，只删除新建技能目录即可撤销命名调用，不涉及卸载AutoClip。不要用`git reset --hard`处理用户工作。
