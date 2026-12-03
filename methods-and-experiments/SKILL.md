---
name: traceable-methods-and-experiments
description: Write reproducible Methods and Experiments from actual protocols, data documentation, configurations and run logs. Resolve settings within each recorded run, bind prose and parameter tables to the same values, and audit baseline comparability and missing evidence.
---

# 可复核的方法与实验章节

先读任务、原始材料与目标格式。比赛环境读 `/input/case.json`、任务说明和 `output_contract`。交付可直接编辑的章节、参数及复现记录。按本文的对象、实验顺序和报告要求组织，不确定项具体到受影响的设置或结论。

## 确认实际执行记录

1. **先确定材料属于哪个运行。** 对照运行编号、时间、数据及代码版本、处理阶段和实验臂。区分配置默认值、计划值、明确记录的执行值和各自来源。实际执行值有准确归属时，用它说明已运行的设置，并记录与计划或配置的差别。相同运行的可信证据有冲突时，保留两处记录并询问哪一项适用。找不到执行日志时按材料写明设置的性质。
2. **按操作顺序写方法。** 从样本或数据版本、纳入和划分开始，写清每步输入、操作、输出和判断条件。记录预处理在哪个子集拟合，验证如何调参或选检查点，测试集合如何隔离。按给定资料补足仪器、软件和代码版本、种子、重复次数、参数、单位及原始命令。分清同一样品的重复测量、多个独立样品和多个种子运行，保留计划及实测的区别。
3. **核查对照条件后解释结果。** 明确比较改变了什么、控制了什么。以实际材料核对数据、划分、样本、指标定义及方向、计算或测量预算、停止条件和重复次数。检查预算上限、实际停止位置与耗时各自的含义。声称对照条件一致时，将该句绑定所需的核查项。预算或条件不同，仍可报告同一口径的观测值，并指出混杂。显著性、跨样本泛化和可归因改进需要额外证据。

## 同一份事实记录生成正文和表格

按 [事实记录与执行示例](references/interface.md) 建立事实计划。把数字、环境、命令等有复现意义的值引用为 `{{事实ID}}`。脚本从实际 JSON 字段、CSV 单元格或文本摘录取值，使用同一已选值填正文与参数表，留存选择理由和来源。给步骤和其他非数值事实在对应段落附实际证据。保留命令中参数的原始拼写与顺序，写明数据入口和待作者确认的命令前提。

~~~bash
python3 -B /skills/weekly-skill/scripts/assemble.py /app/work/draft.json --materials /input --case /input/case.json --output /app/output
~~~

脚本使用 Python 3.10+ 标准库。材料名与含义以实际文件为准。PDF 或二进制文档可先从对应页段提取实际文本，保留原文件和物理页、图表或段落定位，再使用摘录。对照表显示实际选中记录的匹配、差异和缺口，仍需复核是否覆盖题目指定的比较维度。完稿后按读者复做的顺序通读，检查每个值归属的运行、组别和阶段，并逐项登记剩余的复现缺口。

交付完整可编辑章节、参数表及 `/app/output/result.json`。按案例 `output_contract` 填齐所需正文和审计字段，保留输入标识、出处、状态、不确定性和变更。若要求 Word、指定模板或其他格式，应用相同事实映射制作，并检查实际可编辑产物和要求的渲染预览。
