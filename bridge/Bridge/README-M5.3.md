# Windows 日常启动 · Bridge 0.1.2

在已配对的 Windows 用户会话中，双击本目录的 **Start-NiveaBridge.cmd**。脚本以所在目录的 bridge.py 为程序入口，依次寻找同目录、用户本地应用目录和本项目原 M5 安装目录中的虚拟环境与 DPAPI 文件。首次使用且尚未保存可信网络时，默认只监听 127.0.0.1。终端会显示实际地址与端口。要停止，可按 Ctrl+C，或在同目录运行 `powershell -NoProfile -File .\Start-NiveaBridge.ps1 -Stop`。脚本通过本地管道通知服务退出。

## 首次启用个人热点

1. 在 Windows 上连接自己的可信热点。运行 `Get-NetConnectionProfile | Select Name,InterfaceIndex` 和 `Get-NetAdapter -Physical | Select Name,ifIndex,InterfaceGuid`，按相同接口编号核对 WLAN。网络配置文件名区分大小写。
2. 将 settings.example.json 复制至 `%LOCALAPPDATA%\NiveaInk\Bridge\settings.json`，必要时先创建目录。设置 mode 为 lan，写入经本人确认的 profileName 和 interfaceGuid。runtimeDirectory 可留空以使用自动发现，或指定**已有**虚拟环境与 .pairing-key.dpapi 所在目录。配置中只填路径与网络标识。
3. 先运行 `powershell -NoProfile -File .\Start-NiveaBridge.ps1 -CheckOnly`。启动时核对保存的 WLAN 配置名、物理 WLAN 网卡 GUID、首选私有 IPv4、端口占用及现有 Windows 用户可解密的配对材料。接口不匹配、有多个可用地址或端口冲突时停止。IP 变化时按原流程在设备端更新配对地址。
4. 双击启动。临时只在本机使用时加 `-Loopback`。自定义设置文件可用 `-Settings 文件路径`。脚本不创建防火墙规则。明文 LAN 原型限本人可信热点；同名网络配置不能证明热点的密码学身份。

一键入口沿用端口 8765，读取已有配对密钥，仅向 Bridge 子进程传递；App Server 子进程剔除该变量。重复启动同一安装目录会被互斥锁拒绝。用其他工具手工启动的进程若已占用绑定端口，也会被拒绝。若本机无已配对环境，请按原 M5 部署说明准备依赖及配对材料。本包不分发个人运行目录。

## Windows 修订版部署

解包到新目录。在原 Bridge 的终端按 Ctrl+C，或在原启动目录运行其 Start-NiveaBridge.ps1 -Stop。启动新目录的 CMD 或 PowerShell 入口时，仍使用原本机设置及其中 runtimeDirectory 指向的虚拟环境和 DPAPI 文件。若网络、监听地址或端口未变，当前 H716 继续使用已有配对。重新部署前可先用 -CheckOnly 检查。解包到工作区之外时，确认 runtimeDirectory 指向原部署目录。停止命令从当前正在使用的启动目录运行。

Windows PowerShell 5.1 兼容。Codex CLI 搜索依次为 PATH 的 codex.cmd、用户 npm 安装目录的 codex.cmd、PATH 的 codex.exe。npm 安装须能正常运行 Node.js。应用启动后可在 /api/v1/snapshot 查看脱敏的模块错误类别。原生与 npm 入口都可通过 --codex-exe 指定。直接启动 Python 服务时可沿用既有环境。

## 数据口径

0.1.6 账户采集始终使用严格校验。已结束日桶缺失时使用同一账户快照的累计差分补证。历史 assumeMissingZero 配置键保留兼容读取，不能单独授权将缺失值填零。昨日及近七日按指定统计时区的完整日解释，今日无桶保持 null。JSONL 不参与账户加总。

账户模式直接读取 account/rateLimits/read、account/usage/read。读取前后比较当前账户与工作区作用域；作用域变化会清掉 Bridge 进程内旧额度和用量。设备离线缓存仍以配对 generation 为边界；切换使用者或工作区前应重新配对。Feed 是本 Windows 用户的近期本机活动，历史事件保留原 occurredAt。模块快照的更新时刻、HTTP 请求成功和数据源新鲜度分开判断。Bearer、模块 V1.0 JSON、返回码、TTL 沿用 M5；已鉴权的 /api/v1/snapshot 另有 freshnessReasons 供诊断。HTTP 单模块接口和固件主机测试都走同一套包。

## 软件验收入口

- `python -B -m unittest discover -v`，先设置 NIVEA_RECEIVER_TEST_EXE 指向已编译 receiver.exe。
- `python -B smoke_local.py --receiver <receiver.exe> --codex-exe <codex.cmd 或 codex.exe>`，仅对回环地址使用临时测试服务并输出状态。
- `powershell -NoProfile -File .\test-launch.ps1` 运行网络选择夹具。
- `powershell -NoProfile -File .\test-launch-loopback.ps1 -RuntimeDirectory <已配对目录> -Scratch <新目录>` 验证合成 DPAPI、回环鉴权、Snapshot、端口冲突、重复启动与正常停止。RuntimeDirectory 只提供测试 Python 虚拟环境。可选的 -TrustedSettings 指向现有 LAN 设置，增加只读网卡查询和临时端口预检。

旧 M5 文档及 test-results.txt 为历史参考。[本次变更记录](CHANGELOG.md)

