# 调用示例

虚构材料表 1 报告 24 h 后检测到 3.2 mV。来源定位和限定条件随结果一起保留。

~~~json
{"case_id":"demo","title":"One-page measurement summary","size":[840,340],
 "nodes":[{"id":"method","box":[35,128,185,62],"label":"Measure at 24 h","source":"example.txt line 2"}],
 "results":[{"id":"reading","box":[415,100,280,108],"label":"Observed reading","value":"3.2 mV","context":"At 24 h","source":"example.txt Table 1 row 2"}]}
~~~

~~~bash
python3 -B scripts/diagram.py abstract.json --out output
~~~

示例生成 `figure.svg` 和证据记录，再用实际工具渲染导出。可增加 `panels`、`nodes` 和 `edges`。图像元素给 `id`、`box`、计划文件相对路径 `file` 及 `source`，支持嵌入真实 PNG/JPEG，保留宽高比。所有 `box` 顺序为左、上、宽、高。图例和标签用材料的语言。
