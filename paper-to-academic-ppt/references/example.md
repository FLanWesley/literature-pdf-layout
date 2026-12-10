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

示例输出为带原生备注的 `presentation.pptx`、`speaker-notes.md` 和 `slide-evidence.json`。图像项可在该页的 `images` 中提供 `file`、`box_inches` 和 `source`。坐标按左、上、宽、高填写。PNG 自动等比放入图框，JPG 可以指定 `image_size` 原始像素宽高。导出和目视检查后填充案例结果。

裁取论文里的真实图表时，先用页图核定裁取范围。例如 `figures.json` 设为 `{"figures":[{"id":"f1","page":3,"label":"Fig. 1","bbox_pt":[54,160,490,410]}]}`，四个坐标从按原 PDF 方向渲染后的页面左上角起计，单位为点。保留图号、图例和必要轴标。

~~~bash
python3 -B scripts/crop.py paper.pdf figures.json --out crops
~~~

得到 `crops/f1.png` 和 `crops/crop-evidence.json`，从计划相对路径引用该图。打开裁图和最终幻灯片核对图元尺寸与证据范围。
