# Nivea Ink 项目增量基线 V0.37

日期 2026-12-05，北京时间。直接承接 V0.36。历史版本继续分别存档。

## FOCUS-01B 结项

- **实机验收 PASS，用户确认。** 软件专项、H716 clean build、应用刷写、逐字节读回和复位启动均通过。
- H716 当前确认应用为 **FOCUS-01B**，app0 0x10000。镜像 H716-FOCUS-01B-app.bin 长 3,106,096 B，SHA-256 为 `edc002cee79b68f6bcbcc383254114afbebfd5716c49a1aca1e2349082ee96ab`。
- 固件继续从 `work/cal-event-01/firmware` 单一主线增量开发，当前固件发布提交为 `d4c94564e72d8baf52312c5b95fd86ef92d10d07`。应用级回退件为已与刷写前实机匹配的 CAL-EVENT-01 BIN。
- FOCUS 的计时、短休与长休、手动阶段确认、今日统计和 NVS 恢复设计见 V0.36。实机故障注入、断电专项与长期运行测量按独立证据记录。现有模块与 Bridge 部署身份沿用此前基线的证据口径。

## 下一阶段 · NIVEA 动作系统前期设计

以现有 NIVEA 静态页及立绘为基础，先确定设备端动作优先级、交互触发和状态切换、帧资源格式与存储预算、电子纸刷新节奏和静态回退方案，产出待审设计。

详细测试、刷写和启动日志保存在项目 `outputs/FOCUS-01B-Acceptance/`。[FOCUS 实机验收档案](C:/Users/menji/Documents/Codex/2026-11-28/files-pasted-by-the-user-nivea/outputs/FOCUS-01B-Acceptance/FOCUS-01B-H716-ACCEPTANCE.md)
