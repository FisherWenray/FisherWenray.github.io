# Repository Guidelines

## Auto Commit & Push
- After completing and verifying requested changes in this repository, automatically commit and push them to the remote repository without waiting for an extra confirmation.
- Stage only the files modified or created for the current task (never blindly `git add -A` when unrelated dirty/untracked files exist).
- Write a clear, concise commit message summarizing the changes, then run `git push`.
- Skip auto-commit/push only if the user explicitly asks not to commit or push, or if the task made no repository changes.

## Homepage Content Sources
- When publishing or updating a book or original song, update `books.json` or `music.json` as part of the same change, with its real date, working URL and matching cover. Do not hardcode a new homepage card.
- Homepage cards automatically read the catalogs through `js/home-content.js`. Articles use `articles.json`, videos merge `videos.json` and `bilibili-videos.json`, and podcasts use Apple Podcasts. See `docs/home-content.md` for the source contract and checks.
- Keep WeChat synchronization user-request-only; homepage refresh does not authorize a new scheduled synchronization task.
