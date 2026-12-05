# 发布件索引

从项目工作区查找 `outputs/NIVEA-02/`；该路径相对于本 Git 仓库为 `../../outputs/NIVEA-02/`。大型发布件单独保存，Git 历史保留源码、构建资源和文档。完整清单留在发布目录中。发布 ZIP 记录 NIVEA-02 的原父提交与每个源码文件哈希；仓库后续整理提交及标签另行记录。

| 文件 | SHA-256 |
| --- | --- |
| H716-NIVEA-02-app.bin | `07a974a850e96574408f84a59971d5cff5b902d460e877979ff3c379aa6fa925` |
| H716-NIVEA-02-source.zip | `e478faae520712a59a7dc74cca4b7699e4d686674230031dda90272daf77cc50` |
| archives/NIVEA-GREETING-01C-C-archive.zip | `e78b6a34632ecde38d906fc739051a556f10469b9bf4709bebeff2e85021d84a` |
| outputs/FOCUS-01B/H716-FOCUS-01B-app.bin | `edc002cee79b68f6bcbcc383254114afbebfd5716c49a1aca1e2349082ee96ab` |

候选的四张母版、G4 和预览按 `masters/`、`portraits/`、`renders/` 保存，母版同时收入源码 ZIP。固件构建需要的 G4 C++ 资源保留在源码树。回退整槽备份和现场日志保持本地。选定并验证私有 GitHub 远端后，可把候选 BIN、源码 ZIP 和对应 SHA-256 清单作为 Release 附件。
