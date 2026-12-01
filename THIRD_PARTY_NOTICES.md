# 第三方说明

实际依赖及参考项目、作者归属、源码和许可链接集中列在 [OPEN_SOURCE.md](OPEN_SOURCE.md)。

- 本仓库调用本地安装的Playwright、Pillow和FFmpeg，不捆绑其包或可执行程序。
- 截图、缓存、声音、浏览器登录态、字体二进制及AutoClip Desktop程序不随源码上传。
- Noto字体相关许可文本保留在 [assets/NotoSansSC-OFL.txt](assets/NotoSansSC-OFL.txt)。使用其他字体时需自行保留相应许可。
- x-shot、Motion Skill、Remotion及新闻截图动画案例用于设计/文档参考；本次没有把其中的脚本、研究作品或第三方素材复制成运行时组件。
- 新闻截图、推文和视频内容不因相关采集软件采用开放许可而被重新授权。

公开仓库中的原创代码尚未指定统一对外开源许可。第三方保持各自许可和版权；本说明不扩大任何第三方授予的权利。

## 分镜导演升级补充

新增`storyboard_director`与`motion_templates`为独立实现。Shotkit、Motion Script、PySceneDetect、FireRed-OpenStoryline及OpenMontage只用于技术比较，未将其源码纳入组件。

HyperFrames0.10.4为隔离、可选的外部CLI，适用Apache-2.0；其附带的GSAP、字体、浏览器与媒体各有自己的许可。本仓库不打包这些库、二进制、字体或生成样片；GSAP Standard License不等同于MIT/Apache，不能据此推断任意可视化构建器用途都已获准。详细对应关系及官方许可链接见[OPEN_SOURCE.md](OPEN_SOURCE.md)。
