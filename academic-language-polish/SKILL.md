---
name: evidence-preserving-academic-polish
description: Copyedit academic manuscripts for grammar, idiom, terminology and journal register. Deliver the complete edited manuscript and a local change log while preserving scientific claims, scope, groups, values, units, citations and formulas.
---

# 保真学术语言润色

读取实际原稿、事实底稿、作者术语表、任务范围与目标文体。在比赛环境先看 `/input/case.json`、题目说明和 `output_contract`。按原始标识、语言、格式与范围交付完整改稿。用小范围修正解决确实存在的语言问题，优先恢复主谓一致、搭配、学术语域和句间衔接。作者指定的术语、语言变体和语气优先。

## 写一份保真的改稿

1. **全篇读一遍，再动局部。** 先确认研究对象、方法、实验组、相对关系和结论边界。逐段处理指定章节。对含核心事实的句子，确认「谁／在什么条件下／指标与值／方向或否定／证据」的对应关系。锁定有调换风险的组名、范围、比较基线、术语和作者指定字面值。实际改文应保留限定，如 `may`、`only`、`no significant difference` 及「未能确定」「仅在……条件下」。区分相关、因果、未检出差异和等效。
2. **把硬错误和影响理解的表达都处理完。** 先修语法、搭配和时态，再逐段检查主语是否明确、比较对象是否具体、修饰语是否贴近被修饰项。Methods 中，操作者和动作明确且目标文体允许时，优先用自然的主动句和平行谓语。Results 中，用原文已有的指标或对象替代模糊指代。例如把只指向两组结果的「两组差异」写明为结果差异。指代会让读者误解时，可重写整个局部分句或拆句，保留各事实的归属。句法线索明确指向某一修饰对象时，可把该对象写明，同时将作者意图仍有疑问的范围列为确认项。一个编辑单元围绕同一语言问题。全篇按作者术语表核对首次全称、后续简称与定义范围。
3. **改写后再次看原稿。** 对照每处改动所在的完整句子和必要上下文，先核对同一对象在两版中的数值、单位、时态、方向、分组和限定关系，再读整段确认文气。两组数值即使都在，也要确认各归原组。对照表头、脚注、公式和引用原位置。用单独一次全文回扫寻找指标缺失、可能的技术词误用及限定范围不明。保留无法确认的含义，对每项列出作者需要回答的问题。原稿对控制、覆盖或代表性使用不完全的表述时，保留其程度。可独立处理的语言问题继续修订。

## 应用改动并交付

对 UTF-8 纯文本、Markdown 和 LaTeX 使用随附脚本。先列出段落编号，之后按 [编辑接口与示例](references/interface.md) 写编辑记录。脚本用原稿应用局部改动，保留未指定范围，检查数值与单位、引用和图表号、公式、限定词、代码段及显式锁定文本。它检查文本改动的范围，全文语义仍按上一步复核。

~~~bash
python3 -B /skills/weekly-skill/scripts/polish.py show /app/work/original.md
python3 -B /skills/weekly-skill/scripts/polish.py apply /app/work/original.md /app/work/edits.json --case /input/case.json --output /app/output
~~~

长稿可按原有段落编号分批整理改动，合成同一完整稿。遇到有保护内容的语法修复，优先收窄改动，例如单独修动词，保留数据所在的局部句法。如需直接编辑 Word，先用原段落定位建立同一份修改清单，把通过审校的改动应用到原文档的对应文本，保留要求的样式、表格、引文与公式。检查实际可编辑文档，并按题面生成和检查真实 PDF 或 PNG 预览。

在 `/app/output` 交付完整可编辑稿与 `result.json`。按案例 `output_contract` 映射字段及类型，保留原始 `case_id`、`input_id`、主要产物、段落与原文定位、逐处修改类型和具体理由、状态和不确定性。案例要求逐句双语对照或其他受众版本时保留对齐。对保护检查退回的改动，检查原因并重做或明确留给作者，最终文件和修改清单保持一致。
