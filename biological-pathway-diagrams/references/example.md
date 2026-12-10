# 调用示意

这是用于说明图形语法的虚构观察资料。两个实体同处一个区室，资料记录的是结合。图上的关系以 `id` 和原文坐标关联。

~~~json
{"title":"区室中的两个实体","size":[540,250],"case_id":"demo",
 "panels":[{"id":"area","box":[20,56,500,150],"label":"胞质","source":"demo.txt line 1"}],
 "nodes":[{"id":"x","box":[50,108,145,52],"label":"实体 A","source":"demo.txt line 1"},
          {"id":"y","box":[345,108,145,52],"label":"实体 B","source":"demo.txt line 1"}],
 "edges":[{"id":"bind","from":"x","to":"y","kind":"binding","source":"demo.txt line 2"}],
 "legend":{"binding":"结合"}}
~~~

~~~bash
python3 -B scripts/diagram.py pathway.json --out output
~~~

示意结果为 `figure.svg` 与 `figure-evidence.json`。为复杂走线提供 `points`。`kind` 可用 `activates`、`inhibits`、`binding`、`transports`、`modifies`、`associates`、`flow` 或 `uncertain`。编辑已存在的 SVG 用 `--original-svg baseline.svg`，计划中用 `edits` 给出各元素的 `id`、`field`、`before`、`after` 和 `source`。仅用材料能核实的关系。
