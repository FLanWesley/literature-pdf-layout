# 事实记录与执行示例

`draft.json` 为 UTF-8。先给每个实验阶段、实验臂或具体运行设清晰的归属，再填写事实。

| 项 | 字段 |
| --- | --- |
| `evidence[]` | `id`、`file` 和实际 `locator`。JSON 用 `pointer` 取字段。CSV 用 `row`（从 1 起的正文记录序号）及 `column` 取单元格。文本用 `quote`，可用 `lines` 给定闭区间。摘录中只取一个具体词或数字时给 `value`，脚本核对它是否出现在摘录中。 |
| `facts[]` | `id`、`label`、`scope` 和 `observations[]`。每条观测给 `evidence_id` 与 `state`，值为 `actual`（已执行）、`specified`（明确指定）、`default`（配置默认）。已执行证据优先，其次为明确设置与默认值。相同优先级的相异值待核。默认值在正文中以默认值措辞呈现。可加 `unit` 与实际 `unit_evidence_id`，或让证据值自身包含单位。辅助叙述事实用 `table: false` 隐去其参数表行。 |
| 差值 | 给该事实的 `id`、`label`、`scope` 和 `difference: [左事实ID, 右事实ID]`。脚本根据两个经核实的同单位值计算左减右，百分比的绝对差以百分点呈现。审计保留两个操作数的事实 ID 和原始出处。 |
| `sections[]` | `heading` 和 `paragraphs`，每段是按序排列的句子单元。单元有唯一 `id`、自然语言 `text` 和可选 `evidence_ids`。用 `{{id}}` 引用事实的值，单位由事实附带。精确比较的两个量分别引用各自运行的事实。需要宣布对照条件一致时，在该句的 `requires_matched` 列出相应比较项的 `label`。给没有取值标记的实质性步骤或限制至少一条证据。衔接可用 `kind: "transition"`。 |
| `comparisons[]` | `label`、`left` 与 `right`（事实 ID）。在审计中核查实际数据、指标、预算与重复，分别给出匹配、不同或待核。任务要求对照表时设置 `show_comparison_table: true`。设计上改变的因素在正文写清。可比条件部分成立时保留相应限制。 |
| 其他 | `case_id`、`input_id`、`status`、`uncertainty`、`changes`。中文段落可用 `language: "zh"`。可用 `table_heading` 设置参数表标题，用 `comparison_heading` 设置对照表标题。 |

输出 `manuscript.md`、`parameters.md` 和 `result.json`。审计保留逐项对照检查，正文解释与结论相关的条件。正文与参数表中的来源可沿事实 ID 回查具体字段。无法确认而影响成稿的单元会被退回，保留原因与剩余可用稿，便于补查后重跑。

## 虚构示例

`run.json` 内容为 `{"R1":{"batch":32},"defaults":{"batch":64}}`。将下面的 JSON 存为 `draft.json`。

~~~json
{
  "case_id":"demo","input_id":"demo-run","language":"zh",
  "evidence":[
    {"id":"executed","file":"run.json","pointer":"/R1/batch","locator":"运行 R1 的有效配置"},
    {"id":"default","file":"run.json","pointer":"/defaults/batch","locator":"默认配置"}
  ],
  "facts":[
    {"id":"batch","label":"批大小","scope":"训练运行 R1","observations":[
      {"evidence_id":"executed","state":"actual"},{"evidence_id":"default","state":"default"}
    ]}
  ],
  "sections":[{"heading":"方法与实验","paragraphs":[[
    {"id":"r1","text":"训练运行 R1 的批大小为 {{batch}}。"}
  ]]}]
}
~~~

~~~bash
python3 -B scripts/assemble.py draft.json --materials . --output demo-output
~~~

示意稿中批大小为 32，参数表采用同一数值，结果记录保留原默认值 64 及两处 JSON 定位。
