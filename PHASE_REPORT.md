# AI Storyboard Director 本轮交付

日期：2026-12-01。基线23463b2；开发分支codex/storyboard-director-20261201。完成Phase0、Phase1，并提前验证独立镜头渲染、基础编辑与合成的最小闭环；不表示全部Phase2–5完成。

## 新增与修改

- 新增IMPLEMENTATION_PLAN.md、storyboard_director/、motion_templates/、tests/test_storyboard_director.py、tests/director_browser_check.py及映刻director-workflow参考。
- 修改两个既有voice_server，仅加入可选、失败返回原视频的导演钩子；旧任务未开启时继续原路径。新增任务Motion预设开启，Basic关闭。
- 更新映刻技能和new_task.py；已备份后同步本机安装技能。TTS客户端、模型、音色、鉴权、语速、原始缓存及历史视频不修改。

## 实际运行

复用已有科技教程的官方字词时间轴及原配音，生成43.833秒、1080×1920、30fps、单音轨H.264/AAC工程验收片，共10镜头。规则生成后由当前聊天导入视觉提纲，锁定/时间校验仍生效。不是新的新闻发布版，也没有开始制作此前待确认的Claude选题。

导演项目保存在工作区outputs/2026-12-01_StoryboardDirector_MVP_v2。以该目录latest_export.json指向最新renders/run-.../final.mp4。该导出包含10个独立镜头、10个无字幕无声动效片段、SRT、测试区间WAV、原片素材与实际裁切片段、分镜JSON/Markdown、可编辑参数源文件及渲染日志。工程预览无未获准的新闻/推文像素；真实截图采集和权利审核仍复用news_evidence，缺失时明确显示原创摘要。

## 引擎与开源对应

6个指定仓库已实际检查，详见storyboard_director/TECH_REFERENCE_AUDIT.json及IMPLEMENTATION_PLAN.md。没有复制这些项目代码进入组件库。

主路径复用现有Pillow/FFmpeg及Noto字体，未新增Python依赖。HyperFrames在private/hyperframes-probe隔离安装：仓库main标0.10.5，但npm返回404；发布版0.10.4实测3秒竖屏HTML/GSAP MP4与2秒ProRes MOV带Alpha成功。安装78项npm依赖，不影响旧Python环境，遥测关闭，未启用云或新TTS服务。Probe曾自动缓存Google Fonts Inter，未将该缓存或GSAP库加入公开源码。

GSAP3.14.2使用独立Standard License，不继承HyperFrames的Apache许可；当前编辑器没有使用GSAP来搭建无代码动画生成器。Motion Script的MIT排除字体/素材/Logo；OpenMontage的AGPL代码未纳入。PySceneDetect依赖未安装，本轮合法本地切片使用FFmpeg。透明MOV已检查实际Alpha像素；未在Premiere/Resolve等剪辑软件内做导入验收。

## 验证

- 原有86项 + 新增19项 = 105项回归通过（含最终补充的来源防伪校验）。
- 浏览器11项行为检查通过，包括编辑隔离、锁定、撤销/恢复、单镜头渲染、完整预览、键盘焦点、安全区及三种宽度无水平溢出；未做读屏软件验收。
- 原有676项保护文件全部一致；TTS客户端Git差异为空。
- 3个2秒音频片段的零偏移相关系数均大于0.9999；后续仅画面调整的最终导出音频包与被抽查版本一致。完整视频解码通过，单音轨、原速、单层字幕。
- 动效/素材缓存校验、单镜头修改不影响其他镜头、素材许可门槛、单镜头故障回退、全模块保留原视频均有测试。
- Alpha通道最小/最大值0/255。12个基础组件静帧逐一渲染，测试数值明确标记为TEST ONLY，不作真实金融数据。
- 最新样本主导出约17.8秒（含素材包处理）；峰值Python RSS约402MB，仅当前进程，不是Chrome/FFmpeg进程树峰值。具体值及输出路径以acceptance.json为准。
- 付费API调用0，原配音/源视频未覆盖。中间失败及解决记录见验收目录failure_log.jsonl。

## 已知范围与下一阶段

现阶段自动规划是当前聊天导入 + 可解释规则回退，没有假装调用新分镜模型或完成视觉语义识别。模板为临时统一Theme的参数化基础版；T05当前为经核验显式数据的柱状图，折线/复杂图表仍待完成。真实新闻/推文获取依赖既有网络、登录和逐素材权利检查，本轮没有新增获授权新闻样本。端到端测试选用已有科技教程，没有发布为科技财经新闻。

高级编辑器功能（复制/重排镜头并同步口播、多进程编辑锁、跨重启redo）、长片镜头检测/ASR/视觉理解、网络素材自动搜索、Figma/MasterGo视觉规范导入、全部模板美术深化及剪辑软件兼容验收仍未完成。HyperFrames尚未替代默认渲染器，透明导出是独立技术验证。工作流没有迁移数据库或修改AutoClip原生UI。

## 回滚

关闭task.json中storyboard_director.enabled即走原路径；Basic默认关闭。停止本地预览服务可释放端口。代码为独立开发提交，可回退该提交恢复旧技能/钩子；已安装技能的备份位于本机验收目录skill-before-upgrade。原片、缓存、数据库及历史配置未迁移，无须恢复数据。本报告记录本机验收；当前仓库发布的是脱敏源码副本，不含验收素材、备份、临时token或本机完整Git历史。公开副本的独立验证见docs/VALIDATION.json。
