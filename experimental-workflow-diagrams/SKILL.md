---
name: experimental-workflow-diagrams
description: Convert supplied experimental apparatus and research workflows into editable diagrams with verified connection ports, direction, workflow steps, and traceable sources.
---

# 实验装置与技术路线图

读 `/input/case.json`、`task.md`、实际装置/步骤资料、原图及 `output_contract`。先识别是装置接线、技术路线还是局部修改。保留案例要求的尺寸、图层、部件识别标签和单位。

1. **装置图**先从材料独立列出必须出现的部件、端口、连接、数值和图例，完成后逐项与交付图对照。连接表写起点部件及端口、终点部件及端口、介质/信号、方向、来源页或步骤。控制线、测量信号与物流用文字和不同线型区分。仪器条件、数量和尺寸原样核对。输入缺失的端口和管路写入待核项。
2. **技术路线**先从材料提取实际先后关系，再安排阶段、输入、方法、输出与可证实的分支。并行分支与依赖关系可由读者从箭头读出。若材料指定合流或反馈，分别保留各分支在原流程的位置。图内步骤号与原材料逐一对应。
3. **已有图的局部修订**先定位原图可编辑对象与有意调整的范围。按真实前后值实施变更并复查共享部件、接线、图例和指向。说明原文件中无法辨认或无法独立编辑的部分。

用 Python 3.10+ 标准库脚本从装置计划生成 SVG。连接默认走避开部件的水平/垂直折线，可按 [接口示例](references/example.md) 指定端口、拐点和标注位置。核对 `routing_checks` 后打开预览检查线与线之间的交叉、相邻标签和真实连接点。遇到拥挤时调整部件间距或为指定线提供拐点。需要保留原图则用 `--original-svg` 逐对象改动。

~~~bash
python3 -B /skills/weekly-skill/scripts/diagram.py /app/work/apparatus.json --out /app/output
~~~

按环境提供的 SVG 工具导出实际 PNG/PDF，例如 `inkscape figure.svg --export-filename=figure.pdf`。查看目标尺寸预览，核对端口对应、起终方向、跨线阅读、步骤、单位、图例、字体和裁切。按原 `output_contract` 交付可编辑源、实际预览和 `result.json`，带案例/材料 ID、元素证据、连接或步骤清单、实际编辑记录及状态与不确定性。
