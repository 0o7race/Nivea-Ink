# Nivea Ink 项目增量基线 V0.36

日期 2026-12-05，北京时间。直接承接 V0.35，纳入 FOCUS-01B 软件候选。V0.33 继续为弃用版本。V0.35 完整保留既有功能、架构、实机证据及部署身份缺口，本增量更新 FOCUS 和候选身份。

## 工程身份

- 唯一产品固件工作副本仍为项目根目录下的 `work/cal-event-01/firmware`。
- 固件血缘在 V0.35 之后延伸为 `M8.7-01 → CAL-EVENT-01 → FOCUS-01B`。候选 Git 提交 `d4c94564e72d8baf52312c5b95fd86ef92d10d07`，父提交 `71373cf74399a42edd650bd290febcef2068075a`。
- 候选发布在项目根目录下的 `outputs/FOCUS-01B`。应用 `H716-FOCUS-01B-app.bin` 为 3,106,096 B，SHA-256 为 `edc002cee79b68f6bcbcc383254114afbebfd5716c49a1aca1e2349082ee96ab`。app0 容量 6,553,600 B，余量 3,447,504 B。
- FOCUS 源码、软件专项和 H716 clean build 为 **PASS**。刷写、实体 Flash 断电恢复、实屏验收为 **PENDING**。当前实机镜像与 Bridge 部署身份仍按 V0.35 的证据记录。

## FOCUS 新增能力与决策

LIFE / FOCUS 已具备 25、45、60、90 分钟专注，默认 45 分钟。可开始、暂停、继续及提前结束。每第四个自然完成的专注轮进入 15 分钟长休，其余进入 5 分钟短休。休息可开始、暂停、继续及跳过。阶段结束后由用户确认，进入下一阶段仍需手动启动。提前结束计入当日有效专注时间，不增加完成轮数。轮次循环跨日连续，当日统计按 PCF8563 本地午夜切换。

会话由应用持有并使用单调时钟，跨页面持续运行。显示为整分钟，状态转换或到时立即请求现有刷新路径，服从整屏清除与刷新保护。重启使用独立的 `nivea-focus/state1` 版本化单条 CRC32 NVS 记录。运行中遇到 RTC 无效、检查点无有效时间或 RTC 回拨进入手动恢复状态。持久化限于有意义的状态转换。

## 既有能力与后续

- CAL-EVENT-01 的月格、选中日、翻页、全天跨日、运行期缓存及 TODAY 一致性保留 V0.35 已记录的实机功能 PASS。
- WORK、Quota、Usage、Feed、Music、GitHub、天气、NEWS、NIVEA 静态页和 SYSTEM 继承原主线。Bridge、公共 V1.0、配对、分区、既有缓存及回退材料继续按 V0.35 管理。
- 下一步做 FOCUS 专项实机验收，再评估 NIVEA 动作。继续按需补齐 NEWS 目标字形、SYSTEM 细节、版本标识、模拟器与长期稳定性证据。COLLECTION、手机 Calendar 与 NEWS 翻译维持暂缓。

验收结果和构建证据见 `outputs/FOCUS-01B/FOCUS-01B-Verification.md`。断电边界及机上步骤见同目录 `FOCUS-01B-NVS-Recovery.md`。
