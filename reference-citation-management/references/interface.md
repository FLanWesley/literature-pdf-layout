# 引用编辑接口

正文文件仅包含文献表以外的原稿，引用所在表注、脚注、附录需要按案例的连续顺序保留。`scan` 返回候选标记及其 1 起始行列号，扫描覆盖方括号数字组引、Markdown 键、常见括号著者年与 LaTeX 引用。公式、代码及链接中的字面值保持原样。短作者年、叙述式引用等其他写法可手动定位。

| 字段 | 用途 |
| --- | --- |
| `library[]` | `id`、`source`、`title` 以及已核实的作者数组 `authors`、年份 `year`、`doi`、`venue`、`volume`、`issue`、`pages`、`url` 等。条目排版可用 `entry` 指定，不含序号。给同年有歧义的条目实际 `label` 和 `sort_key`。 |
| `library[].state` | 经证据确认的错配可设为 `excluded`，在 `reason` 记录权威来源和处置理由。明确复核过的别名可指定 `redirect_to` 和 `redirect_basis`，程序保留归并记录。 |
| `citations[]` | `line`、实际 `anchor`、可选 `column`。省略列号时锚点须在本行唯一。`action` 可为 `replace`、`insert_after`、`insert_before`、`remove` 或 `ignore`。删除和忽略均须写 `reason`。用 `claim` 保留对应原句或分句，用 `limitation` 记录出处实际未覆盖的部分，可逐处用 `pending_marker` 点明待核原因。 |
| `citations[].links[]` | 实际 `id`、用途 `role` 和证据定位 `basis`。有效用途为 `support`、`background`、`existing`。`existing` 表示确认原归属，适用于编号整理。无法核实的关系可标 `uncertain`，并写具体原因。审计表给出 `original_label`、`resolved_id` 和 `new_label`，原标记优先使用链接给出的 `original_label`，也可从库中的 `old_number` 继承。 |
| `style` | 默认 `numeric`，首引编码为 `[1, 2]`。`numeric_group: "separate"` 生成 `[1], [2]`。`author-year` 项用 `label` 的原定标签和 `sort_key` 排序。条目 `entry` 由实际目标样式和元数据生成。脚本未指定 `entry` 时仅输出通用条目。 |
| 其他 | `source_file` 记录实际原稿名，`input_id` 和 `case_id` 来自案例。`uncertainty` 记录其他需要人工核验的事项。`pending_marker` 是稿件语言下的待核标记，英文默认 `[citation to verify]`，中文可用 `〔引文待核〕`。用 `original_references` 提供旧文献表文本时，分类未完的中间结果会保留原表。 |

## 虚构示例

`body.md` 内容为 `Calibration was assessed at the bench [7].`。将下列内容写入 `plan.json`。

~~~json
{"case_id":"demo","library":[{"id":"bench","title":"Bench calibration protocol","authors":["Mira Chen"],"year":2021,"venue":"Internal notes","source":"Supplied report, title page"}],"citations":[{"line":1,"anchor":"[7]","links":[{"id":"bench","role":"support","basis":"Supplied report §2, bench calibration"}]}]}
~~~

~~~bash
python3 -B scripts/citations.py scan body.md
python3 -B scripts/citations.py apply body.md plan.json --output demo-output
~~~

示意结果为 `Calibration was assessed at the bench [1].`。`manuscript.md` 内含同期更新的文献表，`references.md` 单独保留该表。`result.json` 中该引文的 `before`、`after`、原行列、记录 ID 与证据可核对。发现未分类的候选时，先保留中间结果，完成分类后重新执行。
