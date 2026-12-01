# 开源项目与模块对应关系

核对日期：2026-12-01。以下区分实际依赖、设计参考、可选适配与未来候选；没有把“阅读过”写成“已安装或已接入”。

## 实际使用

| 项目 | 对应功能/代码 | 使用方式与许可 |
| --- | --- | --- |
| [Playwright](https://github.com/microsoft/playwright) | `news_evidence/browser.py`、浏览器夹具 | 真实网页/X DOM定位、原生截图、2x坐标；复用已有Python包。[Apache-2.0](https://github.com/microsoft/playwright/blob/main/LICENSE) |
| [Pillow](https://github.com/python-pillow/Pillow) | `news_evidence/components.py`、各渲染器 | 文字、图层、高亮、透视、截图排版及帧合成。已验收11.3.0，[MIT-CMU](https://github.com/python-pillow/Pillow/blob/11.3.0/LICENSE) |
| [FFmpeg](https://github.com/FFmpeg/FFmpeg) | `news_evidence/video.py`、`episode_production/render.py`、`tts2_extension/client.py` | 调用本机程序编码、解码、保留音轨、检查文件；不捆绑二进制。[许可随构建及组件变化](https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md)。本机现有9.0.2构建声明GPL-3.0-or-later |
| [Noto CJK](https://github.com/notofonts/noto-cjk) | 中文标题、字幕、信息图字体 | 使用本机合法字体。仓库仅带[OFL文本](assets/NotoSansSC-OFL.txt)，不带字体二进制；字体适用SIL OFL 1.1 |
| [CPython](https://github.com/python/cpython) | Python运行时、JSON/HTTP/缓存/文件处理 | 使用现有解释器及标准库，适用其[PSF及随附许可](https://github.com/python/cpython/blob/main/LICENSE) |

## 设计参考、可选适配和未接入项目

| 项目 | 参考或预留位置 | 当前状态与许可说明 |
| --- | --- | --- |
| [x-shot-skill](https://github.com/Eyeseas/x-shot-skill) | X原生article截图、系统Chrome、2x思路 | 设计参考，独立Python实现；未复制其脚本或使用隐藏登录障碍的逻辑。[MIT](https://github.com/Eyeseas/x-shot-skill/blob/main/LICENSE) |
| [tweetcapture](https://github.com/xacnio/tweetcapture) | X截图方案评估 | 已评估、未安装/采用。[MIT](https://github.com/xacnio/tweetcapture/blob/main/LICENSE) |
| [trafilatura](https://github.com/adbar/trafilatura) | `browser.py`可选正文提取分支 | 当前环境未安装；可见DOM/JSON-LD为实际路径。当前[Apache-2.0](https://github.com/adbar/trafilatura/blob/master/LICENSE)，旧于1.8.0的版本曾用GPLv3+，不能混同 |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | 后续有权视频获取候选 | 本机AutoClip环境已有包，本引擎第一、二阶段未调用下载。[源码Unlicense](https://github.com/yt-dlp/yt-dlp/blob/master/LICENSE)，发行二进制的附带依赖可能适用其他条款 |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | 后续本地转录候选 | 未安装/接入，未下载模型。[MIT](https://github.com/SYSTRAN/faster-whisper/blob/master/LICENSE)；不把CUDA加速描述为Apple Metal加速 |
| [WhisperX](https://github.com/m-bain/whisperX) | 后续词对齐/转录候选 | 未安装/接入，未下载模型。[BSD-2-Clause](https://github.com/m-bain/whisperX/blob/main/LICENSE) |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | 后续镜头切分候选 | 未安装/接入。[BSD-3-Clause](https://github.com/Breakthrough/PySceneDetect/blob/main/LICENSE) |
| [Remotion](https://github.com/remotion-dev/remotion) | 未来渲染选项 | 当前未安装，截图组件用Pillow/FFmpeg独立实现。适用[Remotion自定义许可](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md)，不能按MIT宣传，部分主体需要商业许可 |
| [remotion-prompts](https://github.com/manalkaff/remotion-prompts/tree/main/prompts/news-screenshot-animation) | 新闻截图高亮/推进/空间效果参考 | 仅设计参考；使用DOM坐标，未使用其OCR方案或复制实现。[MIT](https://github.com/manalkaff/remotion-prompts/blob/main/LICENSE) |
| [Motion Skill](https://github.com/derek-zhuolin/motion-skill) | 早期动效规划与模块化方案参考 | 未作为运行时插件、未复制研究资产。其[MIT文件](https://github.com/derek-zhuolin/motion-skill/blob/2a7102b186aa896d4e75d990d67c7bfdc11c9ed5/LICENSE)仅覆盖[列明范围](https://github.com/derek-zhuolin/motion-skill/blob/2a7102b186aa896d4e75d990d67c7bfdc11c9ed5/LICENSE_SCOPE.md)，不涵盖全部历史档案/第三方素材 |
| [Remotion Skills](https://github.com/remotion-dev/skills) | 早期官方实践文档参考 | 阅读过相关文档，未复制或安装其技能；仓库本次未识别统一许可证，不据此授予商用组件许可 |

详细选型快照另见 [TECH_SELECTION.json](news_evidence/TECH_SELECTION.json)。它是当时的依赖审阅记录，不是锁文件，也不代替后续版本复核。

## v1.2 分镜导演升级的对应项目

本轮实际读取以下仓库的README、LICENSE、依赖及代表性源码/目录树。组件为独立实现，没有复制这些参考项目代码或安装其技能。逐项目树哈希见[选型审阅记录](storyboard_director/TECH_REFERENCE_AUDIT.json)。

| 项目 | 对应能力 | 本次使用状态与许可 |
| --- | --- | --- |
| [Shotkit](https://github.com/whystrohm/shotkit) | 分镜板、卡片审核、来源哈希与方案导出 | 设计参考，未安装Canvas或调用其MCP；[Apache-2.0](https://github.com/whystrohm/shotkit/blob/main/LICENSE)；其Remotion渲染依赖不自动成为本项目依赖 |
| [Motion Script](https://github.com/marcoantoniovillalva-bot/motion-script) | 根据字幕规划B-roll、动效选择 | 参考`broll-plan.mjs`思路，未调用OpenRouter或其Windows流程；[MIT正文及范围排除](https://github.com/marcoantoniovillalva-bot/motion-script/blob/master/LICENSE)，字体、媒体及品牌Logo另行适用 |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | HTML/JS独立动效渲染、竖屏MP4、Alpha MOV | **可选独立适配已实测**，主路径仍为Pillow/FFmpeg；隔离npm版0.10.4、Node>=22.19、Chrome、FFmpeg；[Apache-2.0](https://github.com/heygen-com/hyperframes/blob/main/LICENSE)。仓库main0.10.5未在npm查到，未虚构该版本安装成功 |
| [GSAP](https://github.com/greensock/GSAP) | HyperFrames技术验证中的可定位动画时间轴 | Probe使用HyperFrames附带的3.14.2，库文件不在本仓库；适用独立[Standard License](https://gsap.com/community/standard-license/)，含禁止用途条款，不能把它按Apache/MIT宣传；当前分镜编辑器未以GSAP实现无代码动画构建 |
| [PySceneDetect](https://github.com/Breakthrough/PySceneDetect) | 内容切点检测方案评估 | 当前未安装，未宣称视频视觉语义理解；合法本地切片用现有FFmpeg。当前Python>=3.10及OpenCV/numpy依赖，[BSD-3-Clause](https://github.com/Breakthrough/PySceneDetect/blob/main/LICENSE) |
| [FireRed-OpenStoryline](https://github.com/FireRedTeam/FireRed-OpenStoryline) | 节点编排、Style Skills、素材故事线结构 | 仅架构参考，未导入其ML环境、MCP或TTS；[Apache-2.0](https://github.com/FireRedTeam/FireRed-OpenStoryline/blob/main/LICENSE) |
| [OpenMontage](https://github.com/OpenMontageInc/OpenMontage) | Agent制作流程、分镜与渲染器边界 | 仅比较架构；[AGPL-3.0](https://github.com/OpenMontageInc/OpenMontage/blob/main/LICENSE)；没有复制、链接或将其代码纳入本项目 |

HyperFrames本机Probe曾自动缓存Google Fonts Inter；字体缓存、npm依赖、GSAP库及样片均不在公开源码中分发。默认路径继续复用上表的Pillow、FFmpeg及Noto字体，没有新增Python依赖或付费服务。关闭导演模块不要求安装HyperFrames。

## 外部服务与软件

- 豆包语音合成2.0：用户已开通的外部TTS服务，非开源组件，按账户和音色服务条款使用。Key不在本仓库。
- AutoClip Desktop：复用其本机环境/工具，不在本仓库重新分发程序或将本项目称为官方分支。
- Google Chrome：使用本机浏览器；不打包其二进制，也不把Chrome的分发许可与开源Chromium混为一谈。

软件许可证不等于新闻、X推文、图片、采访视频或人物音色的使用授权。素材仍需独立记录来源和使用依据；来源署名也不能替代该审核。
