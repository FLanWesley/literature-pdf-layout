# 输入字段与调用示例

## 字段

| 字段 | 内容 |
| --- | --- |
| `case_id`、`input_id` | 用案例原值及类型。 |
| `sources[]` | `id` 表示论文 `source_id`，`file` 为材料目录下独立论文的相对路径。按材料保留 DOI、题名、作者、年份、版本、来源哈希和许可证等字段。相同 DOI 属于同一来源。若单篇文件的段落 ID 与正文需要从汇总索引定位，另设 `paragraph_index` 为索引文件路径，脚本只使用索引中 `source_id` 与本篇 `id` 相符的条目。 |
| `evidence[]` | 唯一 `id`、`source_id`、实际 `paragraph_id`、该段可核对的 `quote`，可加 `locator`。JSON 段落记录使用 `paragraph_id`、`jats_id`、`xml_id` 或 `id`，以及 `text` 或 `content`。XML 使用原 `<p>` 的 `id`。 |
| `result.nodes[]` | `id`、`label`、`type`、`evidence_ids`，可加 `aliases`。`scope` 为 `local`、`concept` 或 `identified`。`local` 适用于单篇研究对象。跨篇同一概念或可核实为同一持久身份的节点使用后两者，并有合并记录。 |
| `result.edges[]` | `id`、`source` 节点、`relation`、`target` 节点、承载该关系的 `source_id`、`evidence_ids`。`basis` 可填 `direct`、`reported` 或 `inferred`。直接关系的边证据来自本研究，两个端点均在本研究得到定位。转述关系保留实际报告者。`status` 默认 `supported`，未定边用 `uncertain`，明确冲突用 `conflict`，可加 `reason`。`polarity` 默认 `affirmed`，否定用 `negated`。`conditions` 为样本、比较基线、数字、单位等键值，`assertion` 可保留完整的限定表述。 |
| `result.alignments[]` | `id`、候选 `labels`、`node_ids`、`decision`、`reason`、`evidence_ids`。`merged` 引用一个保留节点及至少两篇证据，`kept_distinct` 指向各自节点，`unresolved` 保留有待核查的情况。 |
| `result.queries[]` | `id`、`question`、一个或多个 `patterns`。模式字段 `source`、`relation`、`target`、`source_id`、`basis`、`polarity` 支持固定值或 `?name` 变量；同名变量连结各模式。`conditions` 可精确匹配边上的部分条件。默认查询肯定关系。可在查询的 `required_source_ids` 指明必须覆盖的研究来源，覆盖判断来自实际匹配的边。 |
| `status`、`uncertainty`、`changes` | 运行情况、未报告/冲突/未读取项和实际变更。有效边与待确认边都保留原引用；待确认项没有确定关系查询结果。 |

## 最小示例

以下为虚构材料。在当前目录分别建立 `a.json` 和 `b.json`。两篇都使用同名段落 ID。

```json
{"paragraphs":[{"paragraph_id":"p1","text":"Paper A used laser diffraction (LD) on its dry sand sample."}]}
```

```json
{"paragraphs":[{"paragraph_id":"p1","text":"Paper B used laser diffraction on its wet clay sample."}]}
```

将图谱输入存为 `draft.json`。

```json
{
  "case_id": "demo",
  "input_id": "two-demo-articles",
  "status": "success",
  "sources": [{"id":"a","file":"a.json","title":"Paper A"},{"id":"b","file":"b.json","title":"Paper B"}],
  "evidence": [
    {"id":"ea","source_id":"a","paragraph_id":"p1","quote":"used laser diffraction (LD) on its dry sand sample"},
    {"id":"eb","source_id":"b","paragraph_id":"p1","quote":"used laser diffraction on its wet clay sample"}
  ],
  "result": {
    "nodes": [
      {"id":"dry-sand","label":"dry sand sample","type":"sample","evidence_ids":["ea"]},
      {"id":"wet-clay","label":"wet clay sample","type":"sample","evidence_ids":["eb"]},
      {"id":"ld","label":"laser diffraction","aliases":["LD"],"type":"method","scope":"concept","evidence_ids":["ea","eb"]}
    ],
    "edges": [
      {"id":"ra","source":"dry-sand","relation":"measured_with","target":"ld","source_id":"a","conditions":{"sample_state":"dry"},"evidence_ids":["ea"]},
      {"id":"rb","source":"wet-clay","relation":"measured_with","target":"ld","source_id":"b","conditions":{"sample_state":"wet"},"evidence_ids":["eb"]}
    ],
    "alignments": [
      {"id":"m1","labels":["LD","laser diffraction"],"node_ids":["ld"],"decision":"merged","reason":"A 释义 LD，B 使用同一方法全称。","evidence_ids":["ea","eb"]},
      {"id":"m2","labels":["dry sand sample","wet clay sample"],"node_ids":["dry-sand","wet-clay"],"decision":"kept_distinct","reason":"论文归属、样品与含湿条件不同。","evidence_ids":["ea","eb"]}
    ],
    "queries": [
      {"id":"q1","question":"A 的干砂样品用了什么方法？","patterns":[{"source":"dry-sand","relation":"measured_with","target":"?method","source_id":"a"}]},
      {"id":"q2","question":"哪两类样品用到了同一方法？","patterns":[{"source":"?first","relation":"measured_with","target":"?method","source_id":"a"},{"source":"?second","relation":"measured_with","target":"?method","source_id":"b"}],"required_source_ids":["a","b"]},
      {"id":"q3","question":"B 的湿黏土使用了哪种方法？","patterns":[{"relation":"measured_with","target":"?method","source_id":"b","conditions":{"sample_state":"wet"}}]}
    ]
  },
  "uncertainty": [],
  "changes": []
}
```

```bash
python3 -B scripts/literature_graph.py build draft.json --materials . --output demo-result.json
```

示意结果中 `result.query_results` 的三项状态均为 `answered`。第二项 `matches` 把 `?first`、`?second`、`?method` 绑定到 `dry-sand`、`wet-clay`、`ld`，子图含边 `ra`、`rb` 及证据 `ea`、`eb`。证据各自回到所属论文的 `p1`。

可把新的查询数组另存为 `questions.json`，在同一成果上执行查询。

```bash
python3 -B scripts/literature_graph.py query demo-result.json questions.json --output answers.json
```
