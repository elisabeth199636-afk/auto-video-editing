豆包 Seed TTS 3.0 可选配音模块

当前状态
代码及离线测试已完成。当前进程缺少 VOLCENGINE_TTS_API_KEY，尚未调用真实豆包服务、生成悠悠君子试听或修改原工作流入口。
按要求保留先试听、后接入的顺序。现有 Mac Tingting 配音和 AutoClip 配置保持原样。
此模块支持被现有制作程序自动调用；它不自行接收链接/文档，也不替代原有内容分析或视频渲染工具。

接口与默认值
POST https://voice.cn-beijing.volces.com/api/v3/text-to-speech/{voice_id}/streaming
鉴权仅为 X-Api-Key，由进程环境 VOLCENGINE_TTS_API_KEY 读取。
Model: doubao-seed-tts-3.0
Voice: multi_male_youyoujunzi_v3_uranus_bigtts（悠悠君子3.0）
voice_settings: speed=1.08, volume=1.0, pitch=0
instructions: ["理性沉稳，自然口语化，重点数据适度重读，避免新闻播报腔。"]
output_format: {"format":"pcm","sample_rate":48000}
language_code=zh, enable_subtitle=true
不使用2.0的App ID、Access Token、资源ID或 req_params 包装，也没有旧版接口回退。

依赖
macOS / Linux，Python 3.9+，仅标准库。没有新增pip包、付费模型、资源包或云端服务。
缓存锁采用fcntl，当前针对这台Mac；不宣称支持Windows。
原工作流继续使用原来的本地工具；本模块无需Remotion程序也能导出其时间轴JSON。

开始试听
在本模块父目录运行：
  python3 -m tts_extension doctor
这个检查只显示Key是否已配置，不显示Key值，也不发送合成请求。

在运行该程序的同一个终端/进程环境中安全设置 VOLCENGINE_TTS_API_KEY。
不要把Key写进defaults.json、命令参数、文稿、Git或聊天记录。
可使用交付的“输入Key并试听.command”：本机隐藏输入，Key只在本次子进程环境中使用，不保存到文件。
该辅助脚本不会把Key注入已经运行的其他程序；长期启用时，实际启动工作流的进程也需要这个环境变量。

独立试听命令：
  python3 -m tts_extension preview --config tts_extension/defaults.json --cache private/tts-cache --out runs/live-pilot-01 --play
默认测试文稿约60字，目标约15秒；实际长度由服务返回决定。保留完整服务水印尾部，不截断或变速凑15秒。
每个输出目录必须是新目录；同文稿同参数的请求使用缓存，不因换输出目录重复计费。
首次真实调用将按账号已开通的该服务资费计费；没有自动购买、充值或资源包开通动作。

试听会输出：
  audio.pcm：服务原始音频字节，不重编码。
  audio.wav：试听容器，48kHz；包含本地AI标识注释。
  alignment.json：官方alignment事件和校验后的词时标。
  captions.srt：由官方时标分组得到的字幕。
  remotion.timeline.json：fps、音轨、句级场景及原始词时标。
  metadata.json：文稿/参数、缓存指纹、来源、标识请求状态；不含Key。
  pilot-receipt.json：仅真实HTTP客户端可产生有效的试听凭据；测试夹具不能批准接入。

PCM验证边界
本次读取的官方3.0 HTTP页面说明了pcm与48kHz，但未明确位深和声道数。
客户端试听容器暂按16位小端单声道封装，作为明确记录的本地假设。
真实试听后必须核对音频是否正常、时长和字词时间戳是否一致；若格式不符，应先补齐官方格式确认并调整实现，不启用到正式工作流。
这正是接入门槛的一部分，离线合成测试不能证明真实PCM约定正确。
试听凭据保留listening_review和pcm_contract_review为pending，不把“收到HTTP200”当作听感与格式验证通过。
完成首次试听检查后才记录：
  python3 -m tts_extension review-pilot --pilot runs/live-pilot-01/pilot-receipt.json --cache private/tts-cache --heard-audio --pcm-verified
这些标志表示实际完成了首次检查，不应在未试听时为了通过门槛而填写。

调整声音
  python3 -m tts_extension preview --cache private/tts-cache --out runs/pilot-speed-110 --speed 1.10 --volume 1.0 --pitch 0 --instruction "理性沉稳，自然口语化。" --play
也可编辑defaults.json中的非敏感参数，使用--config载入。
instructions是数组，多条时重复--instruction。新音色必须属于账号有权使用的3.0音色。
参数变化会改变缓存键；超时设置变化不导致内容重新计费。
首次接入凭据与声音设置绑定，换音色/表达设置后需用新试听验证，不沿用另一套声音的旧验收。

正式文本单独合成（首次试听验收后）
  python3 -m tts_extension synthesize --config tts_extension/defaults.json --cache private/tts-cache --input manuscript.txt --pilot runs/live-pilot-01/pilot-receipt.json --out runs/narration-001
一次完整文稿对应一次HTTP合成请求，不会逐字或逐句自动发起额外请求。

接入边界（已提供适配函数，当前未改原入口）
tts_extension.workflow.synthesize_or_fallback 接收：
  text：现有流程已经准备好的口播文稿。
  legacy：原有配音方法的零参数回调，返回值按原流程继续使用。
  mode：legacy（默认）或doubao_seed_tts_3。
  settings / cache_root / pilot / output_root：本模块自己的设置、缓存、首次凭据及新输出目录。
返回provider=legacy时，result即原回调结果；provider=doubao_seed_tts_3时，directory包含音轨、SRT与时间轴。
缺Key、凭据无效、流中错误、缺alignment、时间戳异常、缓存损坏或导出失败时，整段回退legacy，不混用半段豆包和半段本地配音。
legacy分支不实例化HTTP客户端，不依赖Key或缓存是否存在。
真实试听成功后，才在现有配音节点添加这个调用；继续由聊天提交一次素材，后续调用由程序完成。
当前Pillow样本的配音与渲染写在同一函数中，接入时需要在该配音区增加窄接口并映射时间轴；本轮遵守先试听后接入，没有提前改写它。

字幕与Remotion
仅使用alignment.words里的word/startTime/endTime，时间单位为秒。
保留官方原始秒值；展示帧使用30fps整数坐标，同时提供from和durationInFrames。
不按字数猜时间戳，不把无alignment的音频当成已完成精准字幕。
跨JSONL数据块、跨UTF-8字节、重复累计alignment均有测试；时钟重置或异常重叠时安全失败。
零时长标点仅附在展示文本，不伪造词高亮时长。
该JSON是带时标的分镜输入，不代表Remotion动效组件或语义分镜规划已实现。
正式合成只使用一条主音轨；替换字幕时使用无字幕母版，避免现有Pillow图片里字幕与新字幕重叠。

缓存与费用保护
缓存键包含完整文稿、模型、音色、表达参数、输出格式、语言、标识设置和PCM解释。
不包含Key或随机请求ID。同一请求并发合成有文件锁。
收到成功final CLOSED、音频拼接完成且时标校验通过后才原子提交缓存；缓存文件带SHA-256校验。
未收到final、HTTP错误、进程中断等会保留失败/不确定请求日志，不自动重试，避免已经计费后重复调用。
显式重试前确认账户记录和失败原因。必要时：
  python3 -m tts_extension retry-journal --cache private/tts-cache --cache-key <日志文件名中的64位缓存键> --allow-possible-duplicate-charge
此操作仅归档旧尝试日志；下一次合成命令才会发请求。已有成功缓存不会被覆盖。
日志只记录固定错误码和时间；不输出任意服务端错误正文、请求头或Key。
缓存与配音文稿留在本机private目录，不进入Git或交付源码压缩包。

AI生成内容标识
请求始终启用服务端aigc_watermark和aigc_metadata，并记录内容制作/传播ID。
原始PCM保留完整音频尾部，不移除节奏标识。WAV另加AI生成声音注释，时间轴携带“AI生成配音”标签。
未进行水印取证检测，不能声称验证了隐式水印；PCM封装/最终视频转码可能影响容器元数据，原始PCM与标识sidecar须保留。
接入视频时须显示AI配音标识并保留相应元数据及平台发布声明；只生成一个JSON标签不能代替最终视频中的可见标识。

测试
  python3 -m unittest discover -s tests -v
使用短合成测试音和模拟事件，不发送真实服务请求，不能当作悠悠君子试听。
另外已用模拟HTTP503经过适配函数回退到原完整67.48秒视频生成，并通过完整音视频解码。
原676个受保护文件、模型设置和现有成片的哈希均保持不变。

回滚
当前还未改写原入口，直接继续使用原配音即可。
将来接入后将本模块mode设为legacy，或移除新增调用；不会修改原有模型、API或ASR配置。
Git基线tag：pre-doubao-tts-20261124；开发分支：codex/doubao-tts-v3。
只回滚本次新增文件及窄接口，不强制重置整仓库、不恢复覆盖旧视频/项目，不删除其他用户修改。

官方来源（核验于2026-11-24）
接口：https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-http-streaming?lang=zh
音色：https://docs.volcengine.com/docs/doubao-voice/voice-list-3-0-1?lang=zh
语种：https://docs.volcengine.com/docs/doubao-voice/seed-tts-3-0-language-support?lang=zh
