# 接口示例

虚构的说明第 2 行描述传感器输出到记录仪输入。

~~~json
{"title":"Bench measurement","case_id":"demo","size":[640,250],
 "nodes":[{"id":"sensor","label":"Sensor","box":[35,94,165,50],"source":"bench.txt line 1","ports":{"out":[1,0.5]}},
          {"id":"recorder","label":"Recorder","box":[420,94,165,50],"source":"bench.txt line 1","ports":{"in":[0,0.5]}}],
 "edges":[{"id":"wire","kind":"signal","from":"sensor","from_port":"out","to":"recorder","to_port":"in","source":"bench.txt line 2"}],
 "legend":{"signal":"Measurement signal"}}
~~~

~~~bash
python3 -B scripts/diagram.py apparatus.json --out output
~~~

示例产物为 `figure.svg` 和带端口证据的 `figure-evidence.json`，其中 `routing_checks` 记录实走路径及部件相交检查。每个 `box` 包含左、上、宽、高。端口的两个坐标相对部件范围从 0 到 1，其中至少一个位于边界。默认寻找避开部件的折线路径。需要指定通道时按顺序提供水平/垂直路段的内部拐点 `waypoints`，也可用 `label_at` 放置标注。可用 `material`、`signal`、`control`、`flow`、`associates`、`uncertain` 类型。对原 SVG 的精确改动使用 `--original-svg baseline.svg` 以及计划中的 `edits`，每项提供 `id`、`field`、`before`、`after`、`source`。
