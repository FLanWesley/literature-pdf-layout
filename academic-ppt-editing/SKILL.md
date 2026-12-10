---
name: academic-ppt-editing
description: Build or revise editable academic PowerPoints from the case's research sources and supplied template. Apply precise table-cell, image and text edits with an auditable before/after comparison.
---

# 学术 PPT 生成与编辑

先读 `/input/case.json`、同目录任务说明、实际科研材料和实际 PPTX。记录受众、汇报时长与页数、必改页和必保留页、`output_contract`。围绕问题、方法、可核实结果和限制安排页序。每页定一个主张并指定实际图、表、章节或数据行，逐项核对数字、单位、对象与适用范围。

1. 用脚本检查实际页序、版式占位符、文本对象、每格表值和图片 SHA-256。在 `/app/work` 保存本次编辑计划。以页号、形状 ID 和原值定位；表格增加行列号，图片增加原图指纹。对全稿重制，仅在任务要求的页使用指定母版布局与占位符生成。
2. 根据案例素材提交可编辑文字、表格和需要重绘的图表。对于测量曲线等无法可靠取数的原图，保留经核对的源图、图注和出处。编辑已有稿时，使用 `exact_run` 精确改单段文字，`table_cell` 改原生表格，`picture` 换图并保留占位框与裁剪设置。需要原生讲稿时写入 `native_notes`，附页级来源。跨样式文字、复杂图表或公式用演示编辑工具定位修改。
3. 导出实际 PDF 或 PNG 并检查页数、页序、遮挡、边界、字号、图表可读性。核对每个改动的前后值，复核图片比例和图注。利用 `slide-evidence.json` 中的部件差异检查未要求修改的页和母版，再对照可用的原始渲染。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/start.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/start.pptx --plan /app/work/edit.json --out /app/output
~~~

脚本需 Python 3.10+ 标准库，参数见 [接口示例](references/example.md)。尽早保存可用 PPTX；检查后按原 `output_contract` 写 `/app/output/result.json`，包含案例与输入标识、各页主张和出处、讲稿、PPTX 与预览路径、逐项变更和实测证据。素材缺失、结论无法确认或渲染失败的项目应逐项标记，整稿状态据实填写。
