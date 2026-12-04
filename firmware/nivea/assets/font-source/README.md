# Nivea M5.2 中文字体来源

随附 Adobe Source Han Sans 2.005R CN Regular 区域版原件，8,429,224 B。开发机用于生成 24 px、4-bit 灰阶字库，设备映像只链接裁切后的字形数据与索引。派生资源名为 Nivea CJK 24，随附 OFL 1.1 及版权声明。已有 Roboto 拉丁字库沿用原许可。

- 原件 SHA-256 为 e2bc8a2e7f37474b774fff8db758681ece40bb6947a90d571bce9dd60671a8e4。
- OFL 文本 SHA-256 为 fcac737e761ec63dbfbdce11030a1780161920d80315edba9c8beff1c2bac5a2。
- 生成命令为 python -B nivea/tools/prepare_cjk.py。验证命令增加 --output <空目录>，逐字节比较生成的 cjk-alpha.inc、cjk-metrics.inc、cjk-coverage.txt、cjk-metadata.json。
- 复现环境是 Python 3.12，Pillow 13.0.0（FreeType 2.14.3），fonttools 4.61.1，Pillow 使用 BASIC raster layout。
- 字符来源为 GB2312 一级 3,755 字、页面及投影固定文案、合成测试样本、m52-characters.txt 中的城市/地名/标点/假名。增加字符后重新生成。缺少要求的字形会立即报错，保留明确的故意缺字测试。
- 最终的字符和来源逐一列在 cjk-coverage.txt。中文拓展区和 emoji 等未收录字形使用局部问号。

[Adobe 2.005R](https://github.com/adobe-fonts/source-han-sans/releases/tag/2.005R) · [原始区域字体](https://github.com/adobe-fonts/source-han-sans/blob/2.005R/SubsetOTF/CN/SourceHanSansCN-Regular.otf) · [OFL 1.1](https://github.com/adobe-fonts/source-han-sans/blob/2.005R/LICENSE.txt)
