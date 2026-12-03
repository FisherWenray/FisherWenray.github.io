# 公众号长文章 → 网站增量同步

只同步公众号发表记录“文章”分类中的已发表、已群发长文。贴图、图片笔记、播客、视频、草稿、已删除内容均不导入。已在网站的文章跳过；不覆盖旧正文，不跟随公众号删除网站文章。

## 使用

需要 OpenCLI、已连接 Browser Bridge 的 Chrome 和公众号后台登录。Python 依赖见 `scripts/requirements-wechat-sync.txt`。profile 从 `opencli profile list` 获取，不假定永久有效。

```bash
python3 scripts/sync_wechat_articles.py \
  --collect --account '文鳐夜飞' --profile '<已连接的profile>' \
  --source /tmp/wechat-long-articles.json \
  --report /tmp/wechat-sync-preview.json
```

默认只预览；增加 `--apply` 才导入本地网站。可先用隔离副本，通过 `--repo` 指定目标。清单与报告应放任务输出目录或临时目录，不要放到公开网站。

导入后生成并验证页面：

```bash
node scripts/generate-seo-articles.js
node scripts/tests/test_article_surfaces.js
python3 scripts/tests/test_sync_wechat.py
node scripts/audit-seo.js
```

检查改动后仅提交同步相关文件，并通过现有 GitHub Pages 发布通道推送。脚本不自动执行 Git 操作，也不在公众号发布或保存草稿。推送后检查部署状态和线上文章页面；本地完成与上线完成分开记录。

## 去重与恢复

原文链接优先用于去重；标题相同跳过。旧文改名时，结合发布日期与明确的系列编号或标题前缀匹配。新文章使用稳定 URL 的哈希作为 ID，正文图和封面保存到本地，不依赖微信防盗链图片。

每篇文章保存正文前检查文本保留、配图完整和发布日期。音视频等无法完整导入时报告失败，留待核对。完整分页清单核验通过才开始导入；无法确定账号或分类时停止。文章已删除不会被新导入，也不会触发本站删除。

每次说“同步公众号文章”时运行，不设置定时任务。

## 仅刷新旧封面

用户明确要求校正已有文章封面时，在同一命令增加 `--refresh-covers --apply`。此模式只处理已匹配的本站文章，更新封面路径与真实尺寸，并移除旧的响应式缩略图引用；不新增文章、不修改正文。相同图片跳过。

文章卡片按横版比例显示并使用 `object-fit: contain`，保留封面两侧的标题与人物，避免固定高度配合裁切导致缺字。

## 跨页面展示一致性

生成器同时更新文章列表、首页静态兜底、内容页最新三篇文章，以及文章/内容页的社交预览。不要再在推荐区手工维护单独的旧文章数据。卡片标题沿用当前主题主色，并以实际 computed color 检查，避免旧深色规则将浅色卡片标题改成白色。

用户明确要求清理的旧封面，必须先确认所有 HTML、srcset、元数据和 Markdown frontmatter 引用已替换，再仅删除这些未引用资产；保留文章正文及 Git 历史。
