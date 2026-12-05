# Nivea Ink 项目增量基线 V0.38

2026-12-05，北京时间。承接并保留 V0.37。未列出的既有产品约束和已验收范围沿用前版。

## 正式运行固件

H716 已从独立 01C 实验应用恢复 **FOCUS-01B**。app0 位于 `0x10000`，应用与已发布的 3,106,096 B 镜像逐字节一致，全槽与实验前备份一致，串口确认正式应用启动并刷新 OVERVIEW。Bridge 与协议沿用现行部署。 [恢复及预检](C:/Users/menji/Documents/Codex/2026-11-28/files-pasted-by-the-user-nivea/outputs/NIVEA-02/NIVEA-02-PREFLIGHT.md)

## 01C 能力判定与产品决策

固定人物窗和变化矩形均出现明显闪烁，**01C 判定 C**。判定限于实测的区域清白加灰阶重绘。两种模式各执行一轮后按阈值停止，保留原有完整实验数据及回退材料。现阶段产品采用静态立绘轮换，主动局部灰阶动画暂缓。 [01C 实机结果](C:/Users/menji/Documents/Codex/2026-11-28/files-pasted-by-the-user-nivea/outputs/NIVEA-GREETING-01C/hardware-run-01/NIVEA-GREETING-01C-H716-RESULT.md) · [01C 完整归档](C:/Users/menji/Documents/Codex/2026-11-28/files-pasted-by-the-user-nivea/outputs/NIVEA-02/archives/NIVEA-GREETING-01C-C-archive.zip)

## NIVEA-02 候选

唯一工作副本仍为 `work/cal-event-01/firmware`。NIVEA-02 的父提交为 FOCUS-01B `d4c94564e72d8baf52312c5b95fd86ef92d10d07`。候选源码以该父提交的工作树增量及发布 ZIP 为准。

- 页面共 13 个。移除 LIFE / NIVEA，保留 LIFE / TODAY、CALENDAR、FOCUS、NEWS。WORK 与 SYSTEM 的页面结构保持原有布局。
- WORK / OVERVIEW 原人物窗使用经过批准的日常待机、温柔招呼、展翼和回首摆尾。开机固定日常待机。只在概览重新进入或正常可见数据引起的刷新中轮换。轮换索引仅在 RAM。
- 图像为 288×384、4-bit G4，沿用既有灰阶映射和整页刷新。未增设计时调度、动画播放和配置存储。四张原始母版一并归档。
- NIVEA-02 软件回归与独立解包 clean build **PASS**；候选实机刷写与实屏验收 **PENDING**。候选应用 SHA-256 为 `07a974a850e96574408f84a59971d5cff5b902d460e877979ff3c379aa6fa925`。

下一阶段为获批后的候选 app0 刷写和实屏验收，先检查四图轮换是否完全附随正常刷新，再回归 LIFE 导航和原有业务。 [详细验收与日志入口](C:/Users/menji/Documents/Codex/2026-11-28/files-pasted-by-the-user-nivea/outputs/NIVEA-02/NIVEA-02-Verification.md)
