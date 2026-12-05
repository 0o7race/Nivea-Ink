# NIVEA-02 · 静态立绘轮换与页面整合验收

2026-12-05 · 软件回归 PASS · H716 新候选实屏 PENDING

## 已完成

- NIVEA-02 从 CAL-EVENT-01 的 FOCUS-01B 提交 `d4c94564e72d8baf52312c5b95fd86ef92d10d07` 继续开发。交付源码 ZIP 收录该父提交、当前工作树的全部固件源码及四张母版。改动在原工作副本，未提交 Git。
- 移除 LIFE 独立 NIVEA 路由与绘制。共 13 页，WORK / LIFE / SYSTEM 分别为 4 / 4 / 5 页。LIFE 顺序为 TODAY、CALENDAR、FOCUS、NEWS。FOCUS 保留原实现和操作。
- WORK / OVERVIEW 在原角色区域显示日常待机、温柔招呼、展翼、回首摆尾。启动使用待机图；进入概览或已有可见数据变更时轮换，依次循环。应用先用当前图片计算帧指纹，只有原本就会提交的刷新才可切换立绘。图片变更在同一次物理提交前完成。后台轮询、帧指纹节流和全屏清除路径沿用原实现。轮换索引在 RAM，越界或无效图片回退待机。
- 用户批准两张新二维稿。四张图采用相同的无裁切画布映射、Lanczos 等比缩小和 16 阶灰度量化。日常待机和已审稿的招呼峰值分别与既有资源逐字节一致。四张 G4 及 PNG 准确往返、可重复生成。展翼图的深色翼尖离原生设备图左右边缘各约 3 px。 [审稿记录](art-candidates/README.md) · [资源清单](portraits/manifest.json) · [资源测试](portrait-test.log)

## 主机测试与逐页对照

| 项目 | 实测结果 |
| --- | --- |
| 页面路由、轮换和刷新 | 13 页、CALENDAR ↔ FOCUS、NEWS 分页通过。通过真实应用入口验证待机默认、四图循环、可见数据刷新和重新进入才轮换、重复 revision 和闲置不多提交。全屏清除的原调用顺序通过。 |
| 逐页渲染 | 13 页各做空状态、密集模型两组 960×540 对照，共 26 对。9 页逐像素相同，LIFE 四页只更新页脚页码。四张 OVERVIEW 渲染中，其余区域逐像素相同。 |
| 既有业务 | FOCUS 计时和持久化、Calendar ICS 范围接口及缓存、Calendar/TODAY 联动通过。Receiver 样本 64/64、R01–R20 全部通过，含 NEWS、Weather、GitHub、Quota/Usage、缓存、同步与鉴权相关回归。 |
| 构建 | 原工作副本和源码 ZIP 的独立解包 clean build 均通过。内部源码包 668 项文件哈希校验通过。两次 BIN 大小和布局统计相同，镜像哈希不同，因此发布以解包构建的确切 BIN 为准，未将其记为逐字节可重现。 |

[主机日志](host-test.log) · [逐页比较](page-compare.log) · [Receiver](receiver-test.log) · [FOCUS 和 Calendar 专项](focus-calendar-test.log) · [源码 ZIP 自检](source-zip-test.log) · [原工作副本构建](h716-build.log) · [解包构建](h716-unpacked-build.log)

## 资源与产物

- 每张 55,296 B，四张合计 **221,184 B**。旧版已经含待机图，新加三张的原始 G4 共 **165,888 B**。链接表确认四张位图均在 Flash 映射区。每张使用原有显示缓冲渲染，未增加独立 PSRAM 图像缓冲。
- PlatformIO 报告静态 RAM **65,028 B**，原 FOCUS-01B 报告为 65,036 B。Flash 链接用量 **3,271,361 B / 6,553,600 B**，约 49.9%，较 FOCUS-01B 增加 165,628 B。BIN 实际 **3,271,728 B**，较 FOCUS-01B 增加 165,632 B，app0 剩余 **3,281,872 B**。
- 主线改动集中在 `nivea/src/main.cpp`、`navigation.{h,cpp}`、`pages.{h,cpp}`、`resources.{h,cpp}`、`checks/host.cpp`、`assets/README.md` 和新增的 `assets/portrait-alternates.inc`、`tools/prepare_portraits.py`。无业务协议、字体或底层驱动源码修改。
- 01C 判定 **C**。按照现场明显闪烁停止两种灰阶实验，实测每模式一轮。原目录完整保留，33 项文件额外压包并验证。 [01C 归档](archives/NIVEA-GREETING-01C-C-archive.zip) · [归档校验](01C-archive-verification.log)

[应用 BIN](H716-NIVEA-02-app.bin) · [完整源码 ZIP](H716-NIVEA-02-source.zip) · [预检](NIVEA-02-PREFLIGHT.md) · [SHA-256 清单](SHA256SUMS.txt)
