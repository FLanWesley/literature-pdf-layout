---
name: evidence-linked-literature-graph
description: Build and query a literature knowledge graph from multiple papers. Bind nodes and directed relationships to source-specific JATS paragraphs, record concept alignment and distinct study instances, and return query subgraphs with evidence.
---

# 可回查的文献知识图谱

读 `/input/case.json`、`task.md`、实际材料和 `output_contract`。从任务问题倒推需要的实体、关系、条件和查询范围。按原始标识与指定语言输出。

## 从独立论文取证

1. 先读 `corpus-manifest.json`。依各自的 DOI、作者、来源哈希与许可证绑定 `primary-material.json` 和 `secondary-material.json`。使用 `material.json` 查找段落时保留该段的归属。根 DOI、题名和作者只适用于其指明的论文。同篇的 JSON、Markdown、XML 是同一来源的表示。
2. 每个实质节点和边至少绑定一条原文短引。用 `source_id` 与组织方提供的 `paragraph_id` 组成定位键。补充小节、表号、行列或公式编号可提高可读性。段落 ID 在不同论文中可以相同。本包定位用 JATS 段落 ID。原文像素、补充附件和底层数据缺失时保留缺口。公式、上下标或表格转写有歧义时，回查相应出版社 XML，并在不确定性中写明仍无法确认的值。
3. 逐篇先建节点和关系。标注真实对象，例如论文、研究任务、方法概念、算法实例、材料、样品、数据集、指标、作者或报告的发现。关系保持主语到宾语的方向，保留实验条件、数值、单位、对照、统计和适用范围。将引述写为引述关系并保留引源位置。将共现、作者推测或需要额外证据的边保存在待确认记录。对未达到显著性的结果记录检验、阈值与实际结论范围。

## 对齐与查询

- 先比较原文释义、显式全称或稳定标识，再决定跨篇合并。通用方法或概念可共用一个节点，同时保留各自的原文表述。样本、模型权重、数据版本或训练和实验实例按其研究归属分别编号。相近名称下不同的对象和条件保留为独立记录。
- 在 `alignments` 记录合并、保留独立、未确定的候选，给出各篇证据与原因。合并后的节点保留稳定 ID 和别名。更新图谱时复用已有节点 ID，在 `changes` 记实际新增、更正、合并和冲突。
- 执行任务给定的查询，至少提供三项实际查询。优先用关系、方向、研究归属或条件筛选。可用两条关系围绕同一概念查询不同论文使用的实例。检查返回子图的节点和边，并对照每项结论的证据。缺少关系证据时报告尚无法判断，同一查询中的冲突保留对应的候选和各自来源。

## 执行

按 [输入字段与调用示例](references/interface.md) 准备 UTF-8 的 `/app/work/draft.json`。脚本使用 Python 3.10+ 标准库，支持带原始段落 ID 的 JSON 和 JATS XML。遇到不同字段名时，可从实际资料转存带原始 `source_id`、`paragraph_id`、`text` 的索引，保留材料路径与版本。可先构建已经核对的一批，再补查另一篇的对齐和关系。

```bash
python3 -B /skills/weekly-skill/scripts/literature_graph.py build /app/work/draft.json --materials /input --output /app/output/result.json
```

脚本用每篇实际资料校验 `source_id`、`paragraph_id` 与短引，检查节点、边及合并记录中的引用。查询在通过该核验的图谱上运行，可从答案沿边回到节点、证据和论文。文字匹配能核对锚点，关系语义和对齐依据仍需逐条复核。证据不足或冲突的候选留在结果的待查记录中。

交付 `/app/output/result.json`。保留输入标识、主图谱、查询及证据、状态、不确定性和变化记录，按实际 `output_contract` 补全或映射字段和类型。材料缺失或有关键内容未覆盖时说明对应来源、段落与可接管位置。只有需要图谱文件的情况可直接使用结果 JSON。若案例另有编辑或预览要求，按案例交付并检查实际预览。
