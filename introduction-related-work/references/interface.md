# 证据表与成稿接口

UTF-8 JSON 中的文本是已经拟好的可投稿正文。段落按给定顺序组装，各单元使用稳定 `id`。由脚本为使用的外部文献生成局部引用。

| 项 | 字段 |
| --- | --- |
| `sources[]` | `id`、材料目录内的 `file`、`kind`（`prior` 或 `study`）。外部文献如已核实，给出 `entry` 及需要的作者、年份等字段。使用著者—年份制时给出准确的 `label` 和必要的 `sort_key`。 |
| `evidence[]` | `id`、`source_id`、`locator`、`role`、`quote`。各条引用给出真实的节、页、行、图表或附录定位。外部来源角色用 `context`、`prior_method`、`prior_result`、`limitation`；本研究用 `method`、`result`、`plan`。PDF 用从 1 起的物理 `page` 加原始定位，脚本调用 `pdftotext`。文本可用 `lines` 的闭区间定位。图表需目视核对时使用 `mode: "visual"` 与 `observation`，并给出具体图表位置，脚本只确认材料可定位。 |
| `sections[]` | `heading` 和 `paragraphs`，每段是按次序排列的句子或分句对象数组。各对象有 `id`、`text`、`kind`、`evidence_ids`。正文填写自然语言，引用交给脚本。 |
| `kind` | `background`、`related`、`comparison`、`gap`、`method`、`result`、`plan`、`transition`。`comparison` 要给共同 `axis` 与至少两篇不同的外部研究。`gap` 给具体 `scope` 和文献限制证据。方法、结果、计划分别使用相应的本文证据。结果依赖方法定义的条件时，在同一单元同时绑定两处证据。可用 `addresses` 列出所回应的缺口单元 ID。`transition` 用于不承载事实的衔接句。 |
| 其他 | 原始 `case_id`、`input_id`，`style` 为 `numeric`（默认）、`author-year` 或 `none`（仅用于明确不要求正文引用的任务）。中文句子连接使用 `language: "zh"`。可填写 `references_heading`、`uncertainty`、`changes` 和实际 `status`。 |

## 虚构示例

`prior.txt` 含一行 “The bench evaluation measured drift at room temperature only.”。`study.txt` 含一行 “The proposed protocol will compare drift at two temperatures.”。把草稿存为 `draft.json`。

~~~json
{
  "case_id": "demo",
  "input_id": "demo-brief",
  "sources": [
    {"id":"prior","file":"prior.txt","kind":"prior","entry":"Lin (2024). Bench evaluation. Fictional practice note."},
    {"id":"ours","file":"study.txt","kind":"study"}
  ],
  "evidence": [
    {"id":"range","source_id":"prior","locator":"Methods, line 1","lines":[1,1],"role":"limitation","quote":"at room temperature only"},
    {"id":"design","source_id":"ours","locator":"Study design, line 1","lines":[1,1],"role":"plan","quote":"will compare drift at two temperatures"}
  ],
  "sections": [
    {"heading":"Introduction","paragraphs":[[
      {"id":"gap-1","kind":"gap","text":"The supplied bench study does not resolve whether drift varies with temperature.","scope":"The supplied bench study","evidence_ids":["range"]},
      {"id":"aim-1","kind":"plan","text":"We will compare drift at two temperatures.","addresses":["gap-1"],"evidence_ids":["design"]}
    ]]},
    {"heading":"Related work","paragraphs":[[
      {"id":"bench-1","kind":"related","text":"Lin's bench evaluation measured drift at room temperature only.","evidence_ids":["range"]}
    ]]}
  ]
}
~~~

~~~bash
python3 -B scripts/assemble.py draft.json --materials . --output demo-output
~~~

示意结果的 `manuscript.md` 对首句和相关工作加入 `[1]`，并保留提出的实验是计划工作。`result.json` 保留三项成稿论断、各自段落位置、短引、来源和缺口对应关系。
