# Bili Watch · 在 ChatGPT 里看 B 站

[English](README.en.md) · [下载安装包 v0.1.1](https://github.com/ubcs123-cmd/bili-watch/releases/download/v0.1.1/bili-watch-0.1.1.zip)

**发一条 B 站公开视频链接，让 Astra 在当前对话里看画面、听同期声音，再和你讨论。** 可以只发链接，也可以指定分 P、时间段，或追问某个镜头。

- **少一步搬运**。插件在 ChatGPT 云端获取视频并合并音画，无需自己下载、上传或保持电脑开机。
- **保留原片信息**。将所选分 P 的完整 MP4 交给原生视频工具，能结合画面、语气和环境声回答。模型按任务抽样，并非逐帧观看。清晰度取决于游客可获取的流。
- **直接在原对话追问**。优先复用同一视频引用，失效时可能重新下载。
- **无需自建服务器、第三方模型 API、网盘或 B 站 Cookie**。使用 ChatGPT 自身的工具和额度。

## 先选对会话

| 入口 | 推荐方式 | 测试情况 |
| --- | --- | --- |
| 网页端 | 直接用 Astra 新建会话 | 通过 |
| iPhone | 直接用 Astra 新建会话 | 通过 |
| Mac 桌面端 | 用即时模式新建会话，先发一条普通消息，再在同一会话切换至 Astra | 通过 |
| Mac 直接用 Astra 新建 | 测试时进入本地 macOS，建议改用网页端或上一行的方法 | 本地不兼容 |
| 一直使用即时模式（Sol） | 切换到 Astra，实测轻度即可 | 测试中缺少执行工具 |
| Windows 桌面端、Android | 尚未单独验证 | 未知 |

这些是测试时的观察。创建会话时的档位可能影响执行地点，切换模型后可能保留原环境。平台未必始终这样分配。能识别插件名称也不代表能运行它。

**必要条件**为 Linux x86_64 云端、Shell、Python 3、FFmpeg、FFprobe、可访问 B 站的网络和原生 Video Understanding。插件只内置 Linux x64 下载器。账号权限和客户端版本可能影响可用性。

## 安装和使用

1. 在 [Releases](https://github.com/ubcs123-cmd/bili-watch/releases/latest) 的 Assets 下载 **bili-watch-0.1.1.zip**。GitHub 自动生成的 Source code 压缩包不能直接安装。
2. 在 ChatGPT 网页端打开[插件](https://chatgpt.com/plugins)，选择添加插件、上传插件压缩包，按提示创建并连接。请先确认账号允许上传个人插件。
3. 按上表选择会话，粘贴 HTTPS 视频链接、b23.tv 短链或 BV 号。默认 P1，链接可保留 `?p=2`。首次使用建议用完整链接。

例如，先发送 `https://www.bilibili.com/video/BV1uJ411k7wy/?p=1`，随后追问「01:02 时屏幕上写了什么？讲师同时在说什么？」。若未自动触发，可明确说「请用 bili-watch 看这个视频」。

## 限制、隐私与故障排查

- 仅用于你有权访问及交给 ChatGPT 处理的公开视频。遵守平台条款和版权要求。无需提供登录凭据，不支持绕过登录、地区、付费或其他访问限制。
- 视频请求会发往 B 站。完整 MP4 会交给 ChatGPT 原生视频工具。下载或校验失败时脚本清理任务目录，阅览结束后由模型调用清理命令。强制中断可能残留文件，无定时清理。清理不删除聊天记录或平台已接收的副本。
- 单次处理一个分 P，合并后上限 512,000,000 字节。下载限时 8 分钟，解码校验限时 5 分钟。平台可能另有限制。短链解析失败请改发 BV 号。长视频可能因体积或耗时失败。
- 遇到 NEED_LINUX_X64 或缺少工具，可询问「请实际检查当前执行环境的操作系统、CPU 架构、Shell、FFmpeg、FFprobe 和原生视频工具是否可用」。本地环境请改用网页端 Astra。下载失败请核对游客访问权限和分 P。
- 已实测两个 P1 视频的画面、声音和临时清理。短链和非首集只通过模拟测试。使用可能消耗 ChatGPT 额度，具体以账号显示为准。

## 源码与许可

根目录以平铺方式提供插件源码。执行 `python3 build.py` 获取并校验 [BBDownNext v2.3.4](https://github.com/KaiHuaDou/BBDownNext/releases/tag/v2.3.4)，还原目录并打包，再执行 `python3 -B test-bili-watch.py` 做离线测试。重打包的时间戳和压缩结果可能不同。

项目代码采用 [MIT](LICENSE)。发行包附带原版 BBDownNext Linux x64 及[上游 MIT 许可](LICENSE-BBDownNext)。FFmpeg 和 FFprobe 由运行环境提供。独立社区项目，与 OpenAI、哔哩哔哩无隶属关系。
