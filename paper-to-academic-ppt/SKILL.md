---
name: paper-to-academic-ppt
description: Convert an actual paper into an editable academic presentation using the supplied slide layout, with figure-level evidence and speaker notes tied to the allotted talk time.
---

# 论文转学术 PPT

读取实际 `/input/case.json`、`task.md`、论文、补充材料和指定 PPTX。严格遵守听众、时长、总页数、模板和原 `output_contract`。概括研究问题后，按问题、方法的必要解释、主要证据、边界和结论组织页序。

- 先为每一页定一个可讲的主张。选能支持这个主张的原表、图或句子。定位用实际文件加页码、图/表/子图号，关键数值带比较对象、单位和条件。看原 PDF 图面确认图文含义和图例。无法核实的内容写入待确认项。
- 分配讲述时间和每页过渡。主结果以真实图表为主，必要前提在同一页或备注交代。页内标明对理解有用的图源或限定词。备注提供怎么讲、应指哪块证据以及容易被问到的限制。
- 使用实际模板的母版、版式和占位符，遵循原始字体及画布。读 [模板接口与调用](references/example.md)。如需嵌入原图，用实际裁图且保持比例，添加原图说明及来源。原生文本和图表保持可编辑。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx --plan /app/work/deck.json --out /app/output
~~~

脚本用 Python 3.10+ 标准库读取 OOXML 并保留实际模板结构。支持已有布局中的占位符、显式框选的图像和逐页备注文件。科学图表需要原生编辑时使用当前环境的演示工具。备注必须写入 PPTX 时，把实际逐页备注导入原生备注区后再验证。

按环境提供的 Office 渲染工具导出实际 PDF 和要求的预览。逐页核对字号、裁切、模板继承、图表单位、出图和证据映射。按原 `output_contract` 在 `/app/output/result.json` 记录真实文件、页级主张和证据、状态、不确定性、版本与已完成检查。单独说明缺失资料和未完成输出。
