# 局部编辑示例

用 `python3 -B scripts/deck.py start.pptx` 得到版式、实际页与形状 ID、表值和图片指纹。以下为虚构示例。替换图的路径相对于计划文件。

~~~json
{
 "case_id":"demo","input_id":"demo-deck",
 "edits":[
  {"slide":2,"shape_id":"5","mode":"exact_run","before":"旧校准","after":"新校准","source":"更正说明第 1 条"},
  {"slide":2,"shape_id":"7","mode":"table_cell","row":2,"column":2,"before":"3.2 mV","after":"3.4 mV","source":"demo.csv 第 2 条记录"},
  {"slide":2,"shape_id":"8","mode":"picture","file":"corrected.png","before_sha256":"填写实际检查得到的原图 SHA-256","source":"更正说明附件 A"}
 ],
 "native_notes":[{"slide":2,"notes":"说明校准后读数为 3.4 mV。","sources":["demo.csv 第 2 条记录"]}],
 "notes":[{"slide":2,"claim":"校准读数","notes":"说明测量条件。","sources":["demo.csv 第 2 条记录"]}]
}
~~~

~~~bash
python3 -B scripts/deck.py start.pptx --plan edit.json --out output
~~~

示意输出含 `presentation.pptx`、`speaker-notes.md` 与 `slide-evidence.json`。后者列出实际改动、图片前后指纹及包内新增和变动的部件。逐项核对渲染和科研来源后再填写案例最终结果。精确文字改动须在单个原文本 run 内唯一命中，整块文字替换按原值匹配。行、列、页号从 1 开始。

从模板新建时，提供 `slides`，每页指定实际 `layout` 部件路径、从占位符索引到文本的 `placeholders`，以及可选 `images`，每个图片包含 `file`、`box_inches`、`source`。模板与输入图均由案例提供；支持内嵌 PNG/JPEG。保留原文件以便逐轮比对。
