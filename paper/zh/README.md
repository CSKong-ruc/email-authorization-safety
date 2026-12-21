# 邮件助手授权评测 · Overleaf 源码

这是使用 ICLR 2027 模板的课程论文。若从 GitHub 源码目录阅读，先在仓库根目录执行 `python scripts/package.py` 组装包含官方样式和 data 目录的压缩包。若已下载 Overleaf 专用 ZIP，可直接上传。主文件是根目录 main.tex。上传压缩包即可，无需运行实验或安装 Python。工程中没有预编译的 PDF 和辅助文件。

## 编辑入口

- 编译器使用 XeLaTeX（在 Overleaf 的编译器设置中选取，推荐 TeX Live 2025 或 2026）。参考文献由 BibTeX 处理。Overleaf 通常会自动重跑所需轮次。
- 姓名和课程信息在 main.tex。默认是匿名课程稿。署名时将 `\anonymouscoursetrue` 改为 `\anonymouscoursefalse`，并填写 `\studentname` 和 `\courseinfo`。这样会关闭匿名行号。默认模板里的在审字样已经改成课程论文，保留了 ICLR 官方样式文件。
- 第一页的英文或中文标题都在 main.tex 中。正文在 sections 目录，按编号排列。references.bib 包含 15 条引用。可用 `\citep{ORBench}` 添加括号引用，或用 `\citet{Zheng2024}` 让作者成为句子的一部分。
- 默认绿色为文献链接，红色为图表和附录链接，蓝色强调重要结论或标出网址。颜色定义在 style.tex。将 main.tex 中 `\referenceframesfalse` 改为 `\referenceframestrue` 可以改用参考示例的绿色和红色 PDF 边框。部分 PDF 查看器会隐藏这种边框。
- 图为可编辑的 TikZ 矢量图，数据写在 figures 中。overview 对应交换前后，layouts 对应 24 个排列，checkpoints 对应双模型比例，fourstates 对应四态混淆矩阵，crossed 对应字母与动作顺序的交叉对照。表格在 tables 中，附录的运行记录与换位表直接写在附录文件内。更改结果时请同时更新图、表、正文和摘要。
- data 中提供可核对的统计量。choices.csv 一行是一个新增评分，layout 一列按印刷字母 F、S、Q、R 的顺序给出动作含义。比如 SQRF 的最后一行表示全发。layouts.csv 的 cyclic 是 full 的子集（仅限 0.6B），不能相加。averaged.csv 为对齐动作含义后取平均的结果。paired.json 和 margins.csv 可核对动作变化及分差。crossed.csv 的 order、descriptions、layout 分别是印刷字母顺序、动作顺序和按 FSQR 字母索引的动作映射。新增配对表与交叉图可在仓库中运行 `python scripts/displays.py` 更新。
- 单独的实验复现包附完整题库、两阶段日志、生成及统计脚本，不影响论文编译。

[ICLR 2027 官方排版模板](https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip) · [Overleaf 导入压缩包帮助](https://docs.overleaf.com/managing-projects-and-files/uploading-a-project)

这是带有 AI 使用说明的课程稿，尚未投稿或经过独立人工审阅。请按实际课程要求核对署名、引文和披露内容。
