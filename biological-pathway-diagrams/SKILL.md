---
name: biological-pathway-diagrams
description: Draw or edit evidence-linked, editable diagrams of biological pathways. Use for pathway arrows, subcellular compartments, experiment context, figure legends and verifiable source mapping.
---

# 生物机制图与通路图

阅读 `/input/case.json`、`task.md`、主文献、图注、原图以及 `output_contract`。从实际原文确认物种、组织/细胞、条件、时间、处理组、基因或蛋白的名称和定位。围绕案例要求绘图，按物理页、图号、子图、段落或数据行定位证据。

## 在绘图前核对每条边

1. 分开收录「实体」「区室」「关系」「证据条件」。同名基因、蛋白、复合体和分子状态需要时用不同 ID。把表型或测量结果与直接分子作用区分开。每条箭头明确起点、终点、类型及证据强度。看到同向变化、富集或关联时按实际证据画关联；直接机制、时序和跨膜方向需要来源支持。
2. 激活与抑制使用箭头和垂直端线，结合使用无箭头连线，转运标明两端区室，修饰写明来源支持的修饰类型。明确图例。证据有限的假说单独标记，互相矛盾的来源注明条件差异。原材料要求的未知关系放在不确定性中，保留有证据的部分。
3. 每个关键元素保留来源。编辑已有图先核对基线图的实体名、位置和既有关系，记录本次改动的 ID、旧值、新值及依据。图层、原文字和其他已确认关系应保持可编辑。

## 生成并检查源图

本工具用 Python 3.10+ 标准库根据实体、区室框和关系计划生成 SVG。原 SVG 的 ID 精确编辑也可使用同一脚本。示例见 [最小调用](references/example.md)。

~~~bash
python3 -B /skills/weekly-skill/scripts/diagram.py /app/work/pathway.json --out /app/output
~~~

使用 `environment/resources.yaml` 中可用的渲染器导出真实 PNG/PDF，如 Inkscape 支持 `inkscape figure.svg --export-filename=figure.pdf`。检查箭头实际所指、区室边界、标签溢出、字体和图例。对照证据表逐条核对科学关系。按 `output_contract` 写交付的 `result.json`，保存案例/材料标识、可编辑源文件、实际预览、每条关键边或实体的位置及出处、真实修改、状态与不确定性。
