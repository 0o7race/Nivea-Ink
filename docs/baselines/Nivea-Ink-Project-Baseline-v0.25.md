# Nivea Ink 项目增量基线 V0.25 · M6.2.1 Bridge 0.1.5 Windows 后台运行

**日期：2026-12-03**\
**性质：增量基线。** 继承 V0.24、V0.23
及此前固件、协议和数据链路记录。本文件记录 Bridge 0.1.5 的 Windows
后台运行切换、现场联动结果和遗留问题，不覆盖旧基线、源码、发布包或回退版本。

## 1. 阶段结论

**Bridge 0.1.5 已完成发布包校验、Windows 安装、当前会话后台启动和 H716
自动联网刷新验证。**

本轮将原先需要手动保持 PowerShell 窗口运行的 Bridge 0.1.4，切换为 Bridge
0.1.5 Windows
当前用户后台任务。后台任务已安装并启用，当前会话观察到单实例运行；Bridge
健康检查和鉴权 Snapshot 可用，H716 已自动联网并刷新。

**本轮不涉及 H716 固件升级或重新烧录。** 设备继续运行
M6.1.2，原有配对材料、SPIFFS 缓存和设备侧数据协议沿用。

尚未完成的现场验收包括：真实 Windows
注销再登录后的启动验证、正式环境下的异常退出恢复验证，以及 GitHub TLS
间歇性故障的根因定位。隔离环境通过的测试不能替代这些现场验收。

## 2. Bridge 0.1.5 发布身份与完整性

-   发布包：`Nivea-Bridge-0.1.5-Windows.zip`
-   发布包大小：106,414 B（发布交付说明所列）
-   SHA-256：`59af8b240b0e094807333e29bd8df3d681bb5b61857446646c3d8cf8e79de118`
-   用户在 Windows PowerShell 中使用 `Get-FileHash -Algorithm SHA256`
    复核，实际值与预期值完全一致，结果 `PASS`。
-   ZIP 已成功解压至：
    `Documents\Codex\2026-11-28\files-pasted-by-the-user-nivea\work\Bridge-0.1.5-Windows`
-   唯一 Bridge 根目录： `...\work\Bridge-0.1.5-Windows\Bridge`
-   `setup.bat` 已创建该发布目录的 `.venv`、安装
    `requirements-windows.txt` 中的依赖并试运行入口，最终输出
    `Setup complete.`。
-   安装过程中 pip
    提示有新版本可用；该提示不影响本次依赖安装成功，不要求为本轮验收额外升级
    pip。

## 3. Windows 后台安装与现场运行

### 3.1 可信网络预检

-   首次运行 `Start-NiveaBridge.ps1 -CheckOnly`
    时，因可信网络配置文件不匹配而拒绝启动，提示
    `Trusted network profile does not match. LAN startup stopped.`。
-   用户连接已保存的手机热点后再次执行预检，结果为：
    `PASS: configuration, local key, trusted binding, port and Python dependency preflight.`
-   该行为符合安全设计：可信网络条件未满足时不开放 LAN
    服务，不应通过绕过检查来解决。

### 3.2 后台任务安装与启动

用户在原 Windows 用户会话中执行：

-   `Install-Background.cmd`：输出
    `Installed. Start now with Start, or allow the next logon/recovery trigger.`
-   `Manage-NiveaBridge.cmd Start`：输出
    `Start requested. Use Status and logs/background.log to check readiness.`
-   `Manage-NiveaBridge.cmd Status`：现场结果为：
    -   `Task: Running`
    -   `enabled: True`
    -   `instances: 1`
    -   `last result: 267009`
    -   `last run: 2026/12/3 6:28:57`

后台日志实际记录：

``` text
2026-12-03 06:28:57,846 launcher-start
2026-12-03 06:29:00,097 child-started
```

后续日志还记录了 WLAN 变化后的停止与等待、随后重新启动：

``` text
2026-12-03 06:37:03,028 wlan-changed
2026-12-03 06:37:03,390 launcher-exit code=1
2026-12-03 06:38:58,757 launcher-start
2026-12-03 06:39:01,023 waiting-wlan
2026-12-03 06:40:01,937 child-started
2026-12-03 06:44:42,576 launcher-start
2026-12-03 06:44:45,618 waiting-wlan
2026-12-03 06:45:15,868 child-started
```

日志表明启动器会识别 WLAN
变化并退出当前子进程；可信网络恢复后，后续触发再次创建 Bridge
子进程。用户随后确认 H716 已自动联网并刷新。

### 3.3 测试结论边界

-   Bridge 0.1.5
    发布说明记录：普通用户权限安装、重复安装不产生重复任务、无窗口运行、停止、重启、状态查询和隔离环境异常恢复测试通过。
-   隔离异常恢复测试曾注入崩溃，并在 118.769 秒后拉起新进程；随后 Bearer
    鉴权与健康检查通过。这是隔离测试结果，不是本机正式任务的生产崩溃验收。
-   当前会话内的安装、启动、单实例和健康检查有现场证据。
-   **真实注销 Windows 用户并重新登录后的自动启动尚未现场验证，状态为
    PENDING。**
-   后台任务依赖当前用户登录会话；不要将其描述为 Windows
    用户完全注销后仍持续运行的系统服务。

## 4. Bridge 健康状态与数据链路

### 4.1 Bridge 健康检查

通过原有 DPAPI 配对材料生成 Bearer 鉴权请求，现场读取：

``` json
{
  "version": "0.1.5",
  "mode": "live"
}
```

鉴权 Snapshot 曾返回以下模块状态：

  模块                    状态                     数据
  ----------------------- ------------------------ ------
  `codex.quota`           live                     有
  `codex.usage`           no_data                  无
  `codex.feed`            live                     有
  `music.current`         live                     有
  `music.phone`           no_data                  无
  `weather.current`       no_data                  无
  `calendar.today`        no_data                  无
  `github.repositories`   live（后续曾短暂异常）   有

这些是本轮实际查询时观察到的状态，不代表所有模块在任何网络条件下都持续
live。

### 4.2 H716 联动

-   H716 继续使用 M6.1.2。
-   用户确认 Bridge 0.1.5 后台启动后，设备自动联网并刷新。
-   本轮没有烧录固件、擦除 Flash、修改分区表或重新配对。
-   M6.1.2 的 SPIFFS
    首次初始化、在线数据、五小时重置倒计时和物理断电后的离线缓存恢复结论，继续继承
    V0.24；本轮没有重新执行这些固件验收。

## 5. GitHub TLS 与代理排查

### 5.1 现场故障表现

Bridge 的 GitHub 仓库接口曾返回：

-   `data.state = unavailable`
-   `GitHub TLS connection failed`

同一 Snapshot 中，`codex.usage` 另有
`Account read or validation failed: ValueError: missing completed daily bucket`。该
Usage 问题与 GitHub TLS 故障是不同问题，不应混为一谈。

### 5.2 已核实的代理环境

用户检查到：

-   `HTTP_PROXY`：进程和用户级均为 `http://127.0.0.1:6789`
-   `HTTPS_PROXY`：进程和用户级均为 `http://127.0.0.1:6789`
-   `NO_PROXY`：`localhost,127.0.0.1,::1`
-   本机 6789 端口存在监听，进程为 `ninja-mihomo`
-   `Test-NetConnection 127.0.0.1 -Port 6789` 返回 `True`

### 5.3 Bridge 虚拟环境中的直接验证

使用 Bridge 0.1.5 自己的 `.venv\Scripts\python.exe` 执行测试：

-   Python：Bridge 0.1.5 发布目录中的虚拟环境解释器
-   truststore：`0.10.5`
-   `urllib.request.getproxies()` 返回 HTTP、HTTPS 均指向
    `http://127.0.0.1:6789`
-   请求 `https://api.github.com/users/yapengfan/repos?per_page=100`
    返回 `HTTP: 200`
-   返回 2 个公开仓库：`ai-discussion-room`（JavaScript）和
    `Nivea-3D`（Python）

用户随后确认 GitHub 已恢复。

### 5.4 尚未确认的事项

以上结果证明在该次测试时，Bridge 虚拟环境能够通过本机代理访问 GitHub API
并完成 TLS
请求；但不能据此认定后台任务在所有启动时序下都稳定继承代理环境，也不能确定此前间歇性
TLS 失败的根因。

后续应观察后台运行状态下 GitHub
的持续可用性，重点核对代理进程启动时序、用户环境变量继承、网络切换后的重试行为及
TLS 错误分类。不得通过关闭证书验证来规避问题。

## 6. Usage 数据口径

-   `codex.usage` 仍可能因上游缺少已完成自然日桶而返回 `no_data`。
-   现场错误为 `missing completed daily bucket`。
-   继续遵循严格口径 `assumeMissingZero = false`。
-   不得为了让页面显示数字而将缺失日桶补零；未知数据继续保持未知。
-   该问题与 Bridge 后台运行和 GitHub TLS 无直接等价关系，应独立跟踪。

## 7. 当前状态矩阵

  -------------------------------------------------------------------------------------------------
  项目                           状态                    说明
  ------------------------------ ----------------------- ------------------------------------------
  Bridge 0.1.5 ZIP SHA-256 校验  PASS                    用户现场复核一致

  Bridge 0.1.5 解包与 setup      PASS                    `Setup complete.`

  可信热点连接后的 CheckOnly     PASS                    配置、密钥、网络绑定、端口和依赖预检通过

  当前用户后台任务安装           PASS                    安装命令成功

  当前会话后台启动与单实例       PASS                    Status 显示 Running、Enabled、Instances 1

  后台日志创建子进程             PASS                    `launcher-start`、`child-started`

  Bridge 0.1.5 health 与鉴权     PASS                    现场读取成功
  Snapshot                                               

  H716 自动联网与刷新            PASS                    用户现场确认

  隔离环境异常恢复               PASS                    118.769 秒恢复；仅作为隔离测试证据

  真实注销再登录自动启动         PENDING                 尚未现场验收

  正式环境注入崩溃后的自动恢复   PENDING                 尚未在正式实例执行故障注入

  GitHub API 通过 Bridge         PASS                    本轮直接请求 HTTP 200
  虚拟环境代理访问                                       

  GitHub 间歇性 TLS 故障根因     PENDING                 曾 unavailable，后恢复，根因未确认

  Codex Usage 完整日桶           PENDING                 上游缺少已完成日桶，保持 no_data

  H716 固件 M6.1.2               PASS（继承 V0.24）      本轮未重新烧录

  NEWS / FOCUS / NIVEA 后续功能  PENDING                 NEWS 按用户决定暂缓
  -------------------------------------------------------------------------------------------------

## 8. 下一步建议与操作边界

1.  **先完成 Bridge 0.1.5
    的现场验收收尾**：在合适时机保存工作并执行一次正常 Windows
    注销、重新登录；随后检查
    `Manage-NiveaBridge.cmd Status`、`background.log`、Bridge
    health/Snapshot 和 H716 刷新。任务要求用户处于登录状态。
2.  **观察 GitHub 稳定性**：不更换或强制固定代理节点；记录发生
    unavailable 时的时间、代理监听状态、后台日志与 GitHub
    错误。先定位后台进程的代理环境和网络恢复时序，再决定是否修改实现。
3.  **保留安全边界**：可信 WLAN 未就绪时不开放 LAN；不关闭 TLS
    证书验证；不把配对密钥或 GitHub Token 写入固件或普通日志。
4.  **保持固件不动**：当前没有为了 Bridge 0.1.5 而重新烧录 M6.1.2
    的必要。
5.  **NEWS 暂缓**：先完成后台运行可靠性观察，再由用户决定何时恢复 NEWS
    技术方案；FOCUS 和 NIVEA 后续功能也不在本轮扩展。
6.  **版本管理**：本文件是 V0.25 增量基线。后续修改应继承 V0.25，不覆盖
    V0.24；未经用户确认，不擅自创建或占用下一个版本号。

------------------------------------------------------------------------

## 9. 新对话交接摘要

继续"基于 ESP-32 的 AI 生态 / Nivea Ink"项目，以
**Nivea-Ink-Project-Baseline-V0.25** 为最新基线，继承 V0.24
及此前所有固件和协议记录。

当前设备为 LILYGO T5-4.7-S3 H716，固件保持 M6.1.2；Windows Bridge 已从
0.1.4 切换到 0.1.5，安装为当前用户后台任务。发布 ZIP SHA-256
已由用户现场验证。后台任务当前会话启动、单实例运行、Bridge
health/Snapshot 和 H716 自动联网刷新均已确认。

下一步优先完成真实 Windows
注销再登录后的任务启动验收，并观察正式后台运行时 GitHub TLS
稳定性。GitHub 曾短暂 unavailable；Bridge 虚拟环境使用 truststore 0.10.5
和本机 Mihomo 代理 `127.0.0.1:6789` 直接请求 GitHub API 得到 HTTP
200，用户随后确认恢复，但间歇性故障根因未确认。隔离环境异常恢复测试
PASS，不等于正式实例已完成崩溃恢复验收。

Codex Usage 因上游缺少已完成日桶继续为 `no_data`，不补零。NEWS
按用户决定暂缓。当前不需要重新烧录固件，不要擅自生成下一版本基线；任何后续代码任务先检查现有源码、发布包和基线，再制定最小改动方案。
