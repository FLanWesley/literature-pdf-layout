# 模板适配示例

虚构示例把原稿第 1 页形状 5 写入目标页的标题占位符。先扫描两份真实文件，使用实际的 ID 和版式路径。

~~~json
{"case_id":"demo","input_id":"source-deck",
 "slides":[{"layout":"ppt/slideLayouts/slideLayout4.xml",
   "bindings":[{"source_slide":1,"source_shape_id":"5","target_placeholder":"0"}],
   "placeholders":{"1":"Case-provided comparison"}}],
 "notes":[{"slide":1,"claim":"Matched experiment","notes":"Explain the source comparison.","sources":["source.pptx slide 1","paper.pdf p. 3 Table 1"]}]}
~~~

~~~bash
python3 -B scripts/deck.py template.pptx --source-deck source.pptx --plan adapt.json --out output
~~~

示意结果为 `presentation.pptx`、讲稿和 `slide-evidence.json`。必须根据实际题意列全需迁移对象。图片可由每页 `images` 的 `file`、`box_inches` 和 `source` 指定。用原图宽高比设置左、上、宽、高。渲染检查后按案例要求补齐最终结构化结果。
