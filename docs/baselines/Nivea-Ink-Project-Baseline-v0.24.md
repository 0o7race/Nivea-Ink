# Nivea Ink 项目增量基线 V0.24 · M6.1.2 H716 实机验收完成

**日期：2026-12-03**  
**性质：增量基线。** 承接 V0.23、V0.22 的 M6.1 产品结构，以及 V0.21 的 M5.3 核心实机验收记录。本文件记录 M6.1.2 的现场验收结果和当前产品决策，不覆盖旧基线、源码、发布包或回退版本。

## 1. 阶段结论

**M6.1.2 软件候选与 H716 实机验收 PASS。** 本轮完成五小时额度重置时间显示、SPIFFS 首次初始化、GitHub 公开仓库在线采集、SPIFFS 缓存写入，以及关闭热点并物理断电后的离线缓存恢复验证。

这代表 M6.1.2 本轮范围内的固件、Bridge 联动和 SPIFFS 持久化链路已通过现场验收；**不代表 NEWS、FOCUS、NIVEA 动作系统等后续产品功能已经实现，也不代表长期运行、所有异常边界和 Usage 真实统计问题全部关闭。**

## 2. M6.1.2 固件身份与烧录记录

- 硬件：LILYGO T5-4.7-S3 H716，ESP32-S3，16 MB Flash、8 MB PSRAM。
- 固件：`H716-M6.1.2-app.bin`，3,047,920 B。
- SHA-256：`5badf1219318107cc6789b639eb2d74f57553b20285cfb60cbd6cefcd48cfe99`。
- 烧录前在 Windows PowerShell 中复核 SHA-256，与发布值完全一致。
- 使用 esptool.py v4.9.0，经 COM4、921600 baud 写入应用分区 `0x10000`；写入后 esptool 报告 `Hash of data verified`，硬件复位成功。
- 本轮只写入应用分区，未执行整片 Flash 擦除，未改写 Bootloader 或分区表。
- 设备实屏显示固件版本：`Nivea Ink V0.1 / M6.1.2`。

## 3. H716 实机验收结果

### 3.1 SPIFFS 首次初始化与挂载：PASS

SYSTEM / DEVICE 实机页面显示：

- `Cache storage: SPIFFS 3238653 B free`
- `Cache mount: SPIFFS initialized / mounted`

这确认 M6.1.2 在现场空白 SPIFFS 分区上完成首次初始化并成功挂载，缓存后端从此前的 NVS fallback 切换为 SPIFFS。该结果来自 H716 实屏，不是仅由主机模拟得出。

M6.1.1 / M6.1.2 的安全初始化原则继续有效：只有在分区身份匹配、挂载失败，并重新读取完整 SPIFFS 分区确认所有字节均为 `0xFF` 时，才允许初始化空白卷；检测到任意非空数据或读取错误时不得格式化，应保留数据并回退。现场此前读回的分区范围为 `0xC90000 / 0x360000`，大小 3,538,944 B；旧 M6.1 分区全空，因而进入 NVS fallback。不得将“挂载失败”直接等同于“可以格式化”。

### 3.2 GitHub 公开仓库：PASS

- 电脑端 Bridge 0.1.4 使用本机配置的 GitHub 用户名 `yapengfan`，匿名读取公开仓库。
- 现场验证到 2 个公开仓库：`Nivea-3D`（Python）和 `ai-discussion-room`（JavaScript）。两者各 1 Star、0 Fork。
- H716 的 WORK / GITHUB 页面成功显示仓库列表；进入 `Nivea-3D` 详情页可查看仓库描述、最新提交和 Release 区域。
- 页面显示缓存后端为 `SPIFFS`，不再是早期的 `RAM only`。
- GitHub 采集曾短暂显示 unavailable；重新启动 Bridge 后恢复正常。未确认该次短暂异常的底层原因，不将其归因为固件缺陷。

### 3.3 OVERVIEW 五小时额度重置：PASS

- WORK / OVERVIEW 实机显示 `NEXT RESET`（UTC+8）和 `RESETS IN` 倒计时。
- 现场照片示例显示下一次重置时间 `03:48 UTC+8`、剩余约 `04H 00M`；用户确认倒计时表现符合预期。
- 数据来源仍为真实 Codex App Server 300 分钟窗口的 `resetsAt`。Bridge 0.1.4 将 Unix 秒转换为 V1 `data.fiveHour.resetAt`，固件按 UTC+8 显示。
- 离线缓存、缓存过期、RTC 无效和归零等待同步的行为以 V0.23 软件测试记录为准；本轮确认实屏倒计时显示正常。

### 3.4 物理断电与离线缓存恢复：PASS

用户按现场验收步骤完成：

1. 保持 H716 联网，使 GitHub 数据有机会写入 SPIFFS；
2. 关闭手机热点；
3. 断开 H716 电源并等待后重新上电；
4. 在热点仍关闭的情况下检查 GITHUB 页面和 DEVICE 页面。

用户确认各项均符合预期：离线状态下 GitHub 仓库缓存仍可显示，DEVICE 仍报告 `SPIFFS mounted`。因此本轮记录真实设备上的 SPIFFS 持久化和物理断电恢复通过。

### 3.5 Bridge 运行方式与现场注意事项

- Bridge 0.1.4 运行于 Windows 电脑端。通过 PowerShell 启动后，需保持该服务进程运行；关闭承载服务的 PowerShell 窗口会使 Bridge 停止，H716 随后会显示 `Bridge unavailable`。
- 重新启动 Bridge 0.1.4 后，H716 可恢复联动；本轮 GitHub 数据也在重新启动 Bridge 后恢复正常。
- Bridge 与 H716 应处于同一可信手机热点网络。若网络配置文件或接口不匹配，Windows 启动器应拒绝 LAN 启动，不应绕过可信网络预检。
- Bridge 0.1.4 的 TLS 修复、证书验证、代理沿用、原配对目录和 DPAPI 配对材料继续沿用 V0.23；GitHub Token（若未来启用）不得放入固件或普通配置文件。

## 4. 软件回归与数据口径（继承 V0.23）

以下为 V0.23 已记录的软件候选和主机联调结果，本轮未因实机验收而重新执行全部测试：

- Python / C++ 协议样本各 64/64；接收场景 R01–R20 通过。
- Bridge 0.1.4 Windows 测试 33/33 通过。
- 十三页导航与原寸主机渲染、显示队列和缓存专项回归通过。
- 真实 Codex App Server 的 300 分钟窗口提供整数 `resetsAt`；Bridge 0.1.4 输出与 V1 `data.fiveHour.resetAt` 对应的 UTC 时间。
- Usage 继续采用严格口径 `assumeMissingZero = false`。真实上游缺少完整日桶时保持 `no_data` / 未知值，不得补零伪造统计。
- M6.1.2 应用 BIN、资源预算、Bootloader 和分区表信息以 V0.23 及其发布目录中的报告和 SHA-256 清单为准。

## 5. 当前产品结构与已确定的设计边界

### 5.1 页面结构

继续采用十三页结构：

- **WORK（4 页）**：OVERVIEW、CODEX FEED、MUSIC、GITHUB。
- **LIFE（4 页）**：TODAY、NIVEA、FOCUS、NEWS。
- **SYSTEM（5 页）**：DEVICE、CONNECTIONS、HARDWARE、DISPLAY、MAINTENANCE。

COLLECTION 已移除；GitHub 仓库信息归入 WORK。TODAY 保留时间、天气和日程展示。SYSTEM 管理功能当前冻结，不在下一阶段主动扩展。

### 5.2 已明确的功能取舍

- **NEWS**：在 LIFE 中增加新闻页面，后续接入 RSS。当前仍是待接入功能；新闻源选择、抓取策略、条目数量、缓存策略和具体版式尚未全部定案。
- **FOCUS**：目标为番茄钟与日程／闹钟结合。当前硬件没有板载喇叭，首版只做屏幕视觉提示，不承诺声音提醒。
- **NIVEA**：做简单、低频的动作与表情循环；电子纸刷新速度和残影特性不适合连续高频动画，不以流畅实时动画为目标。
- **便签／手写收藏**：已取消。电子纸更适合静态信息展示，不继续开发手写便签和便签保存／删除系统。
- **美术优化**：暂缓至主要功能和系统完成后统一处理。现阶段优先功能完整性、数据链路、缓存和可靠性，不为局部视觉调整打断系统开发。

## 6. 当前状态矩阵

| 项目 | 状态 | 说明 |
|---|---|---|
| M6.1.2 软件候选 | PASS | 继承 V0.23 |
| M6.1.2 应用 BIN 校验 | PASS | SHA-256 与发布值一致 |
| H716 应用分区烧录 | PASS | COM4，`0x10000`，写入 Hash 验证通过 |
| SPIFFS 首次初始化与挂载 | PASS | 实屏显示 initialized / mounted |
| GitHub 个人公开仓库在线采集 | PASS | `yapengfan` 的 2 个公开仓库 |
| GitHub SPIFFS 缓存后端 | PASS | 页面显示 SPIFFS，不再是 RAM only |
| 物理断电后的离线缓存恢复 | PASS | 用户完成热点关闭、断电重启和离线检查并确认符合预期 |
| OVERVIEW 五小时重置时间与倒计时 | PASS | H716 实屏显示正常 |
| Bridge 0.1.4 现场联动 | PASS | 服务运行时正常；停止服务会导致 unavailable，重启后恢复 |
| Codex Usage 完整日桶 | PENDING | 继续严格显示 no_data，不补零 |
| NEWS RSS | PENDING | 尚未接入真实新闻源 |
| FOCUS | PENDING | 番茄钟、日程／闹钟与视觉提示待实现 |
| NIVEA 动作／表情循环 | PENDING | 低频方案待实现 |
| 长时间运行与长期内存趋势 | PENDING | 后续持续观察，不由本轮短时验收替代 |
| 全部异常边界与长期可靠性 | PENDING | 按独立测试计划逐项关闭 |

## 7. 下一阶段建议

M6.1.2 的主要目标已完成，不需要为了本轮验收再重复烧录或改动固件。建议按以下顺序推进：

1. **先建立 NEWS 的数据链路方案**：确定 RSS 来源和数据结构，明确 Bridge 负责联网抓取、去重和筛选，固件负责分页展示与本地缓存；设计时遵循 V1 协议兼容、数据大小上限、过期状态和断网回退原则。
2. **再实现 NEWS 首版**：先保证标题、来源、发布时间和摘要等静态信息可读，避免把新闻页做成高频刷新的信息流。
3. **实现 FOCUS**：复用 TODAY 的日程数据链路，避免重复接入；番茄钟和闹钟先完成视觉提示及状态管理。
4. **实现 NIVEA 低频动作与表情**：优先少量状态帧和明确触发条件，控制刷新频率与资源占用。
5. **完成主要功能后再做统一美术优化**。

SYSTEM 管理暂不扩展；便签系统不恢复；不得为了功能开发破坏已通过的 SPIFFS 安全初始化、缓存恢复、Bridge 配对和严格 Usage 口径。

---

**V0.24 结论：M6.1.2 已完成 H716 实机验收，SPIFFS 首次初始化、GitHub 在线数据、五小时额度重置倒计时和物理断电后的离线缓存恢复均 PASS。项目进入 NEWS、FOCUS、NIVEA 后续功能实现阶段。**
