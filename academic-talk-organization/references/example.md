# 调用示例

虚构案例要求 1 页、60 秒，听众了解测量原理。先扫描真实模板中的占位符编号。

~~~json
{"case_id":"demo","audience":"实验组会","slide_count":1,"duration_seconds":60,
 "slides":[{"layout":"ppt/slideLayouts/slideLayout2.xml","placeholders":{"0":"同条件下结果可复现","1":"对照两次测量的原始读数"}}],
 "notes":[{"slide":1,"seconds":50,"claim":"同条件下结果可复现","notes":"说明比较的条件和结果量级，然后交代适用范围。","sources":["demo.pdf p. 2, Table 1"]}],
 "questions":[{"question":"只换仪器还能复现吗？","answer":"表 1 比较的是同一仪器的独立测量。","source":"demo.pdf p. 2, Table 1"}]}
~~~

~~~bash
python3 -B scripts/deck.py template.pptx --plan talk.json --out output
~~~

示意输出有一页可编辑 PPTX、50 秒讲稿、备答和证据文件。使用实际版式部件和现有占位符。可在每页填 `transition`。用起始稿改动时可省略 `slides`，通过 `edits` 指定原始页号和形状 ID，提供前后值。渲染后把实际检查结果写入最终案例 JSON。
