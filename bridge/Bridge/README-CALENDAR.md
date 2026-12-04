# Nivea Bridge 0.1.9 · Calendar C1

## 配置与部署

1. 用原 Windows 用户将候选 ZIP 解压到独立目录，在 Bridge 目录运行 `setup.bat`。安装器会在本目录的虚拟环境安装 ICS 解析依赖。
2. 将 `calendar.example.json` 复制为 `calendar.json`，放在原 `settings.json` 同目录，默认是 `%LOCALAPPDATA%\NiveaInk\Bridge`。用文本编辑器调整 `path`。相对路径以 calendar.json 所在目录为基准，绝对路径示例为 `{"path":"C:/Users/YourName/Documents/nivea.ics"}`。
3. 将 `calendar.example.ics` 保存为相应文件，或改用已有的 UTF-8 ICS。示例日期需要改成当天才会出现在 TODAY。更新事件时保留唯一 UID。
4. 确认切换时，从 0.1.8 的目录运行 `Uninstall-Background.cmd`。若原版为前台运行，使用原目录的 `Start-NiveaBridge.cmd -Stop`。从 0.1.9 目录依次运行 `Start-NiveaBridge.cmd -CheckOnly`、`Install-Background.cmd`、`Manage-NiveaBridge.cmd Start`。沿用原网络配置和配对材料。
5. 通过既有 Bearer 鉴权检查 `/api/v1/snapshot` 和 `/api/v1/calendar/today`。H716 需已将日历权威来源设为 `computer` 才会轮询和接收。若当前为空或为 `phone`，现有 W2/W3 需要通过既有配对设置流程调整该字段，待确认后再操作。Bridge 部署本身不需要改动设备。
6. 回退时从 0.1.9 目录卸载后台任务，再从 0.1.8 原目录安装并启动。原 ICS 和本机 calendar.json 可保留。0.1.8 不读取 C1 配置。

## 数据行为

- 每 20 秒检查文件修改时间、大小和文件标识。保持同名文件内容不变时复用解析结果，跨北京时间午夜会重新计算今日范围。连续有效时每 5 分钟更新一次观测时间。
- 支持全天日期及排除式结束日、UTC、可解析的 TZID 和无时区时间。无时区时间按 Asia/Shanghai 解释，今日范围也采用 Asia/Shanghai 与 W2/W3 显示对齐。跨日事件原始起止时间保留。
- 今日事件按开始时间排列，最多发送 64 条。兼容的 V1.0 报文携带标题及起止时间。现有 TODAY 显示标题、开始时间或全天／跨日标签。Snapshot 的附加字段 `calendarNext` 给出后续最近一条尚未开始的定时事件，可跨日。
- 未配置和首次读取失败均返回 no_data，Snapshot 诊断原因不同。合法空表返回 HTTP 200 和空 events。读取失败保留同一来源的最后有效包并标 cached，超龄或跨日由现有规则标 stale。Bridge 的 C1 缓存在进程内，设备仍使用原有缓存路径。切到另一份 ICS 时清除 Bridge 上的旧日历范围。
- 重复系列和取消事件跳过。定时事件需要 DTEND 或 DURATION，全天事件省略结束时按单日处理。单文件上限 2 MiB。ICS 地址、UID 原文及日程内容不写入普通日志。只发布协议所需的事件字段。

解析依赖 [icalendar](https://pypi.org/project/icalendar/7.3.2/)（BSD-2-Clause）。格式依据 [RFC 5545](https://www.rfc-editor.org/rfc/rfc5545)。
