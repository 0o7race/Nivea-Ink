# CAL-EVENT-01 · H716 Calendar 日程联动候选验收

源码实现 DONE · 隔离软件测试 PASS · H716 构建 PASS · H716 实屏 PENDING

## 源码证据和设计

依据桌面项目目录中的 V0.34、M8.7-01 发布源码与验证报告、Bridge M8.6-03 发布包及 V1.0 Schema。原固件、固件源码及配套 Bridge ZIP 的 SHA-256 与 V0.34 一致。独立 Git 快照基线为 `7417896ed2718a9f2ece9f89ac70218cc6cfb61a`，候选代码为 `71373cf74399a42edd650bd290febcef2068075a`。Git 快照来自对应发布 ZIP。

原链路由 Calendar C1 读取本地 ICS，按 Asia/Shanghai 投影当天 `calendar.today`，从 Snapshot 提供 `calendarNext`。现有 `CalendarPage::draw()` 只有状态与 RTC。V1.0 当天报文无法提供 42 格的完整日程信息。新增私有的只读 Bearer `GET /api/v1/calendar/range`。查询包含 42 格的起始日期、选中日期和列表偏移。Bridge 复用已经解析并排序的事件，按实际覆盖日计数，每页送三条，保留全部选中日事件的总数。4 KiB 正文和 256 UTF-8 字节标题上限可独立校验。全天 `DTEND` 和定时午夜结束均为排他边界。完整协议和新旧版本行为见 Bridge 源码包内 `Bridge/README-CALENDAR-RANGE.md`。

固件复用现有网络任务和 HTTP 接收器。请求交接只保留当前页面的最新键，过期应答按键隔离。Calendar 隔离使用四个 PSRAM 运行期缓存条目，最长 24 小时。收到新快照标识会作废旧标记和旧列表。Bridge 失联时仍可打开缓存中的日期和列表页。未访问日期显示请求失败，桥接端点未配置时显示未配置。Bridge 的原始验证时间保留在报文，连续 90 秒缺少有效验证时状态变为 cached。原固件的持久缓存继续服务既有模块。

日程标记清楚区分今天、选中日期和相邻月份日期。月历右侧显示所选日的起止、全天或跨日信息，以及本页显示范围和总数。点按钮或上下滑动浏览三条一组，左右滑动沿用页面导航。月份按钮将选中日移动到新月份并在需要时夹到月底，点击相邻月日期会进入该月。回到今天回到列表首组，跨页面保留浏览状态。刷新继续经过现有刷新闸和帧指纹检测，固定帧缓冲成本不变。

## 修改文件

| 位置 | 文件 |
| --- | --- |
| Firmware Calendar 与导航 | `nivea/src/calendar_page.cpp`、`calendar_page.h`、`calendar_events.h`、`navigation.h`、`pages.cpp`、`pages.h` |
| Firmware HTTP、验证与接入 | `nivea/src/calendar_range.h`、`bridge_client.cpp`、`bridge_client.h`、`main.cpp` |
| Firmware 主机测试 | `nivea/checks/calendar_events.cpp`、`calendar_events.cmd`、`host.cpp` |
| Bridge | `Bridge/calendar_range.py`、`calendar_source.py`、`bridge.py` |
| Bridge 测试和交付文件 | `Bridge/test_calendar_range.py`、`README-CALENDAR-RANGE.md`、`SHA256SUMS.txt` |

## 测试结果

| 档位 | 结论 | 证据 |
| --- | --- | --- |
| Bridge 单元与 Bearer 回环 | PASS 7/7，覆盖时区、全天、午夜、跨月跨年、五态、70 事件分页、鉴权、参数检查和源切换 | [Bridge 日志](bridge-calendar.log) |
| 设备 HTTP 与渲染 | PASS，使用实际 HTTP 回环捕获的分片输入，覆盖五态、错键、截短报文、四格关键位置、离线缓存、翻页、长标题、回到 TODAY | [设备专项日志](calendar-host.log) |
| TODAY 与原有消费者 | PASS，回环前后 `calendar.today` 及完整 Snapshot 响应正文逐字节一致，`calendarNext` 存在。V1.0 的 Schema、验证器、Bridge 示例及固件 Schema 原样，定向验证了现有 Calendar 示例 | [协议差异](protocol-source.log) · [协议样例](protocol-calendar.log) |
| 公历及 Usage | PASS，3,652,059 个日期及星期、239,973 个完整网格；Usage RTC、UTC 和原寸 Overview 定向通过 | [公历与 Usage 日志](gregorian-usage.log) |
| 页面与刷新 | PASS，14 条路由、RTC、触控、刷新闸和物理清屏调用测试通过；29 张非 Calendar 画面逐字节一致，包含 TODAY、WORK / OVERVIEW、NEWS 及其他页面 | [主机日志](host-after.log) · [像素对照](render-comparison.log) |
| H716 Clean Build | PASS，从新输出目录运行现有 `Build-H716.ps1`，环境 `nivea-h716` | [构建日志](build.log) |
| 发布包 | PASS，固件 ZIP 653 个文件和 Bridge ZIP 88 个文件逐字节对应源码；Bridge 独立解包 7/7，通过内部 SHA-256 清单 | [源码核验](release-source.log) · [解包复验](archive-verification.log) |
| 实屏 | PENDING，含实体触控、无线网络切换、实屏跨日列表和硬件运行内存峰值 | 见下方人工验收 |

最终定向测试无失败项。开发期间首次目标构建暴露 C++11 聚合赋值兼容问题，修正后独立 clean build 通过。首次打包核验发现 Git 归档自动转换了部分文件的换行字节，复包后逐文件一致。

## 960×540 原寸画面

- [基线 M8.7-01](Calendar-before-960x540.png) · [同日候选对照](Calendar-after-same-date-960x540.png)
- [有事件的网格及选中日列表，1–3 / 5](calendar-multi-960x540.png) · [余下事件，4–5 / 5](calendar-page-two-960x540.png)
- [无事件日期](calendar-empty-960x540.png) · [缓存](calendar-cached-960x540.png) · [读取失败](calendar-error-960x540.png) · [未配置](calendar-unconfigured-960x540.png)

## 构建资源与交付

| 指标 | 本版 | 相对 M8.7-01 |
| --- | ---: | ---: |
| 链接报告 Flash | 3,100,521 / 6,553,600 B | +8,892 B |
| 静态 RAM | 64,916 / 327,680 B | +48 B |
| 应用 BIN | 3,100,880 B | +8,880 B |
| PSRAM 常驻 Calendar 缓存 | 3,704 B，Xtensa 结构实测 | +3,704 B |
| 屏幕帧缓冲 | 259,200 B | 0 B |
| app0 剩余容量 | 3,452,720 B | −8,880 B |

同步临时开销包括最高 4,097 B PSRAM 的 HTTP 正文与预留终止字节、复用的 PSRAM JSON 分配器及 4 KiB 起始块。解析栈和内存池按响应结构增长，设备峰值 PENDING。主循环临时接收结果结构为 904 B，另有两条单槽队列。构建的 Bootloader、分区表与 M8.7-01 逐字节相等。app0 构建地址为 `0x10000`，槽长 `0x640000`。

- [应用 BIN](H716-CAL-EVENT-01-app.bin)，SHA-256 `5980d5d9d0ba47c42a6cea271afdf81a2be794522a7e26fda5e72ba7e06785af`
- [固件源码 ZIP](H716-CAL-EVENT-01-source.zip)，SHA-256 `599c36e97af99c5608a901b98571ded89a8533c27ddf70bd71036f4fb8650bdb`
- [Bridge ZIP](Nivea-Bridge-0.1.10-CAL-EVENT-01.zip)，SHA-256 `52fe415799938dbd08e749a633b3da5438a0e4e1f79aa5715a0d04f5a2adce71`
- [分区核对](partition-check.log) · [完整 SHA-256 清单](SHA256SUMS.txt)

## 人工验收与未关闭项

1. 核对 BIN SHA-256 和设备活动槽。保留 M8.7-01 应用及原 Bridge 路径作为回退。沿用现有部署流程，分别部署候选 Bridge 和应用镜像，使用现有配对与 ICS。候选交付未操作设备或服务。
2. 从 TODAY 左滑进 Calendar。选择有日程与无日程的日期，检查标记、列表和来源状态。选相邻月份的日期、跨年切月并回到今天。离开再进入并检查选中日期是否保留。
3. 使用现有 ICS 中可验证的全天、跨日及多事件日期。核对结束日和午夜上边界，列表能显示余量并翻到最后一组。没有实物样例的项目标为 PENDING。
4. 断网后打开已访问日和未访问日，分别检查缓存提示和失败提示。恢复连接后确认状态回到实时。返回 TODAY 检查下一项，再核对 WORK 与 NEWS。
5. 专项记录运行内存、触控误操作与电子墨水屏刷新。新范围缓存为运行期数据，断电重新取数。取消及复杂重复事件仍遵循 C1 的解析范围。
