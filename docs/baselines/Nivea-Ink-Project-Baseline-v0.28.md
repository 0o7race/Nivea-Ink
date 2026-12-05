# Nivea Ink 项目增量基线 V0.28

**日期：** 2026-12-03\
**性质：** 增量基线，继承 V0.27 及此前全部历史基线。\
**本轮范围：** Bridge 0.1.9 Calendar C1 部署、H716 Calendar
配置固件实机验证、ICS 到 TODAY 页面端到端验收，以及暂停点记录。\
**版本策略：** 不覆盖
V0.27，不替代历史源码、发布包、构建产物或回退文件。

------------------------------------------------------------------------

## 1. 阶段结论

**Calendar C1 的首条真实数据链路已通过 H716 实屏验收。**

本轮已完成：

1.  Bridge 从 0.1.8 切换到 Bridge 0.1.9 Calendar C1
    候选版。旧版后台任务已卸载，新版预检、后台任务安装和启动通过。
2.  在 `%LOCALAPPDATA%\\NiveaInk\\Bridge` 创建 `calendar.json` 和
    `calendar.ics`。配置指向本地 ICS 文件。
3.  Bridge 0.1.9 后台任务状态为 Running，8765 端口已监听，后台日志出现
    `child-started`。
4.  读取 H716 实际分区表和 OTA
    metadata。分区表与此前记录一致；本轮读取的 OTA metadata 中 Sector 0
    首字节为 `01`、Sector 1 为 `00`，与 app0 启动选择相符。
5.  对 H716 Calendar Config 候选固件核对 SHA-256 后，仅向 app0 `0x10000`
    写入应用镜像。esptool 输出 `Hash of data verified` 并执行硬复位。
6.  通过串口查询确认设备已配对，随后将日历来源设置为
    `computer`。再次查询得到 `{"paired":true,"source":"computer"}`。
7.  Bridge 从本地 ICS 读取样例日程，经 V1.0 HTTP 数据链路送达
    H716，用户确认 TODAY 页面已显示日程。

**本轮结论：Calendar C1（本地 ICS → Bridge 0.1.9 → H716 →
TODAY）首轮实机链路 PASS。**

本次实机验收使用的是样例
ICS，不代表用户个人日历已接入，也不代表内置万年历页面已经实现。设计方向已选定为
C：内置万年历与外部日程同步结合，后续分阶段开发。

------------------------------------------------------------------------

## 2. 当前部署状态

  --------------------------------------------------------------------------------
  层级                    当前版本／配置                   状态
  ----------------------- -------------------------------- -----------------------
  硬件                    LILYGO T5-4.7-S3 H716，ESP32-S3  实机验证通过

  H716 固件               H716 W2/W3 C1 Calendar Config    已写入 app0，Calendar
                          候选版                           配置命令实机可用

  Windows Bridge          0.1.9-Windows-M7-C1              已部署并运行

  数据协议                V1.0                             保持不变

  Calendar 来源           `computer`                       设备查询确认

  Calendar 数据源         本地 ICS 文件                    样例数据实机显示

  Weather                 继承 V0.27 的 W2/W3 实机验收     已通过此前验收

  内置万年历              本地日期／月份／星期等日历核心   尚未实现

  NEWS RSS                RSS 聚合                         尚未完成

  手机端                  手机日历来源                     暂缓
  --------------------------------------------------------------------------------

### 2.1 Bridge 0.1.9

部署目录：

`%USERPROFILE%\\Documents\\Codex\\2026-11-28\\files-pasted-by-the-user-nivea\\work\\Bridge-0.1.9-Windows-M7-C1\\Bridge`

本轮现场记录：

-   0.1.9 ZIP
    SHA-256：`f368833540a12e02490ae6c1111f0eda6741c9822157e32b8f2cfc6ef267782b`，用户现场复核一致。
-   `setup.bat` 输出 `Setup complete.`。
-   首次 `-CheckOnly` 因 8765 端口仍被 0.1.8 进程占用而失败；随后从
    0.1.8 目录卸载旧后台任务，确认端口释放。
-   0.1.9 `Start-NiveaBridge.cmd -CheckOnly` 输出配置、local
    key、trusted binding、port 和 Python dependency preflight PASS。
-   `Install-Background.cmd` 安装成功。
-   `Manage-NiveaBridge.cmd Start` 请求启动成功。
-   `Manage-NiveaBridge.cmd Status` 显示
    `Task: Running; enabled: True; instances: 1`。
-   8765 端口监听地址为 `10.78.166.26`，当时进程 PID 为 `23176`。
-   `background.log` 在 `2026-12-03 21:08:10` 记录 `child-started`。

当前 Bridge
后台任务可以在开发板拔线后继续运行。它通过网络向设备提供数据，不依赖 USB
串口保持连接。

### 2.2 本地 Calendar 配置

配置目录：

`%LOCALAPPDATA%\\NiveaInk\\Bridge`

本轮创建：

-   `calendar.json`，内容为 `{"path":"calendar.ics"}`。
-   `calendar.ics`，由候选包中的 `calendar.example.ics` 复制而来。

ICS 样例包含两条日期为 2026-12-03 的事件：

1.  `样例：全天事项`，全天事件。
2.  `样例：核对日程`，Asia/Shanghai 时区，17:00--17:30。

样例文件是本轮实机验证数据。**它不是用户个人日历，也不是长期日程内容。**
样例日期过后，事件自然不会继续出现在 TODAY；后续应替换为用户实际使用的
ICS 文件，或更新样例日期。

### 2.3 Bridge 0.1.9 Calendar C1 行为

候选版软件验收记录：

-   本地 ICS 每 20 秒检查一次文件变化。
-   支持全天事件、排除式结束日期、UTC、可解析 TZID 和无时区时间。
-   无时区时间按 `Asia/Shanghai` 解释；今日范围与 W2/W3 显示对齐。
-   今日事件按开始时间排序，最多发送 64 条。
-   支持标题、开始／结束时间、全天和跨日标记。
-   Snapshot 附加字段 `calendarNext`
    提供最近一条尚未开始的定时事件，可跨日。
-   区分未配置、合法空表、读取失败和缓存状态。
-   重复系列与取消事件跳过；单文件上限 2 MiB。
-   ICS 地址、UID 原文及日程正文不写入普通日志。

Bridge 0.1.9 软件回归报告为 53/53 PASS；独立进程测试覆盖 ICS → Bearer
HTTP → H716 原版 W2/W3 接收器 → TODAY 数据投影。实屏验收在本轮完成。

------------------------------------------------------------------------

## 3. H716 Calendar Config 固件

### 3.1 候选产物与哈希

输出目录：

`%USERPROFILE%\\Documents\\Codex\\2026-11-28\\files-pasted-by-the-user-nivea\\outputs\\H716-C1-Calendar-Config-RC`

  ----------------------------------------------------------------------------------------------------------------------------------------------
  文件                                                                 大小 SHA-256
  -------------------------------------------- ---------------------------- --------------------------------------------------------------------
  `H716-W2-W3-C1-Calendar-Config-app.bin`                       3,058,880 B `eac5af318b964161f4f4a406ca417563ea1f5322bc122aa75acf12abd3a47a35`

  `H716-W2-W3-C1-Calendar-Config-source.zip`                   22,243,839 B `aa0c180f758eb51d32b9f0d167af211aa5e2a1671379d19853d6d6cdcf8d74b9`
  ----------------------------------------------------------------------------------------------------------------------------------------------

报告记录的构建资源：

-   Flash：3,058,517 / 6,553,600 B。
-   静态 RAM：62,012 / 327,680 B。
-   Bootloader 和分区表构建产物与 W2/W3 一致。
-   发布包只提供应用镜像。

候选报告记录：协议样本 64/64 PASS、Receiver R01--R20 PASS、13
页主机与显示故障测试 PASS、独立构建与应用镜像校验 PASS。设备串口、真 NVS
写入和电子纸实屏在报告生成时为
PENDING；这些项目随后已在本轮通过实际设备操作完成相应验证。

### 3.2 分区与 OTA metadata

本轮再次读取的实机分区表：

  分区         类型                    偏移      大小
  ------------ --------------- ------------ ---------
  `nvs`        data/nvs            `0x9000`     20 KB
  `otadata`    data/ota            `0xE000`      8 KB
  `app0`       app/ota_0          `0x10000`   6400 KB
  `app1`       app/ota_1         `0x650000`   6400 KB
  `spiffs`     data/spiffs       `0xC90000`   3456 KB
  `coredump`   data/coredump     `0xFF0000`     64 KB

本轮读取 OTA metadata 的输出：

-   Sector 0：`01-00-00-00-...-9A-98-43-47`。
-   Sector 1：`00-00-00-00-...`。

与此前 V0.27 记录一致，sequence 1 对应
app0。第一次读取尝试曾连接失败，未生成目标文件；随后重试成功，且只使用成功生成的
8192 字节文件进行检查。

### 3.3 实际烧录

-   烧录前核对应用镜像 SHA-256，与发布清单一致。
-   使用 esptool v4.9.0、ESP32-S3、COM4、115200 baud。
-   写入地址：`0x10000`（app0）。
-   使用 `--flash_mode keep --flash_freq keep --flash_size keep`。
-   esptool 输出
    `Wrote 3058880 bytes`、`Hash of data verified`、`Hard resetting via RTS pin`。
-   未执行整片 Flash 擦除。
-   未写入 Bootloader、分区表、`otadata` 或 SPIFFS。
-   固件配置维护逻辑只更新 `config1` 中 Calendar
    来源字段；没有重新配对。

------------------------------------------------------------------------

## 4. Calendar 配置实机结果

串口查询命令：

``` json
{"command":"calendar.get"}
```

首次成功查询返回：

``` json
{"paired":true,"source":""}
```

说明设备已配对，但 Calendar 来源尚未设置。

随后设置：

``` json
{"command":"calendar.set","source":"computer"}
```

再次查询返回：

``` json
{"paired":true,"source":"computer"}
```

这确认设备当前配对仍有效，Calendar 来源已经保存为
`computer`。本轮没有重新配对。

### 串口诊断记录

此前 Python PySerial Miniterm 和直接 `serial.read()` 曾出现 Windows
`ClearCommError failed (PermissionError(13, ...))`。PlatformIO Monitor
可以连接 COM4，但早期输入曾触发 `[CONFIG] invalid command`。

源码检查确认：

-   `bridge_client.cpp` 的 `configure()` 在 JSON 解析失败、输入不是
    Object 或缺少 `command` 时输出 `[CONFIG] invalid command`。
-   `calendar.get/set` 在通过该入口后转发至
    `CalendarConfig::command()`。
-   `CalendarConfig::command()` 的查询和设置逻辑本身有独立主机测试。
-   早期主机测试未覆盖真实逐字节串口分帧入口。

最终通过 PlatformIO Monitor 发送完整命令，设备成功返回有效
JSON，并成功保存 `computer`
来源。**串口命令当前已可用；早期无效帧的确切根因没有被最终证实，不应将其描述为已完成代码修复。**

后续若再遇到串口问题，优先使用本轮成功的 PlatformIO Monitor 路径，不要因
Windows PySerial 异常推断设备固件损坏。

------------------------------------------------------------------------

## 5. Calendar 端到端实屏验收

本轮用户确认 H716 TODAY 页面已出现 ICS 样例中的日程。

数据链路：

``` text
本地 calendar.ics
        ↓
Bridge 0.1.9 ICS 读取与解析
        ↓
V1.0 / Bearer HTTP
        ↓
H716 W2/W3 Calendar 接收器
        ↓
TODAY 数据投影
        ↓
电子纸实屏显示
```

**结果：首轮实屏 PASS。**

本轮确认的范围：

-   本地 ICS 文件能够被 Bridge 读取。
-   Bridge 能发布 Calendar 数据。
-   设备已设置 `source=computer`。
-   H716 能接收数据并在 TODAY 页面显示日程。

本轮尚未逐项实屏验证：

-   合法空 ICS 表的显示。
-   ICS 文件丢失、损坏、权限不足时的显示。
-   全天、跨日、时区边界事件的实屏效果。
-   多条事件的截断、排序与页面空间边界。
-   `calendarNext` 在 Snapshot 中的完整实机消费场景。
-   电脑离线、Bridge 停止或网络中断后的 Calendar 缓存与恢复。
-   使用用户真实日历文件的长期运行。

------------------------------------------------------------------------

## 6. 产品设计决策：Calendar 采用 C（两者结合）

用户已明确选择：

**C. 内置万年历 + 外部日程同步。**

后续产品应由两个相互独立、可组合的能力构成：

### 6.1 内置万年历核心（后续开发）

设备不应依赖电脑或网络才能知道日期。内置日历核心至少应能独立提供：

-   当前年月日与星期。
-   月份视图及星期排列。
-   月份切换与日期定位。
-   基于设备 RTC 的本地日期运行。
-   电脑或网络不可用时仍能显示基础日历。

具体交互、节假日数据来源、农历是否纳入首版等，尚待单独设计确认；不得将未决定的功能视为已实现。

### 6.2 外部日程同步（C1 已有首版链路）

继续采用 Bridge 读取本地 ICS 的只读方式：

-   Bridge 负责读取、解析、排序和发布事件。
-   H716 负责接收、缓存和呈现。
-   设备端 Calendar 来源为 `computer`。
-   电脑离线时，内置万年历仍应可用；外部日程则根据缓存状态明确标记，不应伪装成实时数据。

### 6.3 统一 TODAY 页面（后续设计）

将基础日期信息、万年历入口和个人日程整合到统一导航中。当前已实现的是
TODAY 中的外部日程投影，不代表月份网格、全年视图或完整万年历 UI 已完成。

------------------------------------------------------------------------

## 7. 当前状态矩阵

  -----------------------------------------------------------------------------------
  项目                     状态                    说明
  ------------------------ ----------------------- ----------------------------------
  Bridge 0.1.9 ZIP 哈希    PASS                    用户现场复核一致

  Bridge 0.1.9 Setup       PASS                    `Setup complete.`

  0.1.8 后台任务卸载       PASS                    旧任务卸载，8765 端口释放

  0.1.9 CheckOnly          PASS                    预检通过

  0.1.9 后台任务           PASS                    Running、Enabled、Instances=1

  Calendar 本地配置文件    PASS                    `calendar.json` 与样例
                                                   `calendar.ics` 已建立

  H716 实际分区表读取      PASS                    与已知布局一致

  OTA metadata 读取        PASS                    成功重试后确认 app0 选择记录

  H716 C1 BIN SHA-256      PASS                    与发布清单一致

  H716 app0 写入           PASS                    `0x10000`，Hash verified

  Calendar 配置查询        PASS                    `paired=true`

  Calendar 来源写入        PASS                    查询得到 `source=computer`

  ICS → Bridge → H716      PASS                    用户确认实屏显示样例日程
  数据链路                                         

  Calendar 内置万年历      PENDING                 设计方向已选定，尚未开发

  用户真实 ICS             PENDING                 当前实屏使用样例文件

  空表／异常文件实屏行为   PENDING                 软件状态模型已测试，实屏边界待测

  Calendar 离线缓存与恢复  PENDING                 尚未完成专项实机验收

  NEWS RSS                 PENDING                 尚未完成

  其他模块完整回归         PENDING                 需按模块补做

  串口工具稳定性           NON-BLOCKING ISSUE      PlatformIO Monitor 可用；PySerial
                                                   曾出现 ClearCommError

  手机端日历接入           DEFERRED                不纳入当前阶段
  -----------------------------------------------------------------------------------

------------------------------------------------------------------------

## 8. 当前暂停点与安全断开步骤

用户准备暂时断开 H716 开发板。

断开前：

1.  在 PlatformIO Monitor 窗口按 `Ctrl+C`，退出串口监视器。
2.  等待 PowerShell 恢复命令提示符。
3.  拔掉 USB 线即可。

本轮暂停时：

-   没有正在进行的固件烧录。
-   没有正在进行的 NVS 写入。
-   `calendar.source=computer` 已经通过再次查询确认保存。
-   不需要按 RESET，不需要重新烧录，不需要清除 NVS 或重新配对。
-   电子纸为双稳态显示，断电后通常会保留最后一帧画面。
-   Bridge 0.1.9 后台任务可以继续运行；仅拔掉 H716 USB 线不会停止 Bridge
    的网络服务。

如果同时关闭电脑或让电脑睡眠，Bridge
服务可能停止提供数据；这不影响已经保存的设备 Calendar 来源配置。

### 下次继续时

1.  重新连接并启动 H716。
2.  确认 TODAY 页面正常。
3.  使用 PlatformIO Monitor 查询 `calendar.get`，预期为
    `{"paired":true,"source":"computer"}`。不要重复执行
    `calendar.set`，除非来源确实发生变化。
4.  检查 Bridge 0.1.9 后台任务状态。
5.  将样例 ICS 替换为真实使用的 ICS 文件，或先补做空表和异常文件测试。
6.  进入 Calendar C 的内置万年历核心设计与实现。

------------------------------------------------------------------------

## 9. 工程约束与协作策略

-   V0.28 是增量基线；V0.27 及更早版本全部保留。
-   不覆盖未提交修改、历史发布包、原厂 Flash 备份或 W1 回退镜像。
-   V1.0 数据协议保持不变；后续如需扩展，先做兼容性评估。
-   不重新配对，不整片擦除 Flash，不改写
    Bootloader、分区表、`otadata`、NVS 或
    SPIFFS，除非出现明确工程理由并获得批准。
-   Calendar C1 的软件验收、数据回环和实屏验收分别记录，不把样例数据实屏
    PASS 扩大解释为所有 Calendar 场景均已验收。
-   内置万年历与外部 ICS
    同步保持模块边界：基础日期能力不依赖电脑，外部日程同步不可用时不得阻断内置万年历。
-   Codex
    开发任务优先按复杂度选择模型与推理强度，避免默认使用最高成本配置。

------------------------------------------------------------------------

## 10. V0.28 核心结论

**Nivea Ink 已完成 Calendar C1 首次实机数据链路：Bridge 0.1.9 从 Windows
本地 ICS 读取样例日程，设备 Calendar 来源设置为 `computer`，H716 W2/W3
C1 固件成功接收并在 TODAY 页面显示。**

Calendar
产品方向已确定为内置万年历与外部日程同步结合。当前可以安全断开开发板，后续从本基线继续，不需要重新烧录或配对。
