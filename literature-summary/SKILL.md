---
name: evidence-linked-paper-notes
description: Summarize a research paper into section-aligned, reusable notes covering its question, data, methods, findings, conclusions, and limitations. Link each substantive note to a verifiable passage, figure, table, or equation in the supplied materials.
---

# 有原文定位的论文笔记

给定论文、节选或附录，先还原作者的章节和论证顺序，再提炼可以单独引用和核对的笔记。按任务指定的语言、范围和详细程度输出。

## 找到真实章节和证据

1. 先读 `/input/case.json`、`task.md` 和指定材料。保留原始 `case_id` 与材料标识，确认涉及的论文版本、页段、提问及 `output_contract`。只用实际可读材料确定文章内容。提供多份材料时给各文件独立定位，避免把正文与补充材料混作同一页。
2. 对 PDF 用书签、目录或标题及相邻页建立章节顺序。按原文保留章节名、编号和父子关系。摘要可用来导航，主要发现需回到结果、表图及讨论核对。节选、无标题短文和综述按实际结构组织，使用可核对的段落标签。用分页抽取文本作为导航，结合原页面确认双栏顺序、跨页段落、表头和公式。
3. 逐节记下对研究问题有影响的事实。优先为关键结果同时找到方法条件和结果证据。长文先检查章节和图表分布，再按章节分批读源文和保存已完成的笔记。跨章节复用同一个证据 ID，避免重复摘录。

## 提炼可比较的笔记

- `question` 研究问题、对象和设计所能回答的范围。
- `data` 数据来源、分组、样本量、时间与纳入范围。分清原始样本、分析样本和子组。
- `method` 设计、对照、度量、关键参数和适用条件。区分实测、模拟、推导和引用他人工作。
- `finding` 一条记录写一个主要发现。保留指标、分组、比较方向、数值、单位及原文给出的区间或显著性。核对百分比、百分点、表头单位和脚注。数值来自图上估读时写明估读，结论范围随证据保留。
- `conclusion` 作者依据哪些发现得出什么结论。相关关系、负结果和建议保留原文限定。
- `limitation` 分清作者说明的限制、从研究设计可直接确认的适用边界，以及读者推断。把读者推断标为推断并注明依据。

每节以 `id`、原文 `heading`、上级 `parent_id`（如有）、指回该节的 `evidence_ids` 和 `notes` 表示。节内笔记包含 `id`、类别 `kind`、自足的 `text`、`evidence_ids` 和必要的 `conditions`。章节与类别分别保留，便于按论文顺序阅读，也便于按类别横向比较。把结论所在段落、量值所在表格和决定外推范围的条件关联到同一条笔记。摘要和表格数值有分歧时分别定位并写清分歧的对象与范围。

## 核对定位并交付

证据表 `evidence` 每项有唯一 `id`、实际 `file` 与窄范围定位。PDF 的 `page` 用从 1 起的物理页序，印刷页码如需要放入 `locator`。文本证据用 `lines: [起行, 止行]` 和该范围内短的原文 `quote`，PDF 行号来自该页的抽取文本。章节名、段落编号可以放入 `locator`。视觉证据用 `mode: "visual"` 和 `locator`，具体到图号和子图、表号及行列或公式编号，结合原页核对读数和脚注。

适用时用随附的 `scripts/evidence.py` 固定行号并检验引用。脚本使用 Python 3.10+ 标准库，PDF 默认调用环境提供的 `pdftotext`，UTF-8 文本直接读取。在比赛中用 `/skills/weekly-skill/scripts/evidence.py` 作为脚本路径。

```bash
mkdir -p /app/work /app/output
python3 -B /skills/weekly-skill/scripts/evidence.py index /input/paper.pdf /app/work/paper-index.json
python3 -B /skills/weekly-skill/scripts/evidence.py show /app/work/paper-index.json --page 3 --lines 10 28
python3 -B /skills/weekly-skill/scripts/evidence.py check /app/work/notes.json /app/work/paper-index.json
```

按实际文件名替换 `paper.pdf`。多份材料分别建索引，核验时传入用到的所有索引。重名文件可用 `index --name` 指定可区分的实际相对路径。复杂版面的文献可用 `--page-text` 导入按原 PDF 物理页以换页符 `\f` 分隔的 UTF-8 取文，保留空页占位。抽取结果只剩页眉页脚或段落错序时，先查看原页，再按栏取文或做 OCR。用原图复核关键值，并注明 OCR 来源。图像可读而文字层有缺口时使用视觉定位。材料缺失、加密、关键页无法读或时间耗尽时按实际缺口保留已读部分，注明文件页段和可人工接管处。

脚本检查页行范围、引文能否在指定位置找回，以及章节和笔记的证据引用是否有效。复核时仍需逐条对照证据是否支持具体表述，尤其是基线、限定词和跨表数字。对照任务问题、原文章节和六类笔记逐项查漏，材料中找不到的必要信息留在 `uncertainty`。更正数字、归属或定位时在 `changes` 记下笔记 ID、修改和依据。

完整结果写入 `/app/output/result.json`，遵从案例 `output_contract` 的字段、类型和其他交付要求。可先用下例的结构在 `/app/work/notes.json` 组织和核验，再映射到案例要求的字段。无额外约定时采用该结构。`result` 内保留论文身份（可知时含标题、作者、年份和 DOI）、章节与笔记。`uncertainty` 逐项写 `scope`、`reason`、`detail` 和相关 `evidence_ids`。区分原文未报告（`not_reported`）、材料不足或不可读（`unavailable`）、材料冲突（`conflict`）和读者推断（`inference`）。发现有缺失的必要章节或任务要求时填写 `partial`，完全没有可用结果时按原因填写 `unavailable` 或 `failed`，可输出所要求的笔记时填写 `success`。按案例提供的状态词映射。保留原始标识的值与类型。案例要求附加笔记文件或其他可编辑产物时一起交付，Office 产物按运行约定生成并检查真实预览。

## 最小示例

以下为虚构材料和示意输出。从 Skill 目录运行，`demo.txt` 为两行 UTF-8 文本。

```text
2 Results
At 20 °C, the mean drift was 3 mV in the coated group and 5 mV in the control group.
```

```bash
python3 -B scripts/evidence.py index demo.txt demo-index.json
python3 -B scripts/evidence.py show demo-index.json
python3 -B scripts/evidence.py check notes.json demo-index.json
```

将根据 `demo.txt` 整理出的 `notes.json` 保存为下列内容再运行 `check`。

```json
{
  "case_id": "demo",
  "input_id": "demo.txt",
  "status": "success",
  "result": {
    "sections": [{
      "id": "s1",
      "heading": "2 Results",
      "evidence_ids": ["e1"],
      "notes": [{"id": "n1", "kind": "finding", "text": "20 °C 时，涂层组平均漂移 3 mV，对照组为 5 mV。", "conditions": ["20 °C"], "evidence_ids": ["e2"]}]
    }]
  },
  "evidence": [
    {"id": "e1", "file": "demo.txt", "lines": [1, 1], "quote": "2 Results"},
    {"id": "e2", "file": "demo.txt", "lines": [2, 2], "quote": "3 mV in the coated group and 5 mV in the control group"}
  ],
  "uncertainty": [{"scope": "n1", "reason": "not_reported", "detail": "本节选未报告误差或置信区间。", "evidence_ids": ["e2"]}],
  "changes": []
}
```
