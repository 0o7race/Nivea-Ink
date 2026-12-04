# Windows 登录启动与后台管理

## 首次切换

1. 用原 Windows 用户将 0.1.9 解压到固定新目录，在其中的 Bridge 目录运行 setup.bat。此步可在 0.1.8 继续服务时完成。沿用原设置、可信网络、端口及 runtimeDirectory。
2. 计划切换时，从 **0.1.8 原目录**运行 Uninstall-Background.cmd，正常停止并移除旧目录的自启任务。管理器核对任务归属，仅 Stop 会保留旧任务注册，导致新目录无法安装同名任务。若旧版为手动前台模式，从旧目录运行 Start-NiveaBridge.cmd -Stop。
3. 连接可信网络，从 **0.1.9 新目录**执行 Start-NiveaBridge.cmd -CheckOnly。通过后执行 Install-Background.cmd，再运行 Manage-NiveaBridge.cmd Start 和 Manage-NiveaBridge.cmd Status。用已有配对检验 health 的版本和 H716 的 WORK / OVERVIEW。
4. 回退时从 **0.1.9 目录**运行 Uninstall-Background.cmd，从 **0.1.8 目录**运行 Install-Background.cmd 和 Manage-NiveaBridge.cmd Start。若新版本预检即失败，直接从旧目录恢复任务即可。以上操作保留本地配对和用户配置。

## 日常命令

从安装目录执行。管理入口支持 Windows PowerShell 5.1；可直接运行 CMD，或使用 `powershell -NoProfile -File .\Manage-NiveaBridge.ps1 Status`。

| 操作 | 命令 | 效果 |
|---|---|---|
| 安装 | Install-Background.cmd | 为当前用户创建一个任务；同目录重复安装识别已有任务 |
| 状态 | Manage-NiveaBridge.cmd Status | 显示计划任务状态、是否启用、实例数、最近运行时间和结果 |
| 开始或恢复 | Manage-NiveaBridge.cmd Start | 启用登录启动及恢复触发，立即请求运行 |
| 正常停止 | Manage-NiveaBridge.cmd Stop | 暂停任务并通知 Bridge 正常退出。暂停跨登录保留，直到执行 Start |
| 重新启动 | Manage-NiveaBridge.cmd Restart | 顺序完成正常停止与重新启动 |
| 卸载 | Uninstall-Background.cmd | 停止后删除本用户的任务，保留软件、配置、日志及配对文件 |

选择 Stop 时，后台恢复一并暂停，可避免刚停止的服务被补启动。前台手动模式继续使用原 Start-NiveaBridge.cmd 和同目录的 -Stop。后台模式请使用 Manage 入口。移动安装位置或回退前，先从当前目录卸载任务，再从目标目录启动或安装。若身份、可信接口、IP 和端口沿用原配置，H716 可使用已有配对。

## 运行与恢复

- 任务名包含当前用户 SID，可在任务计划程序库查看。动作使用发布目录 .venv 中的 pythonw.exe，无窗口创建原 PowerShell 启动器和 Bridge 子进程。用户需处于登录状态。交互式令牌支持同用户 DPAPI 和桌面媒体会话。[Microsoft 任务安全上下文](https://learn.microsoft.com/en-us/windows/win32/taskschd/security-contexts-for-running-tasks)
- 同一任务的重复触发设置为 IgnoreNew。启动器另有目录级互斥锁、私有 IPv4 绑定检查和实际端口预检。保存的可信 WLAN 尚未就绪时，每 30 秒重新检查。等待期间没有 LAN 监听。运行中约每 30 秒复查同一受信地址；发生变化后关闭该子进程，等待重新建立可信绑定。
- 异常退出向计划程序返回非零。任务配置了一分钟间隔、最多十次的失败重试，另有同一个任务的两分钟触发作为补充。这样即便本机未重放一次按需启动的失败动作，后续触发也能重新启动。实际恢复时间受系统休眠、负载及登录状态影响。[Microsoft 失败重试设置](https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-restartonfailure-settingstype-element)
- 配置变更请用 Restart 重新加载。后台任务继承 Windows 为登录用户提供的环境；仅在某个前台终端临时设置的可选 GitHub Token 不会自动出现在新登录任务中。公开仓库模式无需 Token。请保持既有安全凭据管理方式。

## 诊断

默认日志位于 `%LOCALAPPDATA%\NiveaInk\Bridge\logs\background.log`。使用自定义 -Settings 时，日志位于该文件同目录的 logs 内。单文件上限 128 KiB，保留三个轮转文件。日志仅写启动、退出码和固定错误类别。

| 记录 | 如何处理 |
|---|---|
| waiting-wlan / wlan-changed | 核对本人热点、保存的 WLAN 名称和接口。可信条件恢复后重试 |
| port-in-use | 从对应安装目录核对并正常停止占用端口的旧 Bridge |
| pairing-unavailable / startup-failed | 使用同一 Windows 用户运行 -CheckOnly，核对 runtimeDirectory、DPAPI 文件及设置 |
| cli-unavailable | 核对本用户可发现的 codex.cmd 或 codex.exe |
| child-exited / launcher-exit code=1 | 查看下一次 launcher-start。持续失败时先 Stop，再运行前台预检 |
| child-started | 表示子进程已创建。用已有认证的 health、Snapshot 和 H716 实际刷新验证数据链路 |

如果注册被本机策略拒绝，请保留提示并使用既有前台入口。真实注销登录和正式 H716 联动需要在计划切换时验收。测试脚本 test-background.ps1 使用独立临时任务、随机回环端口及一次性 DPAPI 材料；传 -Direct 可单独验证无窗口启动器。
