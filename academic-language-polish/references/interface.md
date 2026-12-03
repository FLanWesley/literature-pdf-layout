# 编辑接口与示例

依赖 Python 3.10+ 标准库。`show` 将原稿中由空行分开的段落编号，JSON 的 `paragraph` 使用该整数编号。

| 字段 | 说明 |
| --- | --- |
| `edits[]` | `paragraph`、原稿中在该段唯一出现的 `before`、`after`、`type` 和具体 `reason`。类型可使用 `grammar`、`syntax`、`terminology`、`register`、`clarity`、`punctuation`。多处同形文本需用较长的局部上下文确定位置。各改动范围互不重叠。 |
| `locks[]` | `paragraph` 和 `text`，后者来自原段落，锁定该段每个同样的字面值。适用时锁定组名、实验条件、来源术语和其他不应变化的证据。 |
| `uncertainty[]`、`status` | 使用 `paragraph` 与 `reason` 记录作者需确认的问题。若任务范围确有未完成部分，可填写 `status: "partial"`。脚本退回修改时也会标为 `partial`。 |

附带最小示例。原稿 `original.md` 如下。

~~~text
The coated group were evaluated at 20 °C.
~~~

将改动写为 `edits.json`。

~~~json
{"edits":[{"paragraph":1,"before":"were evaluated","after":"was evaluated","type":"grammar","reason":"单数主语 group 与 was 一致。"}],"locks":[{"paragraph":1,"text":"coated group"}],"uncertainty":[]}
~~~

~~~bash
python3 -B scripts/polish.py apply original.md edits.json --output demo-output
~~~

示意产物 `polished.md` 内容为 “The coated group was evaluated at 20 °C.”。`result.json` 内的 `changes` 记录该处改动的原稿段号、行号、前后文本、类型和理由。比赛时传入 `--case` 保留实际案例标识。若案例指定自己的文件名或输出字段，可用 `--name` 并按约定映射最终 JSON。
