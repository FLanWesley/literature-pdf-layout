# 模板调用示例

先运行 `python3 -B scripts/deck.py template.pptx` 查看当前模板里实际存在的版式和占位符。以下是虚构的两页汇报示例。布局路径与字段编号应替换为实际模板值。

~~~json
{"case_id":"demo","input_id":"demo-paper",
 "slides":[
   {"layout":"ppt/slideLayouts/slideLayout1.xml","placeholders":{"0":"Calibration under matched conditions"}},
   {"layout":"ppt/slideLayouts/slideLayout2.xml","placeholders":{"0":"The readings agree within 0.2 mV","1":"Paired measurements at 24 h"}}
 ],
 "notes":[{"slide":1,"claim":"Calibration under matched conditions","notes":"20 s. State the research question.","sources":["demo.pdf p. 1"]},
          {"slide":2,"claim":"The readings agree within 0.2 mV","notes":"45 s. Point out the paired comparison.","sources":["demo.pdf p. 3, Table 1"]}]}
~~~

~~~bash
python3 -B scripts/deck.py template.pptx --plan deck.json --out output
~~~

示例输出为 `presentation.pptx`、`speaker-notes.md` 和 `slide-evidence.json`。图像项可在该页的 `images` 中提供 `file`、`box_inches` 和 `source`。用实际素材的宽高比选框，坐标按左、上、宽、高填写。要按原顺序局部编辑，省略 `slides`，用 `edits` 的页号、`shape_id`、`before` 和 `after` 锁定修改位置，证据可同步写入 `notes`。导出和目视检查后填充案例结果。
