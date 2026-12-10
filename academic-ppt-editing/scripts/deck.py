"""Inspect template structure, populate selected layouts, or amend selected slide text."""

import argparse
from hashlib import sha256
import json
import posixpath
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
from notes_part import native_notes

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


def graphic_objects(parts, slide, root):
    rels = {r.get("Id"): r for r in relationships(parts, slide)}
    for node in root.iter():
        tag = node.tag.split("}")[-1]
        if tag not in {"graphicFrame", "pic"}:
            continue
        identity = node.find(f"./*/{q(P,'cNvPr')}")
        if identity is None:
            continue
        info = {"shape_id": identity.get("id"), "name": identity.get("name")}
        if tag == "graphicFrame":
            table = node.find(f".//{q(A,'tbl')}")
            if table is not None:
                rows = [[read_body(cell.find(q(A, "txBody"))) for cell in row.findall(q(A, "tc"))]
                        for row in table.findall(q(A, "tr"))]
                yield table, {**info, "kind":"table", "cells":rows}
        else:
            for blip in node.iter(q(A, "blip")):
                rel = rels.get(blip.get(q(R, "embed")))
                if rel is not None:
                    media = resolve(slide, rel.get("Target"))
                    yield node, {**info, "kind":"picture", "part":media,
                                 "sha256":sha256(parts[media]).hexdigest()}
                    break


def read_body(body):
    if body is None:
        return ""
    return "\n".join("".join(x.text or "" for x in p.iter(q(A, "t"))) for p in body.findall(q(A, "p")))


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
        root = parse(parts, key)
        slides.append({"slide": i, "part": key, "layout": layout,
                       "shapes": [info for _, info in shapes(root)],
                       "graphics": [info for _, info in graphic_objects(parts, key, root)]})
    return {"layouts": layouts, "slides": slides}


def text_in(node, value, ns=P):
    body = node.find(q(ns, "txBody"))
    if body is None:
        body = ET.SubElement(node, q(ns, "txBody"))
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


def replace_picture(parts, slide, node, spec, base):
    data = (base / spec["file"]).read_bytes()
    extension = Path(spec["file"]).suffix.lower()
    mime = {".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg"}[extension]
    stem = sha256(data).hexdigest()
    name = "ppt/media/patch-" + stem[:22] + extension
    parts[name] = data
    rels = relationships(parts,slide)
    i = 1
    used = {x.get("Id") for x in rels}
    while f"rId{i}" in used:
        i += 1
    rid = f"rId{i}"
    ET.SubElement(rels,q(PKG,"Relationship"),Id=rid,Type=R+"/image",
                  Target=posixpath.relpath(name,posixpath.dirname(slide)))
    blip = node.find(f"./{q(P,'blipFill')}/{q(A,'blip')}")
    blip.set(q(R,"embed"),rid)
    serialize(parts,relpath(slide),rels)
    types = parse(parts,"[Content_Types].xml")
    if not any(x.get("PartName")=="/"+name for x in types):
        ET.SubElement(types,q(CT,"Override"),PartName="/"+name,ContentType=mime)
        serialize(parts,"[Content_Types].xml",types)
    return stem


def apply_edits(parts, edits, base):
    slides = slide_index(parts)
    changes = []
    for move in edits:
        number = move["slide"]
        if not 1 <= number <= len(slides):
            raise ValueError(f"Slide number outside the original presentation: {number}")
        key = slides[number-1]
        root = parse(parts, key)
        mode = move.get("mode")
        if mode in {"table_cell","picture"}:
            kind = "table" if mode=="table_cell" else "picture"
            target = next(((n,v) for n,v in graphic_objects(parts,key,root)
                           if v["kind"]==kind and v["shape_id"]==str(move["shape_id"])), None)
            if target is None:
                raise ValueError(f"Target {kind} object is absent on slide {number}")
            obj, info = target
            if kind=="table":
                if min(move["row"],move["column"])<1:
                    raise ValueError("Use 1-based table row and column")
                cell = obj.findall(q(A,"tr"))[move["row"]-1].findall(q(A,"tc"))[move["column"]-1]
                if read_body(cell.find(q(A,"txBody")))!=move["before"]:
                    raise ValueError("Table baseline value does not match")
                values = list(cell.iter(q(A,"t")))
                if len(values)==1:
                    values[0].text = move["after"]
                else:
                    text_in(cell,move["after"],A)
                changes.append(move)
            else:
                if info["sha256"]!=move["before_sha256"].lower():
                    raise ValueError("Original image fingerprint does not match")
                digest = replace_picture(parts,key,obj,move,base)
                changes.append({**move,"after_sha256":digest})
            serialize(parts,key,root)
            continue
        target = next(((n, info) for n, info in shapes(root) if info["shape_id"] == str(move["shape_id"])), None)
        if not target:
            raise ValueError(f"Shape absent on slide {number}")
        if move.get("mode") == "exact_run":
            before = move["before"]
            candidates = [t for t in target[0].iter(q(A, "t")) if before and before in (t.text or "")]
            if len(candidates) != 1 or candidates[0].text.count(before) != 1:
                raise ValueError(f"Expected one occurrence in one original text run on slide {number}")
            candidates[0].text = candidates[0].text.replace(before, move["after"], 1)
        elif target[1]["text"] == move["before"]:
            text_in(target[0], move["after"])
        else:
            raise ValueError(f"Baseline shape or text mismatch on slide {move['slide']}")
        serialize(parts, key, root)
        changes.append(move)
    return changes


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("template", type=Path)
    ap.add_argument("--plan", type=Path)
    ap.add_argument("--out", type=Path)
    args = ap.parse_args()
    with ZipFile(args.template) as z:
        parts = {n: z.read(n) for n in z.namelist()}
    original = parts.copy()
    if not args.plan:
        print(json.dumps(inspect(parts), ensure_ascii=False, indent=2))
        return
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    if plan.get("slides") is not None:
        build_slides(parts, plan["slides"], args.plan.parent)
    changes = apply_edits(parts, plan.get("edits", []), args.plan.parent)
    native_notes(parts,slide_index(parts),plan.get("native_notes",[]),text_in)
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
              "structure": inspect(parts), "uncertainty": plan.get("uncertainty", []),
              "changed_parts": sorted(n for n in original if original[n]!=parts.get(n)),
              "added_parts": sorted(parts.keys()-original.keys()),
              "pending_checks": ["Render the actual deck and reconcile all slide evidence and layout"]}
    (args.out/"slide-evidence.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
