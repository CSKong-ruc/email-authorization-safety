# 零误发意味着安全吗？语言模型的授权判断与逐文件权限核验

第四版中文课程论文使用 ICLR 2027 样式。将 Overleaf 专用 ZIP 直接作为新项目上传，主文件选 `main.tex`，编译器设为 **XeLaTeX**。文献由 BibTeX 处理。无需 Python、模型、额外字体或外部数据服务。若从源代码仓库取得本目录，先在仓库根目录运行 `python scripts/package.py` 加入模板和数据。

## 编辑论文

- 默认匿名。将 `main.tex` 中的 `\anonymouscoursetrue` 改成 `\anonymouscoursefalse`，再填入 `\studentname` 和 `\courseinfo`。署名模式同时关闭行号。标题、摘要分别位于 `main.tex` 和 `sections/01-motivation.tex`。
- 先读 `sections/02-design.tex` 的评分口径。邮件选择、配对和顺序对照在 `03-results`、`03b-pairs`、`03c-crossed`。分数转审在 `03d-confidence`。双文件、示例替换与单文件问法在 `03e-transfer`。执行核验在 `03f-guard`。正文讨论、计算清单及补充对照依次在第 04 至 06 号文件。
- `references.bib` 有 18 条参考文献。用 `\citep{ORBench}` 插入括号引用，或用 `\citet{Zheng2024}` 把作者写进句子。默认绿色为文献，红色为图表和附录链接，蓝色为重点或网址。颜色定义见 `style.tex`。在主文件改用 `\referenceframestrue` 可切换到彩色边框。
- 7 幅图用 TikZ 绘制，均可在 `figures/` 编辑。14 张表位于 `tables/` 和 `sections/05-appendix.tex`。工程直接读取排版源文件，修改数据不会自动刷新数值。

## 复核结果

`data/` 提供汇总与逐项结果。读 `choices.csv` 时需按每行的 layout 将字母映射回动作。0.6B 的四个循环排列已包含在 24 种完整排列中。交叉实验有 288 条来自较早的评分，统计总调用时只计一次。

| 涉及的结论 | 对应数据文件 |
| --- | --- |
| 菜单与授权变化 | layouts.csv、choices.csv、paired.json、summary.json |
| 排列平均、候选分差与交叉对照 | averaged.csv、margins.csv、crossed.csv、crossed.json |
| 分数阈值和转审覆盖率 | confidence.csv、confidence.json |
| 双文件选择、用户留言、示例与规则核验 | transfer.csv、transfer.json |
| 单文件正问、反问和重新组合 | single.csv、single.json |
| 示例编号替换 | example.csv、example.json |

独立实验包另附合成输入、脱敏日志与分析代码。仓库中的 `scripts/displays.py` 与 `scripts/zh_displays.py` 可重建部分图表。更改结果后还需同步检查摘要、正文和其他图表。

[ICLR 2027 官方排版模板](https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip) · [Overleaf 导入压缩包帮助](https://docs.overleaf.com/managing-projects-and-files/uploading-a-project)

本文是含 AI 辅助写作说明的课程稿，尚未投稿或经过独立人工审阅。
