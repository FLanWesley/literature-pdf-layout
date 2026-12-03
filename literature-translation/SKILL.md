---
name: evidence-aligned-translation
description: Translate scientific papers or specified sections into the requested language with a locked glossary, aligned source and target paragraphs, and an auditable check for missing passages, altered values, citations, and formulas.
---

# 可追溯的科研文献翻译

为每个待翻译段落保留原文、译文和定位。脚本先标记确定的术语译名及需要原样保留的内容，再核对标记和段落覆盖率并回填。译文由运行 Skill 的 Agent 生成。

## 确定范围和术语

1. 在比赛环境读取 `/input/case.json`、`task.md` 和任务指定的实际材料。以 `output_contract` 为输出依据，核对目标语言、页段范围和要求保留的图表、公式或引文。
2. 按原阅读顺序写 UTF-8 的 `/app/work/segments.jsonl`。每行包含稳定的 `id`、逐段原文 `text`、`source` 和可选 `kind`。`source.file` 填原文件名，再给物理页码、章节、段号、句子编号区间或表格行列。跨页续段使用同一 ID 并列出相关页。题注和表头需要翻译时单独编号。
3. 先对照全文高频术语和首次定义写 `/app/work/glossary.json`。格式为 `{"source term":"target term"}`，按原文精确匹配，分别列出确认是同一概念的大小写、单复数或其他原文变体。对多义术语结合上下文决定译法。公式、引用和实测量值可用段落的可选 `keep` 数组逐字指定。

### 定位或取文遇到缺口

- 排版复杂的 PDF 先按列或区域读取，结合渲染页检查段落接续和图文位置。文字层缺失时使用环境提供的 OCR，记录物理页和 OCR 来源。用原图复核关键字形、数值和公式。
- 已定位但无法读取的段落保留 ID 和 `source`，填 `"text":null` 以及 `read_error`，说明缺失的区域和原因。整份材料缺失时按案例约定输出失败或无法判断状态与已知来源位置。

## 执行和复核

用 Python 3.10 或更新版本运行标准库脚本。比赛中的脚本位于 `/skills/weekly-skill/scripts/translation.py`。下例中术语表可选，省略 `--glossary` 即可直接保护原文要素。

```bash
python3 -B /skills/weekly-skill/scripts/translation.py prepare \
  --segments /app/work/segments.jsonl \
  --glossary /app/work/glossary.json \
  --output /app/work/prepared.jsonl
```

逐批读取 `prepared.jsonl` 的 `id` 和 `protected_text`，结合相邻段落翻译到目标语言。保留每个标记恰好一次。标记可随语序移动，数值及引文仍须归属于原来的对象、比较组或结论。对否定、限定范围、指代、比较方向和因果关系逐句对照原文。对需要进一步复核的译法，写明对象、依据或不确定项。

每完成一批，把同一 `id` 的译文写入 `/app/work/translations.jsonl`。每行含 `id`、尚带标记的 `translation` 和可选的 `uncertainty` 字符串数组。无法译出的段落用 `"translation":null` 配合原因。每个 ID 对应一条翻译记录。按任务时限尽早保存已完成批次。

```bash
python3 -B /skills/weekly-skill/scripts/translation.py assemble \
  --prepared /app/work/prepared.jsonl \
  --translations /app/work/translations.jsonl \
  --case /input/case.json \
  --output /app/work/aligned.json
```

- `segments` 按源文顺序给出双语对照，`source` 记录可回查的位置。`coverage` 统计结构检查通过、有待复查及未译的段落，`glossary` 列出本次实际回填的术语。
- `uncertainty` 标记缺段、重复或无来源 ID、缺失或错置的标记、译文新增的疑似数值或引用、原始材料缺口及人工复核意见。标记有缺失、重复或串段时，该段译文留空。结构检查后的语义审核以原文为据。
- 默认保护美元符号或 LaTeX 标明的公式、方括号数字引文、常见带单位数值及可识别的子图编号。复杂公式、作者年份引文及非标准单位可在 `keep` 中补充原文字面值。优先复核表格行列、公式上下标和版面歧义。
- 处理发现的问题后重新组装。对实际更正记录段落 ID、原译法、修改和原文依据。根据 `output_contract` 生成 `/app/output/result.json`，保留原始 `case_id` 及全部约定字段。`input_id` 默认使用案例提供的值，也可通过 `--input-id` 传入任务指定的材料标识。对齐结果、定位、运行状态和不确定性应随最终产物交付。需要 Word 等可编辑产物时按约定提供，并检查真实 PDF 或 PNG 预览。

## 最小调用示例

以下是独立示例。命令从 Skill 目录运行。

```bash
cat > segments.jsonl <<'EOF'
{"id":"p1","source":{"file":"demo.txt","paragraph":1},"text":"Drift was 2.5 mV [3]."}
EOF
printf '%s\n' '{"Drift":"漂移"}' > glossary.json
printf '%s\n' '{"case_id":"demo","input_id":"demo-material"}' > case.json
python3 -B scripts/translation.py prepare --segments segments.jsonl --glossary glossary.json --output prepared.jsonl
cat > translations.jsonl <<'EOF'
{"id":"p1","translation":"[[LT1_1]]为 [[LT1_2]] [[LT1_3]]。"}
EOF
python3 -B scripts/translation.py assemble --prepared prepared.jsonl --translations translations.jsonl --case case.json --output result.json
```

示例输出节选。

```json
{
  "case_id": "demo",
  "input_id": "demo-material",
  "status": "success",
  "segments": [{
    "id": "p1",
    "source": {"file": "demo.txt", "paragraph": 1},
    "source_text": "Drift was 2.5 mV [3].",
    "translation": "漂移为 2.5 mV [3]。",
    "status": "ready"
  }],
  "uncertainty": []
}
```
