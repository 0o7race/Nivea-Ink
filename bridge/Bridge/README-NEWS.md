# Bridge 0.1.10 · M8.5-02 NEWS 可靠性

## 配置与部署

从 M8.5-01 升级时沿用现有 `news.json` 和 `news-cache.json`。计划切换前先保留旧安装目录及这两个文件的副本。M8.5-02 在采集时自动补齐能验证的旧 Nature 日期，现有配置无需再执行来源迁移。回退时停止候选服务，从 M8.5-01 原目录恢复启动，并按需恢复切换前的 NEWS 文件。M8.5-01 可以读取新版缓存的原有条目字段。

将候选包解压到独立目录，用现有 Windows 用户运行 `setup.bat`。NEWS 配置与原 `settings.json` 同目录，默认为 `%LOCALAPPDATA%\NiveaInk\Bridge`。确认切换时，先从原目录正常停止前台实例 `Start-NiveaBridge.cmd -Stop`，或以 `Uninstall-Background.cmd` 停止并卸载旧后台任务，然后从新目录运行迁移命令。

```powershell
.\.venv\Scripts\python.exe -B .\migrate_news.py --config "$env:LOCALAPPDATA\NiveaInk\Bridge\news.json"
```

迁移会先在同级 `news-m85-backup-*` 目录保存原配置与现有 `news-cache.json`，再原子替换配置。保留既有刷新间隔和条数上限，Feed 清单换成下表。旧自定义 Feed 留在备份中，可按需添加回新配置。现有缓存保留，由服务按 Feed ID 和 URL 复用。首次配置可以直接复制 `news.example.json`。移除 `news.json` 或禁用全部来源可停用 NEWS。直接运行 Python 支持 `--news-config <文件>`，配置约每 15 秒检查一次。

从候选目录运行 `Start-NiveaBridge.cmd -CheckOnly`，预检通过后按原前台方式启动，或运行 `Install-Background.cmd` 和 `Manage-NiveaBridge.cmd Start`。候选仍报告 `0.1.10`，用 ZIP 名与校验值区分修订。

回退时先停止候选服务，将当前 NEWS 配置与缓存移到单独位置，再从迁移备份恢复原 `news.json` 和 `news-cache.json`。原先缺失的文件可继续留空。最后从原 Bridge 目录恢复前台或后台启动。M8.4 解析器依赖旧配置字段，回退时应先恢复配置。原配对材料、天气与日历配置沿用。

## 默认源及选稿规则

| 出版方 | 语言 | 分类 | Feed |
| --- | --- | --- | --- |
| BBC World | en | World | [RSS](https://feeds.bbci.co.uk/news/world/rss.xml) |
| BBC 中文 | zh-CN | World | [RSS](https://feeds.bbci.co.uk/zhongwen/simp/rss.xml) |
| BBC Technology | en | Technology | [RSS](https://feeds.bbci.co.uk/news/technology/rss.xml) |
| The Guardian World | en | World | [RSS](https://www.theguardian.com/world/rss) |
| Associated Press | en | World | [Flipboard RSS](https://flipboard.com/@associatedpress/top-stories-u7govdf1z.rss) |
| Nature | en | Science | [RSS/RDF](https://www.nature.com/nature.rss) |

默认设 `balancePublishers: true`。三个 BBC Feed 共用 `publisher: bbc`，以实际输出条数的 40% 作为每家出版方上限。候选选稿优先保留可用的国际要闻，并为科技和科学保留空间。排序尽量按新旧，在发布列表中交错出版方。供稿不足时缩短列表，只有一或两家有稿时无法满足 40% 上限，返回空列表。既有定制配置若无该选项，继续按原排序方式工作。自定义 Feed 可设 `enabled: false`，同一出版方的多个 Feed 可共用 `publisher`。

## 拉取与缓存

默认每 45 分钟刷新，配置范围 30–1440 分钟，失败源在下一轮重试。最多启用 12 源，逐源独立处理。使用 Windows 现有 TLS 和代理配置。连接及单次读取超时为 6 秒，读取循环使用 18 秒截止，响应上限 8 MiB。若服务器提供 ETag 或 Last-Modified，后续使用条件请求。有对应本地表示的 304 更新验证时间，保留内容更新时间。HTTP 200 若返回 HTML `Client Challenge`，该源标为 `client_challenge` 并继续使用原缓存。其他来源继续正常处理。

解析 RSS 2.0、RSS/RDF 和常见 Atom 字段。标题最多 160 字符，摘要最多 180 字符。缺标题或有效原文链接的条目跳过。Nature 的结构化出版日期优先参与排序，只有日期时 `publishedAt` 仍为 `null`。Nature 官方 Feed 及其旧缓存缺少日期时，仅在摘要开头匹配 `Published online: DD Month YYYY` 或带 `Nature, ` 前缀且为合法公历日期时补内部排序字段。此操作保留文章 ID、URL、原摘要和内容时间。完全缺少有效日期或时间的条目后排。

优先用源内 GUID 或 Atom ID 生成 ID，跨源用规范化原文链接去重。BBC 的两个主域名及其 RSS 跟踪参数共享链接身份；保留文章的有效查询参数。相同语言下，完全一致的标题和足够长的摘要也可合并转载。响应上限仍为 32 KiB，容量裁切后会重新计算出版方上限。

每源保存最近一次有效结果，网络和格式错误沿用该源最近缓存。缓存文件 `news-cache.json` 与配置同级，以同目录临时文件原子替换。路径或 Feed 标识发生变化时隔离原源记录。最终发布样本保留真实标题、出版方、日期及链接，摘要字段留空以避免分发出版方摘要。运行接口输出正常的清理后短摘要。

## H716 M8.3-02 接入

使用现有 Bearer 会话请求 `GET /api/v1/news/rss`。HTTP 200 返回独立的 `type: news.rss`、`schemaVersion: 1` 与业务状态。401 表示鉴权失败。响应上限 32 KiB，并用 `truncated` 标记容量裁切。接口字段采用 Bridge 既有驼峰惯例。

| 字段 | 语义 |
| --- | --- |
| state | unconfigured 未配置；pending 首次或配置变更时正在拉取；ready 已更新；unchanged 正常但内容无变化；empty 成功且无条目；partial_failure 部分源失败；failed 全部失败；config_error 配置错误 |
| `lastAttemptAt` | 最近一次已记录的抓取开始时间，包含失败。UTC，可空。 |
| `lastValidatedAt` | 最近一次有效的 HTTP 200 Feed 或有对应缓存的 HTTP 304。失败时保留原值。UTC，可空。 |
| `checkedAt` / `updatedAt` | 保留旧字段，分别为本轮检查完成时间和内容最近变化时间。UTC，可空。 |
| `freshness` / `staleAfterSeconds` | 响应时计算新鲜度，由成功验证的时间、失败状态和缓存共同决定。过期阈值为配置刷新周期的两倍，默认 90 分钟。 |
| usingCache / cacheWriteFailed | 当前是否在沿用缓存，以及上次持久化是否失败 |
| sources | 逐源状态、错误、上述时间字段及条数。顶层时间取相应的逐源最大值。 |
| items | id、title、source、language、category、publishedAt、summary、url |
| truncated | 32 KiB 响应上限是否裁减了列表 |

`freshness` 可为 `live`、`cached`、`partial_failure`、`stale` 或 `no_data`。部分失败且仍有近期验证结果时报告 `partial_failure`。全部验证过期且仍有可保留结果时报告 `stale`，持续失败的尝试时间不会延长有效期。没有验证时间的历史缓存仍可读取，成功验证前视为过期。`state` 保留原值域，HTTP 响应头继续使用旧接收器认识的状态。部分失败的响应如实际带缓存使用 `cached` 报头，否则使用 `live`。

M8.3-02 可新增独立 NEWS 接收槽和缓存，按返回顺序每页呈现 3–5 条。页面只在可见数据或状态发生变化时刷新。保持星期、Calendar 和 Weather 的现有通路。

V1.0 的 codex.feed 是严格限定的 Codex 任务消息，缺少出版方、链接与分类，并由旧固件投影到 WORK / CODEX FEED。NEWS 采用上述单独端点和独立响应版本。旧固件的模块列表、Snapshot、Feed 与接收逻辑保持原状。

格式参考 [RSS 2.0 规范](https://www.rssboard.org/rss-specification) 与 [RFC 4287](https://www.rfc-editor.org/rfc/rfc4287)。
