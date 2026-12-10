# 局部编辑示例

用 `python3 -B scripts/deck.py start.pptx` 得到实际页和形状 ID。以下为虚构例子，在第 2 页的某个文本 run 更正测量值。

~~~json
{"case_id":"demo","input_id":"demo-deck","edits":[
 {"slide":2,"shape_id":"5","mode":"exact_run","before":"3.0 mV","after":"3.2 mV","source":"demo.csv record 2"}
],"notes":[{"slide":2,"claim":"Calibration reading","notes":"Read the corrected value.","sources":["demo.csv record 2"]}]}
~~~

~~~bash
python3 -B scripts/deck.py start.pptx --plan edit.json --out output
~~~

示意结果为带局部编辑的 `presentation.pptx`、逐页文稿和结构证据。一次精确改动需要在原单个 run 中唯一命中。省略 `mode` 时按调查所得整块原文字匹配。要从模板新建，提供 `slides`，每项使用实际 `layout` 部件路径和由占位符索引到文本的 `placeholders`，以及可选图片 `file`、`box_inches`、`source`。指定案例输出需要按实际原约定补齐。
