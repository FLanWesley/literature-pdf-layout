---
name: evidence-linked-nanopublications
description: Turn research passages, findings, or tables into atomic scientific claims with source-level evidence, qualifiers, confidence rationale, and four-graph Nanopublication exports in TriG.
---

# 有原文依据的 Nanopublication

读取 `/input/case.json`、`task.md` 和实际材料，确认断言的范围、数量、语言、来源版本及 `output_contract`。按材料和任务范围抽取，有足够依据的断言可分别检索、审阅和导出。

## 拆分和核对断言

1. 一条断言写一个可独立判断的主语、关系和对象。能分别在原文核验的观察值、组间比较和作者解释分别成条。合用才能成立的条件留在同一条 `qualifiers` 中，例如样本、比较基线、计算口径、温度、时间、测量指标、样本量或区间。保留原单位、精度、比较方向和否定范围。
2. `relation` 用稳定的小写蛇形命名。测量值用 `measured_value`，比较用 `higher_than` 或 `lower_than`，关联用 `associated_with`，统计上未检出差异用 `no_detected_difference`，因果用 `causes`。需要其他关系时用简明的具体名称。未检出差异与证明相等分开，相关与因果分开，作者报告的解释与读者推论分开。把原文术语保留在 `assertion` 或 `qualifiers`。
3. 绑定最小充分证据。数值从具体行列或子图读出时，同时检查标题、表头、单位和脚注。必要时分别绑定结果位置和定义条件的位置。一条证据可带 `support`、`context` 或 `contradicts` 关系，关系写在断言的 `evidence_links` 上。缩小到能定位的原文短引及所在小节、段落、行号、表格行列或图号。按图估读时写明估读。
4. `assessment` 用 `direct`、`inferred`、`unresolved` 或 `conflict`。在 `confidence_basis` 写出判断依据。推论需要可核对的前提和推导，且说明推论的作者归属。对不在任务范围、证据不足或互相冲突的内容明确记录原因。遇到同一结论在多处出现，可合并其证据。保留样本、版本、对象或条件不同的断言。

遇到消融比较、统计否定、阈值、版本差异或跨表取证时，可查看 [断言与证据样例](references/extraction-examples.md) 选择对应的拆分方式。

## 输入与证据核验

用 UTF-8 JSON 写 `/app/work/draft.json`。保留原始 `case_id`、`input_id`、`status` 和案例需要的其他字段。默认结构用 `result.claims`、`sources`、`evidence`、`uncertainty`、`changes`。下例给出可运行的最小结构。

- `sources` 的 `id` 标识本次资料，`file` 使用材料目录下的相对路径。记录可查到的 `title`、有序的 `authors`、`year`、`version`、`doi`、`url` 或数据集标识 `identifier`。元数据未知时省略或记为 `null`，在 `uncertainty` 说明重要缺口。全文、摘要和版本不同的资料各自编号。
- `evidence` 每项包括 `id`、`source_id` 和具体 `locator`。PDF 用从 1 起的物理 `page`，可在 `locator` 补充印刷页码。文本或表格逐行可定位时给 `lines: [起行, 止行]`。文字模式默认用 `mode: "text"` 与可在所指页段找回的 `quote`。OCR 或其他工具导出的 PDF 逐页转写，可由同一 `source` 的 `page_text` 指定 UTF-8 文件，按物理页以换页符 `\f` 分开，最后一页也加换页符并保留空页。将转写与原页的关键字形和数字对照。
- 图片、扫描和难转文本的表格可用 `mode: "visual"`，同时填写所看的页、图面或表格行列和 `observation`。先打开原图核对再记录。图文错序时按版面分栏取文；材料缺失、加密或无法清楚读数时留下人工接管位置。脚本只检查视觉证据的文件和定位字段。
- `claims` 包含唯一 `id`、`subject`、`relation`、标量 `object`、可选 `unit`、`assertion`、`assessment`、`confidence_basis`、`evidence_links`。`polarity` 为 `affirmed` 或 `negated`，默认 `affirmed`。`qualifiers` 可含字符串、数值或布尔值。需要保留超出通常数字精度的原始量值时，用字符串存原样。人工更正时在 `changes` 记断言 ID、改动和原文依据。

## 执行与交付

使用 Python 3.10+ 标准库。默认按页调用环境自带的 `pdftotext`，也支持逐页转写，以及直接读取 UTF-8 文本。`--materials` 指向实际文件和转写所在目录。文件分散时可按原名复制到 `/app/work` 的共同目录，并保留原路径、物理页号和文件版本信息。

```bash
python3 -B /skills/weekly-skill/scripts/nanopublications.py /app/work/draft.json --materials /input --output /app/output
```

交付 `result.json` 和 `nanopublications.trig`。脚本核对材料、原文短引的定位、引用 ID 及导出所需的正向证据。未通过的断言仍留在 JSON，通过 `export_status` 和 `uncertainty` 标出冲突或证据缺口，TriG 链接为 `null`。按题面字段与类型调整最终 `result.json`，保留原始标识、结构化断言、证据和来源、运行状态、不确定性以及变化记录。状态按实际情况映射到 `success`、`partial`、`unavailable` 或 `failed`。脚本核验后，还要检查原文是否支持主语、方向、限定词和比较基线。长任务可先保存和导出已核对的一批，再补全。

TriG 文件可容纳多条 Nanopublication，用 `result.claims[].nanopub_uri` 定位各自独立的 head、assertion、provenance 和 publication info 图。断言图使用带限定条件的 RDF 陈述节点。证据和论文来源放在 provenance 图，生成者和生成时间放在 publication info 图。生成物采用本地可复现标识，适合离线交换。需要可公开注册的签名或 Trusty URI 时，使用案例指定的签名与发布流程。

格式参考 [Nanopublication Guidelines](https://nanopub.net/docs/guidelines/) 和 [W3C TriG](https://www.w3.org/TR/trig/)。

## 最小示例

以下为虚构输入。在 Skill 目录下，把这一行存成 `demo.txt`。

```text
At 20 °C, the coated group showed a mean drift of 3 mV.
```

把下列内容存成 `draft.json`。

```json
{
  "case_id": "demo",
  "input_id": "demo.txt",
  "status": "success",
  "sources": [{"id": "S1", "file": "demo.txt", "title": "虚构的漂移测量记录"}],
  "evidence": [{"id": "E1", "source_id": "S1", "locator": "正文第 1 行", "lines": [1, 1], "quote": "At 20 °C, the coated group showed a mean drift of 3 mV."}],
  "result": {"claims": [{
    "id": "C1", "subject": "涂层组的平均漂移", "relation": "measured_value", "object": 3, "unit": "mV",
    "assertion": "20 °C 时涂层组的平均漂移为 3 mV。", "qualifiers": {"temperature": "20 °C"},
    "assessment": "direct", "confidence_basis": "原句同时给出了温度、组别、数值和单位。",
    "evidence_links": [{"id": "E1", "role": "support"}]
  }]},
  "uncertainty": [],
  "changes": []
}
```

```bash
python3 -B scripts/nanopublications.py draft.json --materials . --output demo-output
```

示意输出中，`E1.verification` 为 `text_match`，`C1.nanopub_uri` 为本次生成的 `urn:uuid:…`，`C1.artifact` 指向 `nanopublications.trig`。该文件含这一条断言的四个 RDF 命名图，溯源图能从断言走到 `E1` 和 `demo.txt`。
