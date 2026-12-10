---
name: academic-ppt-editing
description: Generate or revise an editable academic PowerPoint from supplied sources, with selective slide edits, stable templates, and a verifiable page-level change log.
---

# 学术 PPT 生成与编辑

读原案例要求、实际材料和起始 PPTX。核对编辑权限、待改页和形状、页数、时长、模板、相关源图数据及 `output_contract`。做局部编辑时保留原文件，先建立待改区域与前后值。用页号、形状 ID、表单元格、图编号定位。核对改动的科学事实、图注、单位、范围和图源。

- 生成页在指定真实模板的布局中找实际占位符。已有文稿的局部文字修改可对一个 run 改字，保留其原格式。需要替换整段时核对原文本并保持所用版式。局部图表或图片编辑从原有可编辑对象或案例指定数据开始，按要求保持样式、位置和未涉及页。
- PPTX 读写工具使用 Python 3.10+ 标准库。先按 [接口示例](references/example.md) 列出版式、页序、形状和现有文字，再应用计划。复杂原生表格、图表或公式使用当前环境提供的演示编辑工具。讲稿、逐页来源和变更记录按任务填写。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/start.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/start.pptx --plan /app/work/edit.json --out /app/output
~~~

在实际渲染器打开 PPTX，逐页确认编辑件、版式继承、格式与源数据吻合，检查变更页和相邻页，导出实际 PDF/PNG。按 `output_contract` 输出 `/app/output/result.json`，保留案例、输入 ID、结构、交付物、前后值和出处、实际检查、是否完成和剩余问题。证据不足时保留可用页。
