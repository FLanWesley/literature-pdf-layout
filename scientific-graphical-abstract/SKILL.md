---
name: scientific-graphical-abstract
description: Draw or edit one-page graphical abstracts from supplied research materials, with an evidenced finding, editable visual layers, and actual PDF and PNG exports.
---

# 图形摘要

读实际案例、论文、方法和关键数据、原图和 `output_contract`。先提取读者应该记住的一句主张，附实际页/段、图表号和比较条件。用来源核对对象、方法、观察量、方向、量纲和限制。观察性关系、实验流程与因果陈述按各自证据表达。

- 把单页组织成研究对象/问题、方法或干预、主要比较或发现。让结果占据视觉重点，保留样本或条件和比较对象。数值摘要使用来源原文，标注单位、误差范围或限定词。材料只能支持定性结论时，保留定性结论。
- 用可编辑原生文本、分组形状和可追溯关系。通过题设允许的版式、阅读顺序、留白和少量有意义的图例解释结果。真实实验图可用案例提供的图像，保存其编号、页码和裁切。如果必须编辑既有图，对照限定改动范围，记录原值、新值和定位。
- 用 [计划示例](references/example.md) 和脚本从结构化证据构图。复杂图可按要求使用环境内的其他工具，保持来源与图层。原 SVG 局部改动用 `--original-svg` 并指定 `edits`。

~~~bash
python3 -B /skills/weekly-skill/scripts/diagram.py /app/work/abstract.json --out /app/output
~~~

脚本仅依赖 Python 3.10+。优先用评测镜像提供的 SVG 渲染器。若安装了 Inkscape，用 `inkscape figure.svg --export-filename=figure.pdf`，另导出真实 PNG，按题面核对最终目标尺寸、DPI、字体可读性和裁切。在缩小尺寸和正常尺寸两次检查阅读顺序、各标签、图元与数值对应。

按实际 `output_contract` 输出 `/app/output/result.json`，包括案例/输入标识、可编辑源、实有导出件、关键主张和图元出处、任何已核验的变更、状态及不确定性。无法恢复的证据和排版限制单列。
