---
name: academic-talk-organization
description: Organize a time-bounded, evidence-based academic talk for a specified audience and slide count. Deliver editable slides, paced speaker notes, and evidence-linked questions.
---

# 学术汇报内容组织

读实际案例、源材料、听众、时间限制、给定总页数、指定 PPTX 和 `output_contract`。先确定听众最需要带走的一个结论。把报告顺序写成页级计划，每页明确主张、真实证据、讲解要点、讲述时间和转场。按题目决定是否留页做方法边界与问答。

1. 将核心结果放在听众需要的位置。各页依据实际材料的精确段、页、图、表或数值记录。保持原定义、组别和单位。比较基线、实验条件和局限性应落到具体页面与讲稿。根据听众已有知识删减背景或增加解释。
2. 分配秒数，结合口头读稿核对能讲完。封面、导航和结尾都算进总时长与总页数。逐页附一句讲述要点和所引用的图表，必要时记下两三个有证据支撑的备答。留出题设要求的提问时间。
3. 用真实母版与布局生成可编辑稿件；已有页则按指定范围调整。用 [调用示例](references/example.md) 检查页数、讲稿时间、每页来源以及版式。脚本依赖 Python 3.10+ 标准库。使用环境中的演示工具补齐指定的原生图表和备注。

~~~bash
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx
python3 -B /skills/weekly-skill/scripts/deck.py /input/template.pptx --plan /app/work/talk.json --out /app/output
~~~

实际打开并导出 PPTX 的 PDF/PNG，检查逐页渲染、读图、字体和时长，修正过密页面。按原 `output_contract` 交付可编辑 PPTX、实际预览、逐页讲稿、问题及来源和 `result.json`，包括案例/输入标识、状态、变更及不确定性。
