# AGENTS.md · 工作指南（给后续维护的 AI / 开发者）

本仓库是一个 **AltStore / LiveContainer 格式的软件源**：仓库里直接存放 IPA，`apps.json` 是源清单，GitHub Actions 每 6 小时检查一次上游仓库并自动同步新版本。

> 下次你想让 AI 帮忙“再加一个 IPA 进来”时，直接把本文件丢给它，并说清楚“要加的 App 名称 + GitHub 仓库（或 IPA 文件）”。

## 1. 仓库结构

```
.
├── AGENTS.md              # 本文件：维护规范
├── README.md              # 给使用者看的说明（含源地址）
├── apps-config.json       # 唯一需要改的配置：每个 App 的元数据与上游匹配规则
├── apps.json              # 脚本生成的 AltStore 源清单（不要手改）
├── ipas/                  # 实际 IPA 文件，命名为 <slug>-<版本>.ipa（手动包除外）
├── icons/                 # 从 IPA 提取的应用图标 <slug>.png（脚本生成）
├── scripts/build_source.py# 构建脚本：查上游 → 下载 IPA → 解析 Info.plist → 写 apps.json
└── .github/workflows/update.yml  # 每 6 小时自动同步 + 心跳保活
```

## 2. 新增一个 IPA（两种情形）

### 情形 A：有公开 GitHub Releases 的开源项目（推荐）

1. 确认上游仓库最新 Release 里确实有 `.ipa` 资产，并复制资产文件名（注意区分 `unsigned` / `lite` / `tipa` 等后缀）。
2. 在 `apps-config.json` 数组里追加一项：

```json
{
  "slug": "myapp",
  "name": "MyApp",
  "developerName": "作者名",
  "subtitle": "一句话简介",
  "localizedDescription": "详细介绍（会显示在源里）",
  "category": "utilities",
  "tintColor": "#3B6FE0",
  "repo": "owner/repo",
  "assetPattern": "^MyApp_.*\\.ipa$"
}
```

字段说明：
- `slug`：英文短名，小写加连字符，决定 `ipas/myapp-版本.ipa` 与 `icons/myapp.png` 的文件名，**不要和已有项重复**。
- `assetPattern`：正则，用于在上游 Release 的资产列表中精确匹配目标 IPA。**必须写精确**，否则多资产 Release 会选错文件。排除项可用负向前瞻，例如 `^iPadn-[0-9.]+-unsigned\\.ipa$`。
- `category`：AltStore 分类，如 `utilities` / `entertainment` / `books` / `games` / `social`。
- 不需要写版本号、bundle id、大小，脚本会从 IPA 的 `Info.plist` 自动读取。

3. 本地验证（需要能访问 GitHub API；未认证每小时 60 次，通常够用）：

```bash
GITHUB_TOKEN=<可选，有则配额更高> python scripts/build_source.py --repo <owner>/<repo>
```

4. 检查输出：`ipas/` 出现 `<slug>-<版本>.ipa`，`icons/<slug>.png` 生成，`apps.json` 多了一项。提交并推送即可，之后 Actions 会自动跟踪该上游。

### 情形 B：没有 GitHub 上游（比如闭源 App、自己提取的 IPA）

1. 把 IPA 放到 `ipas/` 下，文件名自定义（建议 `<slug>-<版本>.ipa`，不含空格）。
2. 在 `apps-config.json` 追加一项，**不写 `repo`，改写 `file`**：

```json
{
  "slug": "myapp",
  "name": "MyApp",
  "developerName": "开发者",
  "subtitle": "一句话简介",
  "localizedDescription": "详细介绍",
  "category": "utilities",
  "tintColor": "#3B6FE0",
  "file": "ipas/myapp-1.0.ipa",
  "releaseDate": "2026-12-23T00:00:00Z"
}
```

脚本会直接读取该文件的 `Info.plist` 得到 bundle id / 版本 / 最低系统版本并提取图标，不会联网更新。升级时替换 IPA 文件并同步改 `file` 和 `releaseDate` 即可。

> ⚠️ 合规提醒：只把**开源项目官方发布的 IPA**或**你有权分发的安装包**放进公开仓库。闭源第三方 / 破解 / 含版权内容的 App 不要提交到公开仓库；如确有需要，放私人仓库或本地自用。

## 3. 构建脚本做了什么（排障必读）

- 调用 `GET /repos/{repo}/releases?per_page=20`，取**最新非 draft、非 prerelease** 的 Release。
- 用 `assetPattern` 匹配资产；下载到 `ipas/`，按 `asset.size` 校验大小，不一致自动重下。
- 解压 IPA 读取 `Payload/*.app/Info.plist`：`CFBundleIdentifier`、`CFBundleShortVersionString`、`MinimumOSVersion`；并复制 `AppIcon*` PNG 到 `icons/`。
- 生成 `apps.json`：`downloadURL` 指向 `https://raw.githubusercontent.com/<repo>/main/ipas/<文件>`，所以**仓库必须为 public**，源才能被 LiveContainer 拉取。
- 清理同 `slug` 的旧版 IPA，避免仓库膨胀。单文件需 < 100 MB（GitHub 限制）。
- 输出中的 `bundleIdentifier 不一致` 警告一般不用处理，以 IPA 实际值为准（例如 GestaltX 官方包的 bundle id 就是 `com.huami.gestultx`）。

## 4. 自动更新与保活

- `.github/workflows/update.yml`：`cron: 0 */6 * * *` + `workflow_dispatch` + 配置变更时 push 触发。
- 提交时用 `git add apps.json ipas icons`，不要 `git add -A`，避免把临时文件带进去。
- GitHub 会在一段时间无提交后停用定时任务；工作流里的 keepalive 步骤在 `.last-checked` 超过 25 天未更新时提交一次心跳，不要删除 `.last-checked` 机制。
- Actions 自带 `GITHUB_TOKEN`（5000 次/小时），无需额外配置 Secret。

## 5. 改动检查清单

- [ ] `apps-config.json` 是合法 JSON（`python -m json.tool apps-config.json`）。
- [ ] 已运行 `scripts/build_source.py --repo <owner>/<repo>` 且无报错。
- [ ] `apps.json` 中新增项 `bundleIdentifier`、`version`、`size`、`downloadURL` 均正确。
- [ ] `ipas/` 没有多余或同 `slug` 的旧版本文件；单文件 < 100 MB。
- [ ] 没有把凭据、临时文件、`.part` 文件提交进仓库。
- [ ] 已 `git commit` 并 `git push`（或说明未推送原因）。
