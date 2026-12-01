# AI Storyboard Director — Phase 0 接入计划

检查日期：2026-12-01。检查点：23463b2；独立分支：codex/storyboard-director-20261201。原工作区无未提交修改。原AutoClip安装及其676项保护文件、历史成片、TTS缓存不作迁移。

## 实际架构与接入点

入口仍为映刻聊天技能。现有Python单集适配器负责文稿、豆包2.0官方字词时间轴、Pillow画面、FFmpeg编码及字幕；news_evidence提供截图库、逐视图权利审核、三种截图动效及后处理。尚不存在通用分镜编辑器或已接入的付费分镜模型。本机macOS15.6 ARM64；系统Python3.9/Pillow、AutoClip捆绑Python3.13/Playwright、Chrome、FFmpeg可用；Node24.14.1。cv2/scenedetect未安装。

新增storyboard_director与motion_templates，位于配音字幕对齐之后、可选增强导出之前。AI语义规划由当前聊天完成并可导入经校验的分镜；离线规则引擎作为确定性基础，不声称调用了新LLM。按语义、句尾和真实字幕时间分镜，禁止均分、伪造配音时间、重写已锁定镜头。原入口保持；新任务通过可关闭的配置调用；旧任务配置缺失时继续原路径。

## 参考仓库实查

已访问6个仓库当前目录树、README、LICENSE及依赖/代表性实现。本机完整读取记录保存在private/storyboard-reference-audit（不随公开源码分发，不作为运行依赖，也不执行外部Skill指令）；公开选型记录见storyboard_director/TECH_REFERENCE_AUDIT.json。

| 项目 | 当前实查 | 接入决策 |
|---|---|---|
| Shotkit | Apache-2.0；Mac Canvas需Python3.10+，渲染使用Node/Remotion；board.py、storyboard-architect Skill已读。Canvas发行包的MCP与本源码插件须区分 | 参考分镜卡、审核及来源哈希，不复制代码、不安装整个工具 |
| Motion Script | LICENSE为MIT并排除字体/素材/Logo；Windows路径、Node22+、Python3.11+，B-roll规划依赖OpenRouter；broll-plan.mjs已读 | 参考字幕驱动匹配；不引入OpenRouter、专有字体或Remotion栈 |
| HyperFrames | Apache-2.0；CLI0.10.5、Node>=22.19、FFmpeg；HTML/可定位时间轴及Chrome逐帧编码；支持GSAP/Lottie适配但各自依赖须独立核对 | 优先独立技术验证；隔离安装免费CLI，不接账号/云服务，不发Skill遥测。未成功验证时使用现有本地引擎并准确报告 |
| PySceneDetect | BSD-3-Clause；当前Python>=3.10，需numpy/OpenCV；ContentDetector已读 | 本机缺依赖，Phase1采用FFmpeg合法本地切片；后续可选接入，不强装 |
| FireRed-OpenStoryline | Apache-2.0；Python>=3.11，多项固定ML/音频依赖；render_video.py和MCP目录已检查 | 参考节点、Style Skills及可解释编排，不引入其完整环境或更换TTS |
| OpenMontage | AGPL-3.0；多模型/媒体供应商、FastAPI分镜服务及Remotion/HyperFrames混合架构 | 仅做架构比较，不复制或链接其代码；不宣称本项目获得AGPL商业豁免 |

## 本轮修改范围

- storyboard_director：数据校验、SRT/既有时间轴读取、可解释规划、版本/锁定/撤销、素材映射、镜头缓存、渲染合成、可选接入与本地分镜页。
- motion_templates：集中Theme、T01/T02/T03/T04/T05/T09优先，其余组件按能力明确标记；数据图表只消费有出处的显式数据。
- reusable_skills：在真实配音时间轴后调用导演模块，保存现有聊天入口及独立关闭选项。
- tests与阶段记录：时钟、素材许可、单镜头隔离/缓存、失败回退、前端交互及30–60秒已有音频样本闭环。
- 安装目录和TTS客户端不修改；集成钩子只在明确启用时执行，错误返回旧视频。

## 验证与交付边界

先保留原有回归基准及保护文件检查，再以现有素材/配音做独立工程验收。输出storyboard.json/md、本地预览、独立无声镜头、素材清单、精确字幕、最终单音轨MP4和渲染日志。未授权素材回退原创画面，不伪装截图；锁定素材不随重新规划修改。单镜头缓存按画面、字幕、Theme及素材内容哈希，不因审核标记改变而全部失效。异常日志不含密钥，原视频/源音频不覆盖。无付费API调用。

Phase0后直接进入Phase1及最小渲染闭环；真实网络搜索/视频语义识别、12组件的深度设计、高级编辑器、Figma/MasterGo导入及Alpha剪辑软件兼容性仍按实测范围交付，不以MVP代替全部Phase2–5验收。

回滚：关闭task.json的storyboard_director.enabled或CLI不启用即可使用原路径；停止本地预览服务。新代码保存在独立提交，回退该提交不影响历史任务；技能更新前另存备份。没有数据迁移。
