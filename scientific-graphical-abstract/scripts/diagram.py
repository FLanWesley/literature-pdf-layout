"""Render a source-mapped schematic or make an ID-scoped edit to supplied SVG."""

import argparse
from base64 import b64encode
import json
from pathlib import Path
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
FONT = "Noto Sans CJK SC, Microsoft YaHei, DejaVu Sans, sans-serif"
INK = "#172938"
TEAL = "#126965"
COLORS = {
    "default": ("#edf4f7", "#476779"),
    "input": ("#e7f2f0", TEAL),
    "result": ("#eaf0fc", "#365e9d"),
    "note": ("#fff6e3", "#90651e"),
}
RELATIONS = {
    "flow": ("arrow", INK, None),
    "activates": ("arrow", TEAL, None),
    "inhibits": ("bar", "#9a3c3c", None),
    "associates": (None, "#546575", None),
    "uncertain": ("arrow", "#90651e", "6 4"),
}


def element(parent, tag, attrs=None, label=None):
    node = ET.SubElement(parent, f"{{{SVG}}}{tag}", {k: str(v) for k, v in (attrs or {}).items()})
    node.text = label
    return node


def text(parent, x, y, value, size=15, anchor="start", weight=400):
    return element(parent, "text", {"x": x, "y": y, "font-size": size, "fill": INK,
                                    "text-anchor": anchor, "font-weight": weight}, value)


def route(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    dx, dy = bx + bw / 2 - ax - aw / 2, by + bh / 2 - ay - ah / 2
    if abs(dx) > abs(dy):
        start = (ax + aw if dx > 0 else ax, ay + ah / 2)
        end = (bx if dx > 0 else bx + bw, by + bh / 2)
    else:
        start = (ax + aw / 2, ay + ah if dy > 0 else ay)
        end = (bx + bw / 2, by if dy > 0 else by + bh)
    return [start, end]


def evidence(item):
    source = item.get("source", "").strip()
    if not source:
        raise ValueError(f"Evidence locator is missing for {item['id']}")
    return source


def make(plan, base):
    width, height = plan.get("size", [960, 540])
    root = ET.Element(f"{{{SVG}}}svg", {"viewBox": f"0 0 {width} {height}", "width": str(width),
                                         "height": str(height), "font-family": FONT})
    element(root, "title", label=plan["title"])
    defs = element(root, "defs")
    for name, (marker, color, _) in RELATIONS.items():
        if not marker:
            continue
        m = element(defs, "marker", {"id": f"marker-{name}", "viewBox": "0 0 10 10", "markerWidth": 8,
                                     "markerHeight": 8, "refX": 9, "refY": 5, "orient": "auto"})
        shape = "M1 1 L9 5 L1 9 Z" if marker == "arrow" else "M8 0 V10"
        element(m, "path", {"d": shape, "fill": color if marker == "arrow" else "none",
                            "stroke": color, "stroke-width": 1.4})
    element(root, "rect", {"width": width, "height": height, "fill": "#ffffff"})
    text(root, 28, 34, plan["title"], size=24, weight=700)
    if plan.get("subtitle"):
        text(root, 28, 56, plan["subtitle"], size=13)
    known, boxes, sources = set(), {}, []

    def group(parent, item, role):
        key = item["id"]
        if key in known or key.startswith("marker-"):
            raise ValueError(f"Duplicate or reserved SVG ID {key}")
        known.add(key)
        source = evidence(item)
        sources.append({"element_id": key, "role": role, "source": source,
                        **{k: item[k] for k in ("from", "to", "kind") if k in item}})
        return element(parent, "g", {"id": key, "data-source": source})

    def bounds(item):
        x, y, w, h = item["box"]
        if not (0 <= x < x + w <= width and 0 <= y < y + h <= height):
            raise ValueError(f"Box outside page for {item['id']}")
        return x, y, w, h

    panels = element(root, "g", {"aria-label": "Panels"})
    for obj in plan.get("panels", []):
        x, y, w, h = bounds(obj)
        g = group(panels, obj, "panel")
        element(g, "rect", {"x": x, "y": y, "width": w, "height": h, "rx": 9,
                            "fill": "#f7fafb", "stroke": "#8da1aa", "stroke-dasharray": "4 3"})
        text(g, x + 12, y + 20, obj["label"], size=14, weight=700)

    results = element(root, "g", {"aria-label": "Reported results"})
    for obj in plan.get("results", []):
        x, y, w, h = bounds(obj)
        g = group(results, obj, "reported_result")
        element(g, "rect", {"x": x, "y": y, "width": w, "height": h, "rx": 12,
                            "fill": "#e7f2f0", "stroke": TEAL})
        text(g, x + 16, y + 25, obj["label"], size=14, weight=600)
        text(g, x + 16, y + 61, obj["value"], size=30, weight=700)
        text(g, x + 16, y + 83, obj["context"], size=12)

    assets = element(root, "g", {"aria-label": "Supplied evidence images"})
    for obj in plan.get("images", []):
        x, y, w, h = bounds(obj)
        g = group(assets, obj, "supplied_image")
        filename = base / obj["file"]
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}[filename.suffix.lower()]
        payload = b64encode(filename.read_bytes()).decode("ascii")
        element(g, "image", {"x": x, "y": y, "width": w, "height": h,
                              "preserveAspectRatio": "xMidYMid meet", "href": f"data:{mime};base64,{payload}"})

    links = element(root, "g", {"aria-label": "Relationships"})
    nodes = element(root, "g", {"aria-label": "Entities"})
    for obj in plan["nodes"]:
        x, y, w, h = bounds(obj)
        boxes[obj["id"]] = (x, y, w, h)
        g = group(nodes, obj, "entity")
        fill, stroke = COLORS[obj.get("style", "default")]
        element(g, "rect", {"x": x, "y": y, "width": w, "height": h, "rx": 8,
                            "fill": fill, "stroke": stroke, "stroke-width": 1.25})
        lines = obj["label"].split("\n")
        for i, row in enumerate(lines):
            text(g, x + w / 2, y + h / 2 + (i - (len(lines) - 1) / 2) * 19 + 5,
                 row, anchor="middle", weight=600)

    kinds = []
    for obj in plan.get("edges", []):
        g = group(links, obj, "relation")
        kind = obj["kind"]
        marker, color, dash = RELATIONS[kind]
        if kind not in kinds:
            kinds.append(kind)
        points = obj.get("points") or route(boxes[obj["from"]], boxes[obj["to"]])
        if len(points) < 2 or any(not (0 <= x <= width and 0 <= y <= height) for x, y in points):
            raise ValueError(f"Invalid relationship route {obj['id']}")
        attrs = {"points": " ".join(f"{x},{y}" for x, y in points), "stroke": color,
                 "stroke-width": 2, "fill": "none"}
        if marker:
            attrs["marker-end"] = f"url(#marker-{kind})"
        if dash:
            attrs["stroke-dasharray"] = dash
        element(g, "polyline", attrs)
        if obj.get("label"):
            x, y = obj.get("label_at", [(points[0][0] + points[-1][0]) / 2,
                                        (points[0][1] + points[-1][1]) / 2 - 9])
            text(g, x, y, obj["label"], size=12, anchor="middle")

    if plan.get("legend"):
        for i, kind in enumerate(kinds):
            label = plan["legend"].get(kind)
            if not label:
                raise ValueError(f"Missing legend label for {kind}")
            x, y = 32 + i * (width - 64) / len(kinds), height - 19
            marker, color, dash = RELATIONS[kind]
            attrs = {"x1": x, "x2": x + 32, "y1": y, "y2": y, "stroke": color, "stroke-width": 2}
            if marker:
                attrs["marker-end"] = f"url(#marker-{kind})"
            if dash:
                attrs["stroke-dasharray"] = dash
            element(root, "line", attrs)
            text(root, x + 43, y + 4, label, size=12)
    return root, sources, []


def patch(path, plan):
    root = ET.parse(path).getroot()
    index = {}
    for node in root.iter():
        key = node.get("id")
        if key:
            if key in index:
                raise ValueError(f"Ambiguous ID in source SVG {key}")
            index[key] = node
    changes, sources = [], []
    for spec in plan["edits"]:
        key = spec["id"]
        node = index[key]
        src = evidence(spec)
        prop = spec["field"]
        if prop == "id":
            raise ValueError("Keep IDs stable when editing")
        old = node.text if prop == "text" else node.get(prop)
        if old != spec["before"]:
            raise ValueError(f"Value for {key}.{prop} differs from the requested baseline")
        new = spec["after"]
        if prop == "text":
            node.text = new
        else:
            node.set(prop, new)
        changes.append({"element_id": key, "field": prop, "before": old, "after": new, "source": src})
        sources.append({"element_id": key, "source": src})
    return root, sources, changes


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("plan", type=Path)
    ap.add_argument("--original-svg", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    root, sources, changes = patch(args.original_svg, plan) if args.original_svg else make(plan, args.plan.parent)
    args.out.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(args.out / "figure.svg", encoding="utf-8", xml_declaration=True)
    result = {"case_id": plan.get("case_id"), "input_id": plan.get("input_id"),
              "status": "partial", "source_file": "figure.svg", "sources": sources,
              "changes": changes, "uncertainty": plan.get("uncertainty", []),
              "pending_checks": ["Render SVG and inspect its content, text, bounds, and export properties"]}
    (args.out / "figure-evidence.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
