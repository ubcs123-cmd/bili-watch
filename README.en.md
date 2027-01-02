# Bili Watch for ChatGPT

[中文](README.md) · [Download v0.1.4](https://github.com/ubcs123-cmd/bili-watch/releases/download/v0.1.4/bili-watch-0.1.4.zip)

Paste a public Bilibili link and discuss the video with Astra in the same chat. Ask what was on screen, what someone said or how the audio matched a scene. The plugin retrieves and muxes the selected part in ChatGPT's cloud environment. The native video tool receives the full MP4 and samples frames and sound as needed. Follow-ups reuse the video reference while it remains valid.

No personal server, manual video upload, third-party model API, cloud drive or Bilibili login is required. ChatGPT usage limits apply.

## Install and choose a chat

Download **bili-watch-0.1.4.zip** from [Release assets](https://github.com/ubcs123-cmd/bili-watch/releases/latest). GitHub's automatic source archives are for developers. In [ChatGPT Plugins](https://chatgpt.com/plugins) on the web, add a plugin, upload the ZIP, create and connect it. Your account must permit personal plugins.

- **Web and iPhone** worked with a new Astra conversation.
- **Mac desktop** worked after starting in Instant, sending a message and switching to Astra in that chat. Starting directly in Astra ran locally on macOS in testing, which the Linux binary cannot support.
- **Instant alone** lacked required tools. Windows desktop and Android remain untested.

These observations can change. Check for Linux x86_64, shell access, Python 3, FFmpeg, FFprobe, Bilibili network access and native Video Understanding. Try Astra on the web if you see NEED_LINUX_X64. Astra Light worked in testing.

Send a video URL or BV ID. Try asking “At 01:02, what is on screen and what is the speaker saying?” Mention bili-watch if needed. P1 is the default. Keep `?p=2` to select another part. Two P1 videos passed end-to-end checks. Other parts and b23.tv short links have only been tested with mocks.

## Upgrading

Open the existing plugin editor and choose More → Upload new version. Select the install ZIP above. If an older chat errors as soon as thinking starts, try a new Astra chat on the web. This worked in testing. The cause of the error is unconfirmed.

## 0.1.4 · Fix for mismatched workspaces

In some cloud chats, a stale environment variable pointed to a different workspace and v0.1.3 stopped with `WORKSPACE_MISMATCH` before downloading. Bili Watch now identifies the scratch workspace from the actual working directory alone. Existing valid caches in that workspace need no migration.

- Video viewing was verified with v0.1.4 on ChatGPT web. Offline tests covered conflicting workspace hints, existing cache reuse and isolated cleanup. Reuse after a cloud rebuild depends on the file surviving and passing validation.
- The package includes a new white-haired dragon mascot icon for the plugin list and chat composer.

## Workspace cache and disk space

When the native reference expires, Bili Watch checks the BV, part, size and SHA-256 of the retained MP4 before downloading again. A valid hit works even below the download threshold.

- Each supported cloud workspace keeps one validated video in `.bili-watch/cache/`. Chats sharing a workspace share that slot. A download temporarily requires room for both files. The previous video remains until the new file passes validation and the index switches successfully.
- Retention across environment changes is possible but not guaranteed. There is no timer or account-wide cap. If a workspace cannot be identified or written to, a random temporary handle allows reuse and cleanup while the chat retains it. Temporary files may disappear when execution environments change. The plugin leaves the legacy shared temporary cache untouched.
- Below 3 GiB free, successful responses include a low-space warning. Below 1.5 GiB, new downloads pause. The script can also stop a download if free space drops below 64 MiB or a disk-full or quota error is detected. Reported space belongs to the filesystem and may differ from account quotas.
- **To free workspace space**, return to older chats where you watched videos and ask Bili Watch to clear the cache in each workspace you no longer need. The current chat cannot clear other workspaces. Check other cloud files if needed. Temporary mode uses a separate disk. Cleanup does not delete chats or copies already received by ChatGPT. Interrupted tasks may leave files behind.

## Limits and privacy

Only use public material you may access and share with ChatGPT. Respect platform terms and copyright. No access controls are bypassed. Guest quality varies. One part per request, up to 512,000,000 bytes after muxing. Download timeout is eight minutes and decode validation allows five minutes.

Requests go to Bilibili and the full video goes to ChatGPT's native video tool. A new cloud chat successfully loaded v0.1.2. In one v0.1.3 cloud test, the video file survived an environment rebuild in the original workspace. Reuse after a rebuild has not been independently verified. Retention time is not guaranteed. Workspace selection, disk thresholds and replacement failures were tested offline.

## Build

Run `python3 build.py` in the repository root to fetch and verify the binary, assemble the plugin and build a ZIP. Run `python3 -B test-bili-watch.py` for offline tests. Archive timestamps and compression may differ.

[MIT](LICENSE). The install package bundles [BBDownNext v2.3.4](https://github.com/KaiHuaDou/BBDownNext/releases/tag/v2.3.4) under its [own MIT license](LICENSE-BBDownNext). FFmpeg and FFprobe are provided by the host. Independent project, unaffiliated with OpenAI or Bilibili.
