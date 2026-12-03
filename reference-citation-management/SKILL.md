---
name: evidence-linked-citation-management
description: Audit and edit manuscript citations against a supplied bibliographic library, reconcile duplicate records by identity, and synchronize citation numbering or author-year labels with an editable reference list and citation-level evidence.
---

# 参考文献与引用管理

先读案例说明、实际原稿、现有文献表、库文件和目标规范。比赛环境还需读 `/input/case.json` 及 `output_contract`。在动引文前，确定引用覆盖范围、样式、文献库权限及是否允许外部核验。保留正文、表注、附录和脚注的实际位置。

## 从论断到文献

1. **先认原编号的身份。** 从原稿与原文献表建立旧编号或旧标签到稳定记录 ID 的映射。拆开组引和范围，逐个追溯。依赖作者名与年份的标签可能指多篇文献，用原表、论断内容或已有元数据判定。对图表号、公式、区间、代码和链接保留其原义。
2. **按文献身份整理库。** 从原始库逐字段提取题名、作者、日期、来源、DOI、卷期页、类型和版本，保留原库位置。已有 BibTeX、RIS、EndNote 或结构化记录可用环境提供的解析工具转成索引，同时保留原键。DOI 统一比较大小写及代理前缀。相同 DOI 且核心元数据相容的记录可合并。冲突时以案例认可的出版方记录核对并登记处置，缺少权威依据时留待确认。同名作者、相似标题及不同版本分别确认；合并预印本与正式版需说明身份与引用目的。
3. **核对引文支持的具体论断。** 确认对象、时间、研究条件、结果方向与来源实质一致。原文只报告关联时保持该范围。新增引文放到实际需要支撑的最小分句末尾。区分直接支持、背景引文及仅维持原归属的编号整理。引文身份和论断是否有依据分别记录，即使正确认出了文献，也要逐项记录该出处未覆盖的时间顺序、比较或因果声称。图注只提供文献归属时，另外确认图中实例是否可追溯。待核标记点明缺哪类可核证据，审计记录引用原文与已有依据。DOI 可访问也需要再核对题名和作者。外部核验受任务或环境限制时，使用已提供的记录并写明具体限制。

## 应用并复核

用 UTF-8 正文（保留实际表注和附录，提取原文献表另存）与 [编辑接口示例](references/interface.md) 构造计划。转存时保留原稿位置映射。脚本用 Python 3.10+ 标准库执行。

~~~bash
python3 -B /skills/weekly-skill/scripts/citations.py scan /app/work/body.md
python3 -B /skills/weekly-skill/scripts/citations.py apply /app/work/body.md /app/work/plan.json --case /input/case.json --output /app/output
~~~

先处理扫描到的候选，另行登记实际存在的叙述式引文和未匹配样式。把数据区间等非引文标成 `ignore`。所有候选分类后再重排。无歧义的顺序编码按首次出现统一计算，正文、表注和参考文献表使用同一映射。著者—年份制先核对作者顺序和同年条目标识，必要时明确年份字母后缀。使用案例实际规范预制条目正文、标签和排序键，再由脚本统一插入。学校或期刊格式以输入示例为准。可参照 [IEEE 引用指南](https://journals.ieeeauthorcenter.ieee.org/your-role-in-article-production/ieee-editorial-style-manual/)、[APA 参考文献原则](https://apastyle.apa.org/style-grammar-guidelines/references/basic-principles) 和 [DOI 手册](https://www.doi.org/doi-handbook/html/)。

从改稿反向核对每个有效引文恰好指到适当条目，逐条查连续编号、缺条、未引用项、组引完整性、表注、交叉引用和引用位置。保留有出处的文献字段、原旧号、合并依据与论断证据。脚本生成可编辑 Markdown。目标需要 Word 时，将映射应用到原文档中的对应文字和字段，检查表格、脚注、上标及可编辑性，并按题面交付实际渲染预览。目标保留 LaTeX 与 BibTeX 时，按映射更新原始引用键和实际库条目，并核对编译结果。

最终按案例字段交付完整可编辑原稿修订件、同步文献表和 `/app/output/result.json`。保留原始案例及输入标识、主要产物、每个引文的源位置与证据、变更和不确定性。对暂时无法确定的引用标为待核。材料缺失、证据不足和运行错误使用不同的说明。
