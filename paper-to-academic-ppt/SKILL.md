---
name: paper-to-academic-ppt
description: Convert an actual paper into an editable academic presentation using the supplied slide layout, with figure-level evidence and speaker notes tied to the allotted talk time.
---

# 论文转学术 PPT

读取实际 `/input/case.json`、`task.md`、论文、补充材料和指定 PPTX。严格遵守听众、时长、总页数、模板和原 `output_contract`。概括研究问题后，按问题、方法的必要解释、主要证据、边界和结论组织页序。

- 先选演示中要说服听众的核心发现，再选主发现对应的实际图表，以证据决定页序。每页写一个可讲主张。把比较对象、数值、单位和适用条件放到相应的结果页。用物理页码、图/表/子图号和区域定位证据，逐图确认坐标轴、图例和限定条件。若一页缺少证据，考虑合并或按情况标注待核。
- 分配讲述时间和每页过渡。主结果以真实图表为主，必要前提在同一页或备注交代。页内标明对理解有用的图源或限定词。备注提供怎么讲、应指哪块证据以及容易被问到的限制。
- 使用实际模板的母版、版式和占位符，遵循原始字体及画布。读 [模板接口与调用](references/example.md)。如需嵌入原图，用实际裁图且保持比例，添加原图说明及来源。原生文本和图表保持可编辑。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx --plan /app/work/deck.json --out /app/output
~~~

模板脚本用 Python 3.10+ 标准库读取 OOXML。脚本把逐页讲稿和证据位置写入 PPTX 原生备注区，并保留同版讲稿附件。用 `scripts/crop.py` 从真实论文 PDF 裁取对应图表，保留物理页、区域与图号。裁图需要 `pdftoppm` 和 Pillow，命令见 [接口示例](references/example.md)。把获得的 PNG 放入计划里的真实布局框，程序等比放置。科学图表需要更新时应使用真实源数据和可编辑图表。

按环境提供的 Office 渲染工具导出实际 PDF 和要求的预览。逐页核对字号、裁切、模板继承、图表单位、出图和证据映射。按原 `output_contract` 在 `/app/output/result.json` 记录真实文件、页级主张和证据、状态、不确定性、版本与已完成检查。单独说明缺失资料和未完成输出。
