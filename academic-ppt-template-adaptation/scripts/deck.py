"""Inspect template structure, populate selected layouts, or amend selected slide text."""

import argparse
import json
import posixpath
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"
for prefix, ns in (("p", P), ("a", A), ("r", R)):
    ET.register_namespace(prefix, ns)


def q(ns, name):
    return f"{{{ns}}}{name}"


def parse(parts, name):
    return ET.fromstring(parts[name])


def serialize(parts, name, root):
    parts[name] = ET.tostring(root, encoding="utf-8", xml_declaration=True)


def relpath(part):
    directory, name = posixpath.split(part)
    return posixpath.join(directory, "_rels", name + ".rels")


def resolve(part, target):
    return target[1:] if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(part), target))


def relationships(parts, name):
    return parse(parts, relpath(name)) if relpath(name) in parts else ET.Element(q(PKG, "Relationships"))


def slide_index(parts):
    name = "ppt/presentation.xml"
    doc = parse(parts, name)
    pathmap = {node.get("Id"): resolve(name, node.get("Target")) for node in relationships(parts, name)
               if node.get("Type", "").endswith("/slide")}
    sldids = doc.find(q(P, "sldIdLst"))
    return [pathmap[item.get(q(R, "id"))] for item in sldids] if sldids is not None else []


def shapes(root):
    for node in root.iter(q(P, "sp")):
        ph = node.find(f"./{q(P, 'nvSpPr')}/{q(P, 'nvPr')}/{q(P, 'ph')}")
        identity = node.find(f"./{q(P, 'nvSpPr')}/{q(P, 'cNvPr')}")
        if identity is None:
            continue
        body = node.find(q(P, "txBody"))
        yield node, {"shape_id": identity.get("id"), "name": identity.get("name"),
                     "placeholder": ph.get("idx", "0") if ph is not None else None,
                     "role": ph.get("type", "obj") if ph is not None else None,
                     "text": " ".join((x.text or "") for x in body.iter(q(A, "t"))) if body is not None else ""}


def inspect(parts):
    layouts = []
    for key in sorted(parts):
        if key.startswith("ppt/slideLayouts/slideLayout") and key.endswith(".xml"):
            root = parse(parts, key)
            layouts.append({"part": key, "name": root.find(q(P, "cSld")).get("name"),
                            "placeholders": [info for _, info in shapes(root) if info["placeholder"] is not None]})
    slides = []
    for i, key in enumerate(slide_index(parts), 1):
        layout = next((resolve(key, r.get("Target")) for r in relationships(parts, key)
                       if r.get("Type", "").endswith("/slideLayout")), None)
        slides.append({"slide": i, "part": key, "layout": layout,
                       "shapes": [info for _, info in shapes(parse(parts, key))]})
    return {"layouts": layouts, "slides": slides}


def text_in(node, value):
    body = node.find(q(P, "txBody"))
    if body is None:
        body = ET.SubElement(node, q(P, "txBody"))
        ET.SubElement(body, q(A, "bodyPr"))
        ET.SubElement(body, q(A, "lstStyle"))
    old_paragraphs = body.findall(q(A, "p"))
    styles = [p.find(q(A, "pPr")) for p in old_paragraphs]
    runs = [p.find(f"./{q(A, 'r')}/{q(A, 'rPr')}") for p in old_paragraphs]
    for p in old_paragraphs:
        body.remove(p)
    for i, line in enumerate(value.split("\n")):
        para = ET.SubElement(body, q(A, "p"))
        if styles and styles[min(i, len(styles)-1)] is not None:
            para.append(styles[min(i, len(styles)-1)])
        run = ET.SubElement(para, q(A, "r"))
        if runs and runs[min(i, len(runs)-1)] is not None:
            run.append(runs[min(i, len(runs)-1)])
        ET.SubElement(run, q(A, "t")).text = line


def place_picture(parts, types, tree, rels, base, slide_no, image_no, spec):
    file = base / spec["file"]
    ext = file.suffix.lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}[ext]
    media = f"ppt/media/zzu-{slide_no}-{image_no}{ext}"
    parts[media] = file.read_bytes()
    if not any(row.get("PartName") == "/" + media for row in types):
        ET.SubElement(types, q(CT, "Override"), PartName="/"+media, ContentType=mime)
    rid = f"rId{image_no+1}"
    ET.SubElement(rels, q(PKG, "Relationship"), Id=rid, Type=R+"/image",
                  Target=posixpath.relpath(media, "ppt/slides"))
    node = ET.SubElement(tree, q(P, "pic"))
    nv = ET.SubElement(node, q(P, "nvPicPr"))
    ids = [int(n.get("id")) for n in tree.iter(q(P, "cNvPr"))]
    ET.SubElement(nv, q(P, "cNvPr"), id=str(max(ids, default=0)+1), name=spec.get("label", file.name),
                  descr=spec["source"])
    ET.SubElement(nv, q(P, "cNvPicPr"))
    ET.SubElement(nv, q(P, "nvPr"))
    fill = ET.SubElement(node, q(P, "blipFill"))
    ET.SubElement(fill, q(A, "blip"), {q(R, "embed"):rid})
    stretch = ET.SubElement(fill, q(A, "stretch"))
    ET.SubElement(stretch, q(A, "fillRect"))
    style = ET.SubElement(node, q(P, "spPr"))
    transform = ET.SubElement(style, q(A, "xfrm"))
    x, y, w, h = [str(round(v*914400)) for v in spec["box_inches"]]
    ET.SubElement(transform, q(A, "off"), x=x, y=y)
    ET.SubElement(transform, q(A, "ext"), cx=w, cy=h)
    geometry = ET.SubElement(style, q(A, "prstGeom"), prst="rect")
    ET.SubElement(geometry, q(A, "avLst"))


def build_slides(parts, specs, base):
    pres = "ppt/presentation.xml"
    root = parse(parts, pres)
    rels = relationships(parts, pres)
    types = parse(parts, "[Content_Types].xml")
    listing = root.find(q(P, "sldIdLst"))
    if listing is None:
        listing = ET.Element(q(P, "sldIdLst"))
        for i, child in enumerate(root):
            if child.tag == q(P, "sldSz"):
                root.insert(i, listing)
                break
        else:
            root.append(listing)
    for child in list(listing):
        listing.remove(child)
    for child in list(rels):
        if child.get("Type", "").endswith("/slide"):
            rels.remove(child)
    assigned = {r.get("Id") for r in rels}
    counter = 1
    for i, spec in enumerate(specs, start=1):
        layout = spec["layout"]
        if not layout.startswith("ppt/slideLayouts/"):
            raise ValueError("Choose an actual template slide-layout part")
        original = parse(parts, layout)
        doc = ET.Element(q(P, "sld"))
        canvas = ET.SubElement(doc, q(P, "cSld"))
        tree = ET.SubElement(canvas, q(P, "spTree"))
        layout_tree = original.find(f"./{q(P, 'cSld')}/{q(P, 'spTree')}")
        for tag in ("nvGrpSpPr", "grpSpPr"):
            tree.append(layout_tree.find(q(P, tag)))
        mapping = dict(spec["placeholders"])
        for node, info in shapes(original):
            idx = info["placeholder"]
            if idx is None or idx not in mapping:
                continue
            text_in(node, mapping.pop(idx))
            tree.append(node)
        if mapping:
            raise ValueError(f"Placeholder IDs absent from layout {layout}: {list(mapping)}")
        key = f"ppt/slides/zzu-slide-{i}.xml"
        slide_rels = ET.Element(q(PKG, "Relationships"))
        ET.SubElement(slide_rels, q(PKG, "Relationship"), Id="rId1", Type=R+"/slideLayout",
                      Target=posixpath.relpath(layout, "ppt/slides"))
        for j, picture in enumerate(spec.get("images", []), 1):
            place_picture(parts, types, tree, slide_rels, base, i, j, picture)
        serialize(parts, key, doc)
        serialize(parts, relpath(key), slide_rels)
        ET.SubElement(types, q(CT, "Override"), PartName="/"+key,
                      ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml")
        while f"rId{counter}" in assigned:
            counter += 1
        rid = f"rId{counter}"
        assigned.add(rid)
        ET.SubElement(rels, q(PKG, "Relationship"), Id=rid, Type=R+"/slide", Target=key[4:])
        ET.SubElement(listing, q(P, "sldId"), {"id": str(255+i), q(R, "id"): rid})
    serialize(parts, pres, root)
    serialize(parts, relpath(pres), rels)
    serialize(parts, "[Content_Types].xml", types)


def apply_edits(parts, edits):
    slides = slide_index(parts)
    changes = []
    for move in edits:
        key = slides[move["slide"]-1]
        root = parse(parts, key)
        target = next(((n, info) for n, info in shapes(root) if info["shape_id"] == str(move["shape_id"])), None)
        if not target or target[1]["text"] != move["before"]:
            raise ValueError(f"Baseline shape or text mismatch on slide {move['slide']}")
        text_in(target[0], move["after"])
        serialize(parts, key, root)
        changes.append(move)
    return changes


def migrate(plan, source):
    with ZipFile(source) as archive:
        parts = {n: archive.read(n) for n in archive.namelist()}
    slides = slide_index(parts)
    registry = {}
    linear = []
    moved = []
    for target_slide, spec in enumerate(plan["slides"], start=1):
        output = dict(spec)
        output["placeholders"] = dict(spec.get("placeholders", {}))
        for binding in spec.get("bindings", []):
            source_page = binding["source_slide"]
            if not 1 <= source_page <= len(slides):
                raise ValueError("Source page is outside the actual source deck")
            if source_page not in registry:
                registry[source_page] = {info["shape_id"]: node for node, info in shapes(parse(parts, slides[source_page-1]))}
            node = registry[source_page][str(binding["source_shape_id"])]
            body = node.find(q(P, "txBody"))
            lines = ["".join(t.text or "" for t in p.iter(q(A, "t"))) for p in body.findall(q(A, "p"))]
            value = "\n".join(lines)
            target = str(binding["target_placeholder"])
            if target in output["placeholders"]:
                raise ValueError(f"Two assignments for target slide {target_slide} placeholder {target}")
            if not value.strip():
                raise ValueError("Selected source shape does not contain editable text")
            output["placeholders"][target] = value
            moved.append({**binding, "target_slide": target_slide, "target_layout": spec["layout"], "value": value})
        linear.append(output)
    return linear, moved


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("template", type=Path)
    ap.add_argument("--plan", type=Path)
    ap.add_argument("--source-deck", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    with ZipFile(args.template) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    if not args.plan:
        print(json.dumps(inspect(parts), ensure_ascii=False, indent=2))
        return
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    moved = []
    if plan.get("slides") is not None:
        specs = plan["slides"]
        if args.source_deck:
            specs, moved = migrate(plan, args.source_deck)
        elif any(s.get("bindings") for s in specs):
            raise ValueError("Supply --source-deck for source-slide bindings")
        build_slides(parts, specs, args.plan.parent)
    changes = apply_edits(parts, plan.get("edits", []))
    args.out.mkdir(parents=True, exist_ok=True)
    with ZipFile(args.out/"presentation.pptx", "w", ZIP_DEFLATED) as z:
        for key, content in parts.items():
            z.writestr(key, content)
    notes = plan.get("notes", [])
    (args.out/"speaker-notes.md").write_text(
        "\n\n".join(f"## {n['slide']}. {n.get('claim', '')}\n\n{n.get('notes', '')}\n\n"
                     + "\n".join(f"- {source}" for source in n.get("sources", [])) for n in notes),
        encoding="utf-8")
    report = {"case_id": plan.get("case_id"), "input_id": plan.get("input_id"), "status": "partial",
              "presentation": "presentation.pptx", "notes": notes, "changes": changes,
              "structure": inspect(parts), "migrated_text": moved, "uncertainty": plan.get("uncertainty", []),
              "pending_checks": ["Render the actual deck and reconcile all slide evidence and layout"]}
    (args.out/"slide-evidence.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
