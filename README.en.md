# Bili Watch for ChatGPT

[中文](README.md) · [Download v0.1.2](https://github.com/ubcs123-cmd/bili-watch/releases/download/v0.1.2/bili-watch-0.1.2.zip)

Paste a public Bilibili link and discuss the video with Astra in the same chat. Ask what was on screen, what someone said or how the audio matched a scene. The plugin retrieves and muxes the selected part in ChatGPT's cloud environment. The native video tool receives the full MP4 and samples frames and sound as needed. Follow-ups reuse the video reference while it remains valid.

No personal server, manual video upload, third-party model API, cloud drive or Bilibili login is required. ChatGPT usage limits apply.

## Install and choose a chat

Download **bili-watch-0.1.2.zip** from [Release assets](https://github.com/ubcs123-cmd/bili-watch/releases/latest). GitHub's automatic source archives are for developers. In [ChatGPT Plugins](https://chatgpt.com/plugins) on the web, add a plugin, upload the ZIP, create and connect it. Your account must permit personal plugins.

- **Web and iPhone** worked with a new Astra conversation.
- **Mac desktop** worked after starting in Instant, sending a message and switching to Astra in that chat. Starting directly in Astra ran locally on macOS in testing, which the Linux binary cannot support.
- **Instant alone** lacked required tools. Windows desktop and Android remain untested.

These observations can change. Check for Linux x86_64, shell access, Python 3, FFmpeg, FFprobe, Bilibili network access and native Video Understanding. Try Astra on the web if you see NEED_LINUX_X64. Astra Light worked in testing.

Send a video URL or BV ID. Try asking “At 01:02, what is on screen and what is the speaker saying?” Mention bili-watch if needed. P1 is the default. Keep `?p=2` to select another part. Two P1 videos passed end-to-end checks. Other parts and b23.tv short links have only been tested with mocks.

## Upgrading from 0.1.1

Open the existing plugin editor and choose More → Upload new version. Select the install ZIP above. If an older chat errors as soon as thinking starts, try a new Astra chat on the web. This worked in testing. The cause of the error is unconfirmed.

## Limits and privacy

Only use public material you may access and share with ChatGPT. Respect platform terms and copyright. No access controls are bypassed. Guest quality varies. One part per request, up to 512,000,000 bytes after muxing. Download timeout is eight minutes and decode validation allows five minutes.

Requests go to Bilibili and the full video goes to ChatGPT's native video tool. When a reference expires, the script checks the retained MP4 before downloading. One validated BV and part is kept per OS user in the execution environment, potentially shared across conversations. Replacement briefly needs room for both files. Download, validation or commit failure leaves the previous file intact. Ask to clear the cache or run `python3 scripts/watch.py --clean`. Environment recycling may require a fresh download. A new cloud chat successfully loaded v0.1.2 and applied the retention policy. Recovery from failed replacements was tested offline. Interruptions can leave files behind. There is no scheduled cleanup. Cleanup does not remove chat history or copies already received by ChatGPT.

## Build

Run `python3 build.py` in the repository root to fetch and verify the binary, assemble the plugin and build a ZIP. Run `python3 -B test-bili-watch.py` for offline tests. Archive timestamps and compression may differ.

[MIT](LICENSE). The install package bundles [BBDownNext v2.3.4](https://github.com/KaiHuaDou/BBDownNext/releases/tag/v2.3.4) under its [own MIT license](LICENSE-BBDownNext). FFmpeg and FFprobe are provided by the host. Independent project, unaffiliated with OpenAI or Bilibili.
