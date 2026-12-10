---
name: scientific-diagrams
description: Generate or edit editable research schematics from supplied relationship evidence. Use for source-bound scientific diagrams, precisely scoped visual changes, and SVG with rendered PNG and PDF.
---

# 科研示意图生成与编辑

读实际 `/input/case.json`、`task.md`、论文图注、有关正文、原图及 `output_contract`。先列交付格式、画布尺寸、必画对象、必画关系和允许修改的元素。以实际材料的物理页、图表标识、行号或字段作为定位。

## 先锁定科学含义

- 将图面拆成可复核的实体、关系、容器和图例。每个实体记录原名称、单位和条件，每条关系记录起点、终点、类型、方向和原文证据。区分激活、抑制、关联、流程、包含和待确认关系。关联使用无线头连线，包含使用分区，能定位到明确证据时才使用有方向的箭头。临时无法确认的连接写入不确定性，图上如必须保留则使用可区分的标法。
- 根据受众选择视线顺序、分区和标签。设计用于正常阅读尺寸。标签长时主动换行或扩宽节点。拐点绕开其他对象并把箭头落到终点边界。用线型或符号与颜色共同表达差异，标题、图例和说明采用材料语言。
- 只按任务改目标区域。已有可编辑 SVG 时先找到原图元素 ID 或为目标元素加可核查 ID，保留原始画布、非目标元素、引用资源和对比记录。若原图只有位图，逐个确认可辨认对象后重建可编辑图层并如实说明。

## 产出与复核

可用 Python 3.10+ 标准库脚本从源证据和布局计划生成 SVG，也可精确修改原 SVG。其他输入格式用当前环境的原生工具处理。脚本示例和布局字段见 [最小调用](references/example.md)。

~~~bash
python3 -B /skills/weekly-skill/scripts/diagram.py /app/work/figure.json --out /app/output
~~~

按题目导出真实 PNG 与 PDF，优先使用 `environment/resources.yaml` 给出的 SVG 渲染工具。如有 Inkscape，可用 `inkscape figure.svg --export-filename=figure.pdf` 和 `inkscape figure.svg --export-filename=figure.png --export-dpi=300`，若题设另给尺寸或格式以实际要求为准。用实际渲染器查看整张图，再放大检查小字、科学符号、箭头、图例、裁切和字体，检查导出文件非空且能打开。SVG 中用文本和可选形状，必要时记录 PDF 的字体替换。修订后对比目标元素及附近区域，复查其他图面内容。

按案例的原字段与类型生成 `/app/output/result.json`，保留 `case_id`、材料标识、实际主文件、实际导出件和尺寸、关系/实体与证据的逐项映射、实际变更、验证状态和不确定性。脚本的 `figure-evidence.json` 是待核中间记录，基于实际核验后完成结构化结果。文件缺失和科学关系待确认分别说明。
