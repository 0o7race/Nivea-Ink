# Nivea Ink 项目基线 V0.18

**日期：2026-12-02**  
**基线性质：增量基线，承接 V0.17；不覆盖任何历史基线或发布包。**

V0.13 产品结构、V0.14 模拟器视觉基准、V0.15 联调记录、V0.16/M5.2 软件候选及 V0.17/M5.3 软件候选结论继续有效。十二个原页面、IO21 与 GT911 导航、960×540 / 4-bit 画布、完整物理清屏及既有回退包继续保留。

## 一、M5.3 软件候选基线（继承 V0.17）

**M5.3 软件候选验收：PASS。**

1. 字体保留 M5.2 全部 3,838 个扩展码位，覆盖扩至 5,421 个，包含 1,770 条日本地区字形变体记录、Roboto 拉丁扩展及规范组合。四语曲名、句子、混排、罕见字回退和窄栏排版已通过主机像素测试。
2. Bridge 0.1.2 的账户额度来自 App Server；Feed 快照分别记录采集时间和事件发生时间。Quota、Feed、Usage 的真实本机回环测试及 Windows Music 接收、投影测试已通过。今日 Usage 无桶保持 `null`；严格模式不把缺失日桶擅自当作零，显式稀疏模式通过对账。上游日桶时区仍待确认，设备显示使用 UTC+8。
3. Windows 一键启停支持既有 DPAPI 材料、显式可信 WLAN 绑定和独立 Loopback 模式。缓存测试已在主机复现写入节流窗口内重启恢复上一曲的行为；运行时堆、存储、队列和显示故障诊断已接入 SYSTEM 页面。
4. 协议样本 55/55、R01–R20、Bridge 19/19、真实本机回环、队列与显示故障注入、十二页主机回归、字体复现及最终源码 ZIP 解包 clean build 均通过。
5. M5.3 应用 BIN：3,045,552 B；SHA-256：`40dcc383a1303208bfc6278160f31ec8cec06f89c43a1c9042b3e3c70c8c1285`。链接 Flash 3,045,181 B，静态 RAM 59,476 B，FrameBuffer 259,200 B。Bootloader 与分区表和 M5.2 逐字节一致。

## 二、M5.3 H716 实机验收增量

### 2.1 固件验证与烧录

- 开发板通过 USB 串口识别为 COM4。
- M5.3 应用文件与发布目录 `SHA256SUMS.txt` 中的记录一致，SHA-256 为 `40dcc383a1303208bfc6278160f31ec8cec06f89c43a1c9042b3e3c70c8c1285`。
- 使用 esptool v4.9.0 将应用写入 `0x10000`，写入 3,045,552 B，设备返回 `Hash of data verified.`，随后硬复位。
- 本轮记录的是应用分区烧录；没有重新烧录 Bootloader 或分区表。

**固件校验与烧录：PASS。**

### 2.2 Bridge 0.1.2 本机启动与鉴权

- 新版 Bridge 0.1.2 已在 Windows 上以 `live` 模式启动，监听 `10.78.166.26:8765`。
- `/api/v1/health` 使用原有 DPAPI 配对密钥进行 Bearer 鉴权，返回 `version: 0.1.2`、`mode: live`。
- `/api/v1/snapshot` 成功返回 Bridge 0.1.2 的实时快照。
- 开发板显示 `Paired`，没有重新配对，也没有重新烧录固件来处理 Bridge 启动问题。
- LAN 使用可信 WLAN 绑定；当前接口为 WLAN，配置文件名 `OpenAI`，Interface GUID 为 `44B597C8-B456-4685-A636-51C8B7985486`，本机 IPv4 为 `10.78.166.26`。LAN 通信使用 HTTP，非加密；只应在可信私有网络中使用。

**Bridge 本机启动与鉴权：PASS。设备配对状态：PASS。**

### 2.3 启动器 GUID 比较缺陷及本机修复

首次运行新版启动器时，`-CheckOnly` 报错：`Saved WLAN adapter is unavailable.`。只读检查确认：

- `Get-NetAdapter -Physical` 返回的 WLAN `InterfaceGuid` 类型为 `System.String`，值为 `{44B597C8-B456-4685-A636-51C8B7985486}`。
- 原启动器使用字符串与 `[guid]` 对象直接比较，实测 `OriginalComparison = False`。
- 将两侧都通过 `[guid]::Parse([string]...)` 规范化后，`NormalizedComparison = True`。
- 已在本机 `Start-NiveaBridge.ps1` 中将比较表达式改为 GUID 规范化比较，并保留备份 `Start-NiveaBridge.ps1.before-guid-fix.bak`。
- 修复后 `Start-NiveaBridge.ps1 -CheckOnly` 返回：`PASS: configuration, local key, trusted binding and port preflight.`；随后 Bridge 0.1.2 成功启动并完成鉴权。

**本机启动器 GUID 修复：实测 PASS。** 此修复目前记录为本机工作副本修补；尚不能据此认定 Bridge 0.1.2 原始源码 ZIP 已包含该改动。后续应由 Codex 将修复正式合入源码，并增加字符串 GUID 与 GUID 对象的回归测试。Windows npm 安装的 `codex.cmd` 兼容性也应在源码合入时一并核对，不能只依赖本机启动器状态。

### 2.4 本机 Bridge 快照

实测 `/api/v1/snapshot` 返回：

| 模块 | 状态 | 数据 | 更新时间（UTC） |
|---|---|---|---|
| `codex.quota` | `live` | 有 | `2026-12-02T09:20:37.175+00:00` |
| `codex.usage` | `no_data` | 无 | — |
| `codex.feed` | `live` | 有 | `2026-12-02T09:20:09.104+00:00` |
| `music.current` | `live` | 有 | `2026-12-02T09:22:09.171+00:00` |
| `music.phone` | `no_data` | 无 | — |
| `weather.current` | `no_data` | 无 | — |
| `calendar.today` | `no_data` | 无 | — |

`no_data` 表示当前没有可用数据，不代表数值为零。当前本机 `settings.json` 保持 `assumeMissingZero = false`，不改变严格缺失值语义。

### 2.5 H716 实机画面与语言验证

已拍摄并检查 M5.3 实机 OVERVIEW 和 MUSIC 页面：

- OVERVIEW 显示 5 小时额度剩余 6.0%、每周额度剩余 85.0%；底部模块状态为 `Quota live / Usage no_data / Feed live / Music live`。
- OVERVIEW 能显示最新 Codex Feed 消息，中文界面和数据布局正常。
- MUSIC 页面显示日文曲名 `もうええわ`、艺人 `Fujii Kaze`、播放状态 `playing`、来源 `Spotify.exe`。
- MUSIC 页脚显示 `live / updated 12-02 17:24 UTC+8`，北京时间显示正常。
- 用户进一步实测并确认中文、英文、日文假名、日文汉字、法语重音字符及中英日法混排均正常。照片直接证明中文 UI、日文假名曲名和拉丁艺人名；日文汉字、法语重音字符及其他组合由用户实机检查后确认正常。

**四语言字体实机抽测：PASS。Quota、Feed、Music 实机数据联动：PASS。**

## 三、当前验收状态

| 验收项 | 状态 | 说明 |
|---|---|---|
| M5.3 软件候选与主机回归 | PASS | 继承 V0.17 |
| M5.3 BIN SHA-256 与发布清单 | PASS | 一致 |
| H716 应用烧录 | PASS | `0x10000`，设备校验成功 |
| Bridge 0.1.2 启动与本机鉴权 | PASS | `live` |
| 可信 WLAN 绑定预检 | PASS | GUID 修复后 `-CheckOnly` 通过 |
| 开发板配对 | PASS | 原有配对关系保持 |
| Quota 实机联动 | PASS | `live` |
| Feed 实机联动 | PASS | `live` |
| Spotify / Music 实机联动 | PASS | `live` |
| 中文、英文、日文、法文显示 | PASS | 用户实机确认 |
| UTC+8 时间显示 | PASS | MUSIC 页脚实机确认 |
| 十二页 H716 实机导航完整回归 | PENDING | 主机十二页回归已通过；本轮尚未逐页完成板上记录 |
| Usage 数据源及稀疏日桶实机验证 | PENDING | 当前 `no_data`；缺失桶不按零处理 |
| SYSTEM 堆低水位、最大连续块等板上诊断 | PENDING | 尚未记录板上峰值数据 |
| 断网、缓存、写入窗口前后重启 | PENDING | 需在 H716 实机完成 |
| 长时间运行稳定性 | PENDING | 尚未完成耐久观察 |
| 显示任务极端故障的实机电气行为 | BLOCKED / PENDING | 继承 M5.1/M5.2 已知限制，需单独设计安全测试 |

**阶段结论：M5.3 H716 实机联动阶段性 PASS；完整实机验收仍为 PENDING。M5.2 继续作为已通过核心板测的回退版本。**

## 四、当前本机运行配置与安全边界

本机新版配置文件位于 `%LOCALAPPDATA%\NiveaInk\Bridge\settings.json`。本轮实际使用的关键配置为：

- `mode`: `lan`
- `runtimeDirectory`: 复用原 M5 Bridge 运行目录
- `profileName`: `OpenAI`
- `interfaceGuid`: `44B597C8-B456-4685-A636-51C8B7985486`
- `port`: `8765`
- `assumeMissingZero`: `false`

配对密钥保留在原 DPAPI 文件中，不在基线中记录密钥内容。不要将 `.pairing-key.dpapi`、Bearer Token 或手机热点密码提交到仓库、报告或 Codex 提示词中。

## 五、下一阶段工作顺序

1. **先固化 Bridge 启动器修复。** 让 Codex 检查 Bridge 0.1.2 源码与发布 ZIP，将 GUID 规范化比较正式合入；核对 `codex.cmd` 发现与调用兼容性；增加 Windows 回归测试。不要覆盖现有 DPAPI 密钥和 M5.2 回退包。
2. **完成十二页 H716 实机导航抽测。** 记录页面切换、内容边界、刷新状态和长文本显示；主机回归 PASS 不替代板上记录。
3. **检查 SYSTEM 页面。** 记录堆低水位、最大连续块、存储、队列深度、显示故障计数；至少在正常运行和页面刷新后各记录一次。
4. **执行网络与缓存测试。** 分别测试仅断网、恢复网络、五分钟写入窗口前重启、窗口后重启；确认旧快照不会覆盖已接受的新水位，且恢复行为与 V0.17 的主机复现一致。每项测试记录断开/重启时刻、屏幕内容、更新时间和状态。
5. **单独处理 Usage。** 保持 `assumeMissingZero = false`，先确认上游日桶时区、缺失桶语义和账户统计范围，再决定是否启用显式稀疏模式；不得把 `no_data` 解释为零。
6. **进行长时间运行观察。** 观察刷新、连接恢复、内存水位和显示任务是否持续稳定。
7. **极端显示故障测试单独评估。** 在没有明确安全步骤前，不主动制造可能导致设备持续刷屏或无法确认任务退出的故障。

## 六、版本与回退管理

- V0.17 保留 M5.3 软件候选、构建参数、回归与发布哈希记录。
- V0.18 新增本轮 H716 烧录、Bridge 0.1.2 启动/鉴权、启动器本机 GUID 修复、数据快照及四语言实机结果。
- M5.2 保持为已通过核心实机验收的回退固件；M5.3 当前作为实机联动候选继续验收。
- 不因本轮 Bridge 启动器本机修补而宣称原始 Bridge ZIP 已更新；正式源码修复、测试和新发布包应由 Codex 单独完成并重新校验哈希。

