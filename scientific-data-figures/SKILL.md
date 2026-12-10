---
name: scientific-data-figures
description: Create or edit source-bound scientific data charts, verify plotted values, axes and uncertainty against supplied data, and export editable SVG plus faithful publication previews.
---

# 科研数据图表生成与编辑

读实际 `/input/case.json`、`task.md`、原 CSV/表格、原图和 `output_contract`。核对图型、面板、系列、排序、目标尺寸、导出规格和允许改动的范围。把每个图元落实到具体数据字段，区分测量值、误差栏、样本量、单位、统计显著性和装饰性标注。用户给出误差或显著性时按其定义呈现。有冲突时保留原始值和依据，按题意注明待确认项。

## 用同一份源数据出图

- 先列每个面板的数据表、行选择、横纵轴字段、单位、系列、图例和误差栏含义。用原始测量数据检查数值与图中高度或坐标、符号、排序是否一一对应。原材料给出上下界时，明确保存上下界到偏差量的转换，严禁把上下界直接当误差长度。
- 编辑已有图时先记录原轴范围、系列映射、数据、颜色编码和标题，并只改指定项。原图有可编辑源文件时优先在原源文件中改动。要求重绘时锁定旧值，比较预览与差异表后再交付。源文件缺失、只有位图时说明重建范围。
- 柱、线、散点及常规误差条可用 [CSV 出图脚本](references/example.md)。复杂对照依原案例采用环境提供的图表工具，仍输出逐图元证据和真实预览。

~~~bash
python3 -B /skills/weekly-skill/scripts/plot.py /app/work/figure-plan.json --out /app/output
~~~

脚本使用 Python 3.10+ 与 Matplotlib 3.10，优先使用预装版本。需要安装且允许时用 `python3 -m pip install --target /app/work/plot-deps "matplotlib==3.10.8"`，再把该目录加入 `PYTHONPATH`。中文图需在实际环境选择包含所需字形的字体。

## 以实际导出验收

按任务打开并查看 SVG、PDF、PNG 或指定格式。检查单位、范围、线性或对数轴、图例、误差栏、字体与裁切。核对多面板布局、线宽和字体最小尺寸，按实际导出文件报告像素或页面尺寸与 DPI。交付 SVG 与可复跑的计划及引用数据，或相应原生可编辑图源。PNG 是预览，矢量和底层数据保持可编辑。

在 `/app/output/result.json` 按原 `output_contract` 保留 `case_id`、输入标识、主图、导出文件、图元与数据的映射、修改记录、验证状态与不确定性。由脚本输出的 `figure-evidence.json` 保留原字段的文本值和提交给绘图库的数值。实际核对后再完成报告。
