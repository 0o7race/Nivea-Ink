# Nivea Ink 项目基线 V0.19

2026-12-02。继承 V0.18 对 M5.3 固件、真实数据联动和四语言实机的记录。本增量记录 Bridge 0.1.2 Windows 启动器修订。

## Windows 正式发布

V0.18 的现场 GUID 修补已正式合入独立源码 ZIP。旧 ZIP 用带花括号的字符串与 System.Guid 直接比较，Windows PowerShell 5.1 上返回 False。新版规范化两侧类型并拒绝无效 GUID，可信 WLAN、接口状态、配置文件及私有 IPv4 条件沿用。当前机器的真实 WLAN 通过临时端口预检。

Windows 启动器兼容 PATH 上的 codex.cmd、用户 npm 全局目录的 codex.cmd 和 PATH 上的 codex.exe。npm 包装器与原生入口都通过真实 App Server 请求和本机 HTTP 回环。异常退出、启动失败和超时通过模拟测试。可信 WLAN、Loopback、端口冲突、重复启动、Bearer health/Snapshot 和正常停止均已验证，DPAPI 预检使用独立合成材料。

## 验收和数据口径

- 主机回归 PASS。原有与新增 Bridge 测试 24/24，V1.0 协议 55/55，wire-to-firmware 已执行。发布源码 ZIP 从独立目录解包测试，并通过新建 Windows Python 环境的依赖安装与回归。
- Windows 实际环境 PASS。PowerShell 5.1.26100.7462，npm Codex CLI 0.172.0。Quota、Feed、Windows Music 的真实回环通过。
- 日常设置继续采用 assumeMissingZero = false。真实 Usage 因缺完整日桶保持 no_data，今日未知为 null，UTC+8 显示继续沿用 M5.3。账户日桶的权威时区待证。
- 该 Bridge 发布包与 H716 的现场联动 PENDING。V0.18 已记录的固件与设备验收结果继续有效。

发布文件：Nivea-Bridge-0.1.2-Windows-Fix.zip，74,144 B。SHA-256 为 `1a2b9452229a1d9ddafa21173161899df750e92bef53005ad1668254077c6ea3`。交付目录为项目工作区 outputs/Bridge-0.1.2-Windows-Fix-2026-12-02。原 M5.2 与 M5.3 包及 V0.18 基线均已复核。
