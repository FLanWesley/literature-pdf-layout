---
name: academic-ppt-template-adaptation
description: Adapt an existing academic deck to the actual supplied PPTX master and layouts. Verify placeholder mapping, content preservation, and rendered presentation format.
---

# 学术 PPT 模板与格式适配

阅读实际原始文稿、目标模板 PPTX、案例说明与 `output_contract`。从原稿提取页序、标题、图表、备注和关键事实。用目标模板的实际版式名、占位符、主题、字号和画布约束制定逐页迁移表。记录哪个原始对象放入哪个目标占位符。内容标题、单位和数值按原始材料核对。

1. 先区分目标母版、目标版式和原稿内容。禁止仅复制标题的颜色来冒充套用。若标题超框，先按任务允许程度精简表达或选择合适的目标版式。用真实图表的底层数据保留原生对象，并保持图像比例。备注、脚注、单位和证据出处纳入迁移清单。
2. 先扫描目标 PPTX 和原稿，使用 [模板适配接口](references/example.md) 从源形状绑定到目标占位符。脚本依赖 Python 3.10+ 标准库，复制实际模板的设计部件。它支持文字绑定与真实图片嵌入。复杂原生表格、图表和动画以原办公工具按任务迁移并复查。
3. 在真实 Office 渲染器导出 PDF/PNG。逐页核对继承关系、字体、比例、图表、可编辑性、页脚和裁切。实际检查需要覆盖大部分内容最紧的页和所有修改区域。输出每页角色、实际版式、原内容保留情况和人工确认项。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx \
  --source-deck /input/source.pptx --plan /app/work/adapt.json --out /app/output
~~~

按原 `output_contract` 交付实际 PPTX、预览和 `result.json`。保留案例/输入标识、原素材至目标页的映射、变更记录、检查结果、状态与不确定性。未迁移或未核验的对象应定位到具体页。
