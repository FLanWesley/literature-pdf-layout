---
name: literature-pdf-layout
description: Parse research PDFs into ordered sections, source-linked text blocks, and tables. Use for multi-column papers, tables with horizontal rules, and verifying extracted text or values against the original page.
---

# 科研 PDF 版面解析

先读 `/input/case.json`、`task.md` 和实际 PDF，核对输入标识、要求的页面、结构、目标格式与 `output_contract`。案例材料决定文献内容。用同一物理页和局部区域核验文字、表格及符号。

## 获取阅读顺序与源位置

脚本使用 Python 3.10+ 与 `requirements.txt` 指定的 `pdfplumber`。先检查 `environment/resources.yaml` 是否已提供工具。若需安装且环境允许，将依赖安装到工作目录，再加入 `PYTHONPATH`。

~~~bash
python3 -m pip install --target /app/work/pdf-deps -r /skills/weekly-skill/requirements.txt
export PYTHONPATH="/app/work/pdf-deps${PYTHONPATH:+:$PYTHONPATH}"
python3 -B /skills/weekly-skill/scripts/parse_pdf.py "$pdf" \
  --case /input/case.json --output /app/work/layout.json --text-output /app/work/reading.txt
~~~

已有依赖时直接运行最后一条命令。材料 ID 位于案例的材料条目中时，用 `--input-id` 传入该 ID。没有指定材料 ID 时采用 PDF 文件名。`reading.txt` 便于快速浏览，`layout.json` 保留原文框、字段和块 ID，作为核验依据。具体字段见 [接口与示例](references/interface.md)。

## 把提取结果复核到原版面

1. **先核对分栏切换与跨页。** 根据多个高度区间的持续左右分栏证据识别栏间空白。跨栏块将同页正文分区，分区内从左栏读到右栏。查看标题、短末栏、跨栏大表和页首续段。`paragraphs` 提供段落候选与每行块 ID。保留段落原句，按视觉证据修正断行、断词和跨页续接，跨页段落引用两页。页眉页号单独保留，脚注及参考文献按任务需要完整纳入。
2. **表格逐单元格核对。** 有纵横线的表格保留检测到的单元格。仅有横线的表格以成组横线、题注和多行对齐为依据，给出表区、原始行片段、候选列界和可分配的单元格。用页图核定真实表头、合并单元格、单位、行列标题和小数。跨页续表只有在题注或表头确认、行列含义一致时合并，逐页保留来源。行列归属不确定时保留原行与坐标并标记待核。
3. **图、公式和扫描页单独确认。** 从题注和原版面定位矢量图及栅格图。用实际图片确认公式符号、上下标与编号，记录原式以及可辨认范围。PDF 文本层缺失、稀疏或含乱码时，用 `pdftoppm -f "$page" -l "$page" -r 300 -png -singlefile "$pdf" "$prefix"` 渲染该页；用环境提供的 OCR 和相应语言包分栏识别。逐处检查字形、单位和数字。区域定位以原始页为基准，像素按实际渲染 DPI 转换并加回裁图偏移。OCR 未执行或不可辨认时写出该页及原因。

## 返回按任务组织的结果

在 `/app/output/result.json` 保留原 `case_id`、输入标识及全部 `output_contract` 字段。输出实际解析所需的章节、段落、表格、图或公式，附物理页码、块 ID 或坐标和相关原文。页码从 1 起，印刷页号可以另记。数值证据还应包含表号、行名、列名或完整单位。记录核验过程中实际修正的内容、仍需确认的细节和状态。区分未报告、无法辨认、未核验或运行失败。交付可供后续处理的结果及所需的证据附件，中间文件留在 `/app/work`。
