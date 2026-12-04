# 提取接口与示例

## 使用方法

依赖是 Python 3.10+ 和 `requirements.txt` 中的 `pdfplumber`。该工具读取有文本层的 PDF。扫描件的 OCR 通过评测环境提供的识别器处理。PDF 无法读取时，脚本写 `status: failed`、错误原因并返回退出码 2。提取成功且仍有缺口时写 `partial`，保留已提取内容。

- `pages[].page` 是物理页码。`bbox_pt` 从页面左上角起计，按点记录 `[x0, top, x1, bottom]`。`sources` 从输入 ID 指到原 PDF 页面。
- `reading_order` 是当前页阅读顺序对应的 `blocks[].id`。页眉页脚和旋转文字留在 `blocks` 中。`paragraphs[].block_ids` 给出同段候选的有序原行，`sections` 给出标题、候选层级和位置。核对段落和标题后按任务编排输出。
- `kind: table` 的块包含表格范围。`method: ruled` 依据边线分隔。`method: horizontal_rules` 给出 `caption_anchor`、`row_runs` 和 `column_cuts_pt`。各 `row_runs` 保留原来行片段的字词及框。列界由重复对齐的行推定。`cells` 中的 `null` 单元格是未归属位置，`null` 行表示原行片段可能跨列，须查看页图。无稳定列界时 `cells` 为空，原行仍可检查。严格的表头层级和跨页连续性需要核验。
- `uncertainty` 按页指出可能需要渲染复查的缺口。`--text-output` 生成带块 ID 的文本视图，表格行以分隔符显示。按例题的原输出约定组装最终 JSON。
- `corrections` 记录已执行的字形修正及其原始坐标。对同时满足 Computer Modern CMSY 字体、零宽度和等号同原点的否定叠印字形，恢复为 `≠`，并保留解析前的字符编码信息。其他公式和可疑符号从原页图核对。[TeX 中的否定叠印定义](https://ctan.math.utah.edu/ctan/tex-archive/macros/optex/doc/optex-doc.pdf#page=99)

## 最小示例

以一个独立的本地教学示例 `demo.pdf` 为输入。它的第一页标题为 `Laboratory records`，下一行为 `Calibration was logged.`。运行以下命令。

~~~bash
python3 -B scripts/parse_pdf.py demo.pdf --input-id demo-source \
  --output layout.json --text-output reading.txt
~~~

示意输出节选，位置和块 ID 以实际文件为准。

~~~json
{
  "input_id": "demo-source",
  "status": "success",
  "pages": [{
    "page": 1,
    "reading_order": ["p001-b001", "p001-b002"],
    "blocks": [{"id": "p001-b002", "kind": "body", "text": "Calibration was logged.", "bbox_pt": [54, 84, 159, 95]}]
  }],
  "uncertainty": []
}
~~~
