# 最小调用示例

虚构的 `measurements.csv` 与计划使用同一工作目录。数据记录从标题行后的第一条记录起算。

~~~csv
condition,reading,sd
Low,2.50,0.10
High,3.75,0.16
~~~

~~~json
{
  "case_id":"demo",
  "input_id":"demo-csv",
  "dpi":300,
  "panels":[{"id":"a","title":"A  Sensor readings","x_type":"category",
    "xlabel":"Condition","ylabel":"Reading (mV)",
    "series":[{"id":"readings","label":"Mean ± SD","kind":"bar","file":"measurements.csv",
      "x":"condition","y":"reading","error_columns":["sd"]}]}]
}
~~~

~~~bash
python3 -B scripts/plot.py figure-plan.json --out output
~~~

示意结果有 `figure.svg`、`figure.pdf`、`figure.png` 和数据证据。按题目可设 `size_inches`、`formats`、`dpi`、`font`、`layout: [rows, columns]`、`xlim`、`ylim`、`xscale`、`yscale` 等。系列用 `where` 精确筛选数据字段，`kind` 为 `bar`、`line` 或 `scatter`，`error_columns` 可给一列对称误差或两列下/上方向的偏差量。按题目显式记录不对称区间的原始列及其转换。
