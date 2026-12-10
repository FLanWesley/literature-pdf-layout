"""Plot actual CSV values and record the source cell for each mark."""

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


COLORS = ["#24598a", "#ad452d", "#27736b", "#755786", "#82651c"]


def number(row, key, record):
    value = float(row[key])
    if not math.isfinite(value):
        raise ValueError(f"Nonfinite {key} at data record {record}")
    return value


def series_rows(base, spec):
    path = base / spec["file"]
    with path.open(encoding="utf-8-sig", newline="") as file:
        return [(i, r) for i, r in enumerate(csv.DictReader(file), start=1)
                if all(r[k] == str(v) for k, v in spec.get("where", {}).items())]


def panel(fig, ax, panel, base, evidence):
    prepared = [(item, series_rows(base, item)) for item in panel["series"]]
    labels = list(dict.fromkeys(row[item["x"]] for item, rows in prepared for _, row in rows))
    order = panel.get("categories", labels)
    indices = {label: i for i, label in enumerate(order)}
    categories = panel.get("x_type") == "category"
    bar_count = sum(item["kind"] == "bar" for item, _ in prepared)
    bar_idx = 0
    for i, (item, rows) in enumerate(prepared):
        if not rows:
            raise ValueError(f"No records for {item['id']}")
        x_col, y_col = item["x"], item["y"]
        errors = item.get("error_columns", [])
        if len(errors) not in (0, 1, 2):
            raise ValueError("Use one symmetric deviation column or two deviation columns")
        x = [indices[r[x_col]] if categories else number(r, x_col, n) for n, r in rows]
        y = [number(r, y_col, n) for n, r in rows]
        err = [[number(r, key, n) for n, r in rows] for key in errors]
        if any(v < 0 for values in err for v in values):
            raise ValueError("Error bars require nonnegative deviations")
        style = {"color": item.get("color", COLORS[i % len(COLORS)]), "label": item["label"]}
        yp = err[0] if len(err) == 1 else err or None
        if item["kind"] == "bar":
            width = panel.get("bar_width", 0.72) / bar_count
            shift = (bar_idx - (bar_count - 1) / 2) * width
            plotted = ax.bar([v + shift for v in x], y, width=width, yerr=yp, capsize=3, **style)
            for j, rect in enumerate(plotted):
                rect.set_gid(f"{item['id']}-mark-{j + 1}")
            bar_idx += 1
        else:
            marker = item.get("marker", ["o", "s", "^", "D"][i % 4])
            line = item.get("line", "-") if item["kind"] == "line" else "none"
            plotted = ax.errorbar(x, y, yerr=yp, marker=marker, linestyle=line, capsize=3, **style)
            plotted.lines[0].set_gid(item["id"])
        for j, (record, row) in enumerate(rows):
            evidence.append({"panel_id": panel["id"], "series_id": item["id"], "mark_index": j + 1,
                             "file": item["file"], "data_record": record,
                             "fields": {key: row[key] for key in [x_col, y_col, *errors]},
                             "x": row[x_col] if categories else x[j], "y": y[j],
                             "error_deviations": [values[j] for values in err]})

    ax.set_title(panel.get("title", ""), loc="left", fontweight="semibold")
    ax.set_xlabel(panel.get("xlabel", ""))
    ax.set_ylabel(panel.get("ylabel", ""))
    if categories:
        ax.set_xticks(list(indices.values()), list(indices))
    for axis in ("x", "y"):
        if axis + "lim" in panel:
            getattr(ax, "set_" + axis + "lim")(*panel[axis + "lim"])
        if axis + "scale" in panel:
            getattr(ax, "set_" + axis + "scale")(panel[axis + "scale"])
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dce4e9", linewidth=0.6)
    if panel.get("legend", True) and len(prepared) > 1:
        ax.legend(loc=panel.get("legend_loc", "best"), frameon=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    dpi = plan.get("dpi", 300)
    layout = plan.get("layout", [1, 1])
    matplotlib.rcParams.update({"svg.fonttype": "none", "pdf.fonttype": 42,
                                "font.family": plan.get("font", "DejaVu Sans"), "font.size": 10})
    figure, axes = plt.subplots(*layout, squeeze=False, figsize=plan.get("size_inches", [7, 4.2]),
                                layout="constrained")
    evidence = []
    for ax, p in zip(axes.flat, plan["panels"], strict=True):
        panel(figure, ax, p, args.plan.parent, evidence)
    if plan.get("title"):
        figure.suptitle(plan["title"], ha="left", x=0.02, fontweight="bold")
    args.out.mkdir(parents=True, exist_ok=True)
    artifacts = []
    for fmt in plan.get("formats", ["svg", "pdf", "png"]):
        if fmt not in {"svg", "pdf", "png", "tiff", "eps"}:
            raise ValueError(f"Unsupported export {fmt}")
        output = args.out / f"figure.{fmt}"
        figure.savefig(output, dpi=dpi, facecolor="white")
        artifacts.append(output.name)
    plt.close(figure)
    report = {"case_id": plan.get("case_id"), "input_id": plan.get("input_id"), "status": "partial",
              "artifacts": artifacts, "dpi": dpi, "size_inches": plan.get("size_inches", [7, 4.2]),
              "evidence": evidence, "uncertainty": plan.get("uncertainty", []),
              "pending_checks": ["Inspect label rendering, actual axis range, source values and final export"]}
    (args.out / "figure-evidence.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
