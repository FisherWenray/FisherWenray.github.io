# 抖音视频同步

视频列表使用 `douyin-open-cli video list` 读取已授权账号本人的作品。2026-12-16 实测自动续期成功，返回 9 条作品，包含标题、发布时间、封面和作品 ID；没有返回时长或可直接播放的视频文件地址。

运行：`python3 -B scripts/sync_douyin.py`

脚本分页查询，将作品 ID 保存为字符串，按发布时间倒序生成 `videos.json` 和 `js/videos-data.js`。封面保存到 `images/video-covers/douyin-*.jpg`，避免签名链接过期。查询或封面下载失败时不替换视频列表。成功查询后以当前作品列表为准。

`video.html` 展示完整视频目录，`content.html` 在发布时用同一份目录生成最新三条视频卡片，本地预览时由脚本读取同一份数据。点击封面在新标签页打开对应平台的作品。没有把第三方播放器接口或临时视频地址当作已验证的站内播放能力。

GitHub Actions 的 `Sync Douyin videos` 工作流每 6 小时运行一次（UTC 00:23、06:23、12:23、18:23，即北京时间 08:23、14:23、20:23、次日 02:23；GitHub 调度可能延迟）。不再依赖 Mac、Codex 或 Chrome 常开，本机重复任务已暂停。

独立授权凭证使用 GPG AES256 加密，密文保存于 `.github/state/douyin-auth.tar.gpg`，随机解密密钥保存在仓库 Secret `DOUYIN_STATE_PASSPHRASE`。明文只在 GitHub runner 临时目录中使用，任务结束清理；发布网站时排除 `.github` 和 `work`。禁止把明文授权、密钥或包含授权的原始 CLI 响应写入日志、缓存、artifact 或仓库。

工作流使用官方 Linux amd64 CLI 1.0.12，并校验官方 SHA256 清单和固定摘要。CLI 自动续期后重新加密保存授权状态，以便下次运行复用；即使后续查询失败，也保存可能已轮换的凭证。查询失败不会部署新的空列表，Actions 会报告失败。

2026-12-16 云端验证：主动将访问令牌有效期标记为过期后，CLI 自动续期并成功同步 9 条作品，随后网站部署成功。用户撤回授权、授权本身到期或平台策略变化时，仍可能需要重新扫码。可在 GitHub Actions 手动运行工作流；`verify_refresh=true` 用于验证自动续期。


B 站目录中的历史条目默认仅用于原有页面。

抖音接口缺漏的作品可以在 `bilibili-videos.json` 中登记 B 站版本，并设置 `includeInVideoGallery: true`。网站发布时合并这些补充条目，保留抖音同步源文件。已核实同一作品的抖音 ID 时，可填写 `douyinId`；抖音接口恢复返回该作品后，视频页和内容页会保留抖音版本，避免重复。
