# BLE-MIGRATION-01 本地迁移记录

本分支以 `cal-event-01` 为基线，复用 `ble-poc` 的 NimBLE 分包、CRC32 与 ACK，以及 `ble-host-01` 的 Windows Transport。Bridge 默认通过 BLE 推送现有 V1 数据，保留本地 HTTP 服务供管理和诊断；固件不再启动 Wi-Fi HTTP 同步任务。

日历范围由固件的 BLE 请求特征提供当前查询，Bridge 读取查询并通过原有分包通道返回投影。日历摘要和本地用量观察通过内部传输消息交给现有投影逻辑，常规 V1 快照仍交给 Receiver 和原有缓存路径。

安装 Windows Bridge 依赖：`python -m pip install -r bridge/Bridge/requirements-windows.txt`。固件使用 `pio run -d firmware/nivea -e nivea-h716` 构建；此命令不执行烧录。

本次本地检查：H716 编译成功；模拟 BLE 分包、ACK、日历请求和 Bridge 回归测试通过。完整 Bridge 测试集中的旧版兼容性用例需要另行提供 M5.3 Receiver 可执行文件；原有 Receiver 独立测试还需要仓库未包含的完整协议样例。真实 BLE 连接、重连、数据展示和持久化由后续硬件测试验证。
