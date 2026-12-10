# 最小调用

以下为虚构示例，假定来源第 2 行规定先取样再测量。像素尺寸也可按任务更换。节点标签使用换行符表达多行。多跳折线可给 `points`，按从源到目标的次序列出边界锚点和拐点。面板用同样的 `box` 格式提供左、上、宽、高。可用边类型为 `flow`、`activates`、`inhibits`、`associates` 和 `uncertain`。

~~~json
{
  "case_id":"demo",
  "input_id":"demo-notes",
  "title":"取样与测量",
  "size":[640,240],
  "nodes":[
    {"id":"sample","label":"取样","box":[32,91,215,58],"style":"input","source":"notes.txt line 2"},
    {"id":"measure","label":"测量","box":[389,91,215,58],"style":"result","source":"notes.txt line 2"}
  ],
  "edges":[{"id":"sample-to-measure","from":"sample","to":"measure","kind":"flow","source":"notes.txt line 2"}],
  "legend":{"flow":"先后顺序"}
}
~~~

~~~bash
python3 -B scripts/diagram.py figure.json --out output
~~~

示例结果是 `figure.svg` 和 `figure-evidence.json`。用渲染器生成预览后复核。编辑时提供 `--original-svg initial.svg`，将计划换为 `{"case_id":"demo","edits":[{"id":"step-label","field":"text","before":"旧名称","after":"新名称","source":"edit.md line 2"}]}`。文字层与嵌套 tspan 按原图实际 ID 定位。源值校验可防止对错误版本应用改动。
