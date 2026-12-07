# Windows BLE Transport (`ble_transport`)

面向 Nivea Ink Windows Bridge 的独立 BLE 传输模块，沿用 `BLE-POC-01` 协议规范（Service UUID `4e495645-4100-4000-8000-000000000001`、16 字节分包头、CRC32、ACK Notify），不修改现有 Bridge 调度与 V1.0 数据协议。

## 依赖安装

```powershell
python -m pip install -r bridge/Bridge/ble_transport/requirements.txt
```

## 快速使用

```python
from ble_transport import BleTransport, TransportConfig

tx = BleTransport(TransportConfig(auto_reconnect=True))
status = tx.connect()
print(status)

ack = tx.send({
    "type": "codex.quota",
    "schemaVersion": 1,
    "source": "computer",
    "updatedAt": "2026-12-07T15:00:00Z",
    "data": {
        "fiveHour": {"remainingPercent": 80, "resetAt": "2026-12-07T18:00:00Z"},
        "weekly": {"remainingPercent": 60, "resetAt": "2026-12-10T09:00:00Z"},
    },
})
print(ack)

# 查询状态 / 主动重连 / 主动断开
print(tx.connection_status)
tx.reconnect()
tx.disconnect()
tx.close()
```

## 主要接口

- `connect(timeout=None) -> ConnectionStatus`：按 Service UUID 扫描 H716、建连并订阅 ACK Notify。
- `disconnect() -> None`：主动断开并暂停自动重连。
- `reconnect(timeout=None) -> ConnectionStatus`：强制重新建立 BLE 连接。
- `send(payload, timeout=None) -> AckResult`：线程安全发送 `dict` / `list` / JSON `str` / `bytes`，按 MTU 分包并等待对应 `msgId` 的 ACK（含 CRC32 与超时校验）。
- `connection_status -> ConnectionStatus`：只读连接状态快照（`state`、`connected`、`device_name`、`device_address`、`mtu_size`、`last_error`、`reconnect_attempts`、`messages_sent` 等）。
- `close() -> None`：断开连接并停止后台 `asyncio` 事件循环线程，适合长期驻留进程退出清理。

## 正式 Bridge 集成

Bridge 启动后由 `ble_publisher.py` 连接设备并周期发送已采集的数据。固件广播名称为 `Nivea-Ink`；服务和分包 UUID 保持 BLE-POC-01 的定义。设备额外提供只读的日历请求特征 `4e495645-4100-4000-8000-000000000004`，Bridge 读取请求后发送对应范围结果。

本地 HTTP 服务继续为管理和诊断提供接口。H716 的同步数据由 BLE 提供。
