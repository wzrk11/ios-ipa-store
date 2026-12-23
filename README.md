# My IPA Source

个人自用的 AltStore / LiveContainer 软件源。仓库内直接存放 IPA，`apps.json` 为源清单，GitHub Actions 每 6 小时自动检查上游开源项目的 Release 并同步新版本。

## 源地址

在 LiveContainer（或 SideStore / AltStore）中添加：

```
https://raw.githubusercontent.com/wzrk11/ios-ipa-store/main/apps.json
```

> 仓库需保持 **public**，否则客户端无法匿名拉取源与 IPA。

## 包含的应用

| 应用 | Bundle ID | 版本 | 上游仓库 | 说明 |
| --- | --- | --- | --- | --- |
| Erosion | `com.jbdotparty.Erosion` | 1.0.12 | [Kianuni/Erosion-CN](https://github.com/Kianuni/Erosion-CN) | iOS 系统自定义工具箱（中英双语防白苹果版，基于 jailbreakdotparty/Erosion） |
| Kazumi | `com.example.kazumi` | 2.5.1 | [Predidit/Kazumi](https://github.com/Predidit/Kazumi) | 开源番剧采集与在线播放器 |
| Facet | `com.huami.facet` | 0.2.6 | [huami1314/Facet](https://github.com/huami1314/Facet) | 钱包卡面 / 图标 / 状态栏自定义工具 |
| 轻书架 | `app.lightnovel.shelf` | 1.13.3 | [LightNovelShelf/Flutter](https://github.com/LightNovelShelf/Flutter) | 开源轻小说阅读器 |
| GestaltX | `com.huami.gestultx` | 1.2.4 | [huami1314/GestaltX](https://github.com/huami1314/GestaltX) | MobileGestalt 编辑工具 |
| iPadn | `app.local.iPadn` | 2.3.5 | [mengangs/ipadn](https://github.com/mengangs/ipadn) | App Store 应用包搜索、下载与安装 |

## 使用方法

1. 在 LiveContainer 的「源」页面添加上述源地址。
2. 进入源后选择应用安装；这些安装包多为**未签名 IPA**，LiveContainer / SideStore / AltStore 会自动处理签名，手动安装则需自行签名。
3. 上游发布新版本后，最多 6 小时源里就会出现更新，直接在客户端内更新即可。

也可以直接到 `ipas/` 目录下载对应 IPA 文件。

## 自动更新原理

- [`apps-config.json`](apps-config.json) 记录每个应用的上游仓库和资产匹配正则。
- [`scripts/build_source.py`](scripts/build_source.py) 查询上游 Release、下载匹配的 IPA、读取 IPA 的 `Info.plist` 并提取图标、生成 [`apps.json`](apps.json)。
- [`.github/workflows/update.yml`](.github/workflows/update.yml) 定时运行脚本并提交变更，同时内置心跳文件防止定时任务被 GitHub 停用。

## 如何添加新的 IPA

见 [AGENTS.md](AGENTS.md) —— 里面写清了配置格式、验证命令、注意事项，可以直接交给 AI 助手按步骤操作。

## 免责声明

- 本仓库仅收录各开源项目（或其官方维护分支）**官方发布**的安装包，版权归各自作者所有，遵循各自的开源许可证。
- 所有 IPA 均来自上游 Release，未做任何修改；使用未签名应用存在一定风险，请自行判断并承担。
- 本仓库与 Apple Inc. 无关。
