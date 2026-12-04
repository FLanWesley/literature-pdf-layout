# 引用编辑接口

正文文件仅包含文献表以外的原稿，引用所在表注、脚注、附录需要按案例的连续顺序保留。`scan` 返回候选标记及其 1 起始行列号，扫描覆盖方括号数字组引、Markdown 键、常见括号著者年与 LaTeX 引用。公式、代码及链接中的字面值保持原样。短作者年、叙述式引用等其他写法可手动定位。

| 字段 | 用途 |
| --- | --- |
| `library[]` | `id`、`source`、`title` 以及已核实的作者数组 `authors`、年份 `year`、`doi`、`venue`、`volume`、`issue`、`pages`、`url` 等。`old_number` 从原稿文献表取得。条目排版可用 `entry` 指定，不含序号。给同年有歧义的条目实际 `label` 和 `sort_key`。 |
| `library[].state` | 经证据确认的错配可设为 `excluded`，在 `reason` 记录权威来源和处置理由。明确复核过的别名可指定 `redirect_to` 和 `redirect_basis`，程序保留归并记录。 |
| `bind_numeric` 与 `original_labels` | 核对扫描结果后，`bind_numeric: true` 从 `old_number` 自动继承方括号旧号，包含组引与短范围。可用 `original_labels` 对旧号或扫描到的完整著者年标记指定稳定 ID，数组表示候选冲突，逐处判断可覆盖。遇上与引文同形的区间或数字先用 `ignore` 登记。仅对目标范围内确属引文的旧号启用批量处理。 |
| `citations[]` | `line`、实际 `anchor`、可选 `column`。省略列号时锚点须在本行唯一。`action` 可为 `replace`、`insert_after`、`insert_before`、`remove` 或 `ignore`。删除和忽略均须写 `reason`。用 `claim` 保留对应原句或分句，用 `limitation` 记录出处实际未覆盖的部分，可逐处用 `pending_marker` 点明待核原因。 |
| `citations[].links[]` | 实际 `id`、用途 `role` 和证据定位 `basis`。`existing` 表示确认原归属，适用于编号整理。`support` 记录实际支持的范围，`background` 用于背景。无法核实的关系可标 `uncertain`，并写具体原因。部分成员待确认时，已确认成员与待核标记同处输出。审计表给出 `original_label`、`resolved_id` 和 `new_label`。 |
| `style` | 默认 `numeric`，首引编码为 `[1, 2]`。`numeric_group: "separate"` 生成 `[1], [2]`。`author-year` 项用 `label` 的原定标签和 `sort_key` 排序。条目 `entry` 由实际目标样式和元数据生成。脚本未指定 `entry` 时仅输出通用条目。 |
| 其他 | `source_file` 记录实际原稿名，`input_id` 和 `case_id` 来自案例。`uncertainty` 记录其他需要人工核验的事项。英文待核标记默认 `[citation to verify]`，中文可用 `〔引文待核〕`。用 `original_references` 提供旧文献表文本时，分类未完的中间结果会保留原表。 |

## 虚构示例

`body.md` 内容为 `Calibration was assessed at the bench [7]. Drift denotes the change from baseline.`。有一份供示例使用的报告，§2 定义了漂移并描述了台架校准。写入 `plan.json`。

~~~json
{
  "case_id": "demo",
  "bind_numeric": true,
  "library": [{"id": "bench", "old_number": 7, "title": "Bench calibration protocol", "authors": ["Mira Chen"], "year": 2021, "venue": "Internal notes", "source": "Supplied report, title page"}],
  "citations": [{"line": 1, "anchor": "Drift denotes the change from baseline", "action": "insert_after", "links": [{"id": "bench", "role": "support", "basis": "Supplied report §2 defines drift as the change from baseline"}]}]
}
~~~

~~~bash
python3 -B scripts/citations.py scan body.md
python3 -B scripts/citations.py apply body.md plan.json --output demo-output
~~~

示意结果为 `Calibration was assessed at the bench [1]. Drift denotes the change from baseline [1].`。`manuscript.md` 和 `references.md` 使用同一份书目。`result.json` 可核对两处引文的旧标记、原行列、记录 ID、新标记和证据用途，覆盖计数中只有漂移定义计入 `supported_locations`。脚本的结构化字段可以直接取用，评测交付时核对案例 `output_contract` 并填齐其指定字段。发现未分类的候选时，保留原稿和已有旧表，完成分类再执行。
