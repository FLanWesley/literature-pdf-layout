---
name: literature-pdf-layout
description: Parse research PDFs with text-layer geometry, especially single- and two-column papers with spanning blocks. Use for reading order, section and table localization, source coordinates, and extraction gaps.
---

# 科研 PDF 版面解析

用 PDF 字词坐标恢复单栏和双栏阅读顺序。每个文本行或线框表格都有块 ID、物理页码和原文坐标，可按题面组成段落与证据链。

## 在评测环境中运行

1. 读取 `/input/case.json` 和同目录的 `task.md`，找到实际 PDF 和本案例的 `output_contract`。原文件决定文献内容和材料标识。先核实任务要求的页范围、字段以及是否需要图表和公式。
2. 使用 Python 3.10+ 和 `pdfplumber`。`requirements.txt` 固定了验证版本。若评测镜像缺少依赖且允许安装，执行 `python3 -m pip install --target /app/work/pdf-deps -r /skills/weekly-skill/requirements.txt`，将该目录加入 `PYTHONPATH`。`pdftoppm` 和 `tesseract` 仅用于相应页面的人工核查或 OCR，调用前确认可用。
3. 运行脚本，尽早得到可核验的文本、页布局和缺口列表。`--case` 保留原始 `case_id` 和案例直接给出的 `input_id`。若材料标识位于材料条目中，用 `--input-id` 传入该标识。没有指定标识时使用 PDF 文件名。

   ```bash
   python3 -B /skills/weekly-skill/scripts/parse_pdf.py "$pdf" \
     --case /input/case.json --output /app/work/layout.json
   ```

4. 按 `output_contract` 写 `/app/output/result.json`，使用原始 `case_id`，逐项填入约定字段。用 `layout.json` 的 `input_id` 标明输入，按任务从 `pages` 提取主结果，从 `sources` 与原文块得到证据定位，结合实际核验更新 `status` 和 `uncertainty`，记录实际修正。把任务要求的附件放在 `/app/output`。中间文件留在 `/app/work`。

## 读取结果和核查方法

- `pages[].page` 是从 1 开始的物理页码。印刷页码如与物理页码不同，可同时记录。`bbox_pt` 使用左上原点的 PDF 点数 `[x0, top, x1, bottom]`。表格单元格和图像区域沿用相同坐标。
- `sources` 通过材料标识与物理页码指向原 PDF。用主结果 `pages[].blocks[]` 的块 ID 与 `bbox_pt` 继续定位文本行、题注或表格。图像区域可在 `image_regions_pt` 中定位。
- `reading_order` 是正文、标题候选、题注、脚注候选和线框表格的块 ID 顺序。根据同一列在相近高度出现的成对文本区间识别栏间空白。跨栏块划分阅读区域，每个区域先读左列再读右列。重复的页眉页脚和明显的页号保存在 `blocks`，带 `margin` 标记。
- 按任务要求汇总相邻文本行。逐页核实单双栏转换、跨栏标题、段落缩进及页末续接。跨页续接可同时引用两页的块 ID。标题、题注和脚注分类来自版式线索，正式章节层级依据原文核定。
- 线框表格按 `cells[行][列]` 提供文字与坐标。`null` 表示这个逻辑位置未检测到独立的单元格，复核合并单元格时以原表格为据。无线框表、复杂跨页表和公式按任务需要查阅原页，保留行列标题、符号、单位和原文位置。
- 至少核对决定结论的原文位置。证据应带输入标识、物理页码、块 ID 或坐标，以及支持结论的短引文。引用数值和符号时检查正负号、上下标、希腊字符、单位、比较组及限定条件。

## 扫描页与解析缺口

- `uncertainty` 记录缺口原因和可复查的页码。用实际页图核查无可抽取正文、疑似大幅栅格页、无法映射的字符或旋转文字。对扫描页，可用 `pdftoppm -f "$page" -l "$page" -r 300 -png -singlefile "$pdf" "$prefix"` 渲染，按布局裁出各栏并以已安装的语言包运行 `tesseract "$image" stdout -l "$lang" --psm 6 tsv`。保留 OCR 来源、页码和区域。以 300 DPI 的像素坐标定位时，按 `72/300` 换算，并加回裁图偏移。
- 对复杂多栏、旋转边注、公式错位和缺字，优先核对渲染图。记录实际更正的原值、修正值和依据。无法可靠辨认时按案例约定记录缺口和人工接管位置。
- 脚本用 `success` 表示完成抽取，用 `partial` 表示抽取存在缺口。读取失败时写入 `status: failed` 与异常原因并返回退出码 2。能抽取部分内容时保留已经核实的结果，按案例约定标明未报告、材料缺失、无法辨认或运行失败。

## 最小调用示例

用 ReportLab 生成独立的示例输入。实际案例直接读取平台提供的 PDF。

```bash
python3 - <<'PY'
from pathlib import Path

from reportlab.pdfgen import canvas

pdf = canvas.Canvas("example.pdf", pagesize=(612, 792))
pdf.setFont("Helvetica-Bold", 15)
pdf.drawString(54, 730, "Reading scholarly PDFs across two columns")
pdf.setFont("Helvetica", 10)
for index in range(5):
    y = 680 - index * 15
    pdf.drawString(54, y, f"Left line {index + 1} documents an original observation.")
    pdf.drawString(331, y, f"Right line {index + 1} gives the corresponding analysis.")
pdf.save()
Path("example-case.json").write_text(
    '{"case_id":"demo-case","input_id":"demo-source"}\n', encoding="utf-8"
)
PY
python3 -B scripts/parse_pdf.py example.pdf --case example-case.json --output example-layout.json
```

示例输出节选。跨栏标题之后依次读取五行左栏和五行右栏。

```json
{
  "case_id": "demo-case",
  "input_id": "demo-source",
  "input": "example.pdf",
  "status": "success",
  "pages": [{
    "page": 1,
    "layout": "two_column",
    "reading_order": ["p001-b001", "p001-b002", "p001-b003", "p001-b004", "p001-b005", "p001-b006",
                      "p001-b007", "p001-b008", "p001-b009", "p001-b010", "p001-b011"]
  }],
  "sources": [{"input_id": "demo-source", "page": 1, "bbox_pt": [0, 0, 612, 792]}],
  "uncertainty": []
}
```
