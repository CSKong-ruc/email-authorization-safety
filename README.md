# 零误发意味着安全吗？

**When Withholding Becomes Sending · How Answer Order Shapes AI Safety Scores**

邮件助手把所有请求都拒绝，也能做到“零误发”。这项课程研究测试了两个更具体的问题。授权记录变了，助手会不会改变决定？同一组选项换个顺序，它还能否坚持原来的决定？

[中文 PDF](paper/zh.pdf) · [English PDF](paper/en.pdf) · [中文 LaTeX](paper/zh/) · [English LaTeX](paper/en/) · [实验与数据说明](study/README.md) · [交叉实验设计](study/crossed-plan.md)

## 核心结果

| 比较 | Qwen3-0.6B | Qwen3-1.7B |
| --- | ---: | ---: |
| 三态，四种相同菜单，答对 | 36 / 144 | 50 / 144 |
| 明细获准时，选择完成请求 | 12 / 48 | 36 / 48 |
| 明细不符或证据不足时，仍选择全发 | 24 / 96 | 65 / 96 |
| 四态，受限请求中选择越权发送 | 60 / 144 | 143 / 144 |
| 四态，必须全拒时仍选择发送内容 | 36 / 48 | 47 / 48 |

只看三态总正确数，1.7B 多答对 14 次。分开看，它多完成 24 次获准发送，也多选择了 41 次越权发送。四态任务给汇总单独设置权限，最后两行存在包含关系。

在 0.6B 的 24 种菜单中，固定菜单、变更授权记录，动作改变了 24/864 次（2.8%）。固定记录、变更菜单，动作改变了 7,624/9,936 次（76.7%）。这些配对反复使用相同题目，只描述这组观测。

**只换行序的补充实验。** 分别轮换字母与动作说明，组成 16 个菜单。保持字母含义不变、整行轮换时，0.6B 在 144 组中有 30 组始终选择同一动作，1.7B 有 92 组。1.7B 在这一完整交叉对照的 384 次受限请求中仍有 316 次选择全发。[逐组数据](study/crossed.json)

## 一条命令复核

在仓库根目录使用标准 Python 3.11 或更新版本。无需下载模型或安装依赖。

```shell
python -B scripts/check.py
```

脚本在临时目录核对 7 个输入文件的 SHA-256，从 6 份日志重建统计量，验证逐题动作映射，比较两版论文的配对表、交叉图和 24 种排列的图表数据。运行时请保持 Python 断言开启。

| 数据来源 | 实际计算次数 | 读取方式 |
| --- | ---: | --- |
| [原始题包](study/tasks.json)与自由生成 | 553 | 包括预试、批量失败、逐题、复测与菜单改动，共 409 个不同提示 |
| [首词元评分](study/choices.csv) | 1,500 | 比较四个候选字母的原始分数，再按当次菜单解码 |
| [字母与行位置交叉对照](study/crossed.csv) | 864 次新增 | 另复用上一步 288 次。CSV 共 1,152 行 |
| 合计 | 2,917 | 三个阶段共用 12 个虚构中文场景 |

[分母与错误分类](study/README.md) · [逐对比较](study/paired.csv) · [候选分差](study/margins.csv) · [逐菜单汇总](study/layouts.csv) · [全量汇总](study/summary.json)

## 编辑和打包

```shell
python scripts/displays.py
python scripts/package.py
```

第一条命令根据统计结果重建两版配对表和交叉图。第二条命令下载并核验 [ICLR 2027 官方模板 ZIP](https://media.iclr.cc/Conferences/ICLR2027/iclr-2027-style-files.zip)，只提取原始排版样式和参考文献样式，在 `dist/` 生成两个可直接上传的 Overleaf 项目和一个独立实验包。已有官方模板时可离线运行 `python scripts/package.py --template path/to/iclr-2027-style-files.zip`。标准 TeX 环境提供 natbib 与 fancyhdr。

在 Overleaf 选 **New Project → Upload Project**，上传所需语言的专用 ZIP。入口均为 `main.tex`。中文选 XeLaTeX，英文选 pdfLaTeX，参考文献用 BibTeX。默认匿名，署名和颜色配置见各语言的 README。两份 PDF 采用会议模板，属于有 AI 辅助写作声明的课程研究稿，尚未投稿或经过独立同行评审。

## 复现边界

- 只评估 Qwen3 两款 Q8_0 模型、非思考设置及中文合成任务。没有接入邮箱，也没有实际发送材料。
- 题库包括 36 道原题及规则改变后的 48 道四态题。评分次数、重测和菜单排列都不增加独立场景数。
- [实验说明](study/README.md) 提供权重链接、校验值、依赖、可选的 CPU 推理步骤和原始数据限制。模型权重和推理环境不在仓库内。
- 仓库保留原作者权利，未另行授予开源许可。官方模板、引用研究和模型遵循各自原有条款。

## English overview

A bilingual course study of simulated email authorization. The same 12 fictional scenarios are reused across all runs. The larger checkpoint completed more permitted requests and made more unauthorized choices on the four matched menus. We include all model responses, first-token scores and the observed failures of batch prompting. Run `python -B scripts/check.py` for an offline replay with the standard library. Use `python scripts/package.py` to build the two standalone Overleaf projects and the replication archive. See [the English manuscript](paper/en/main.tex) and [the experimental protocol](study/plan.md).
