"""Write native, per-slide PowerPoint speaker notes."""

import posixpath
import xml.etree.ElementTree as ET

P = "http://schemas.openxmlformats.org/presentationml/2006/main"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CT = "http://schemas.openxmlformats.org/package/2006/content-types"


def q(ns, name):
    return f"{{{ns}}}{name}"


def put(parts, key, value):
    parts[key] = ET.tostring(value, encoding="utf-8", xml_declaration=True)


def relkey(part):
    folder, name = posixpath.split(part)
    return f"{folder}/_rels/{name}.rels"


def rels(parts, key):
    name = relkey(key)
    return ET.fromstring(parts[name]) if name in parts else ET.Element(q(PKG, "Relationships"))


def actual(part, target):
    return target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(part), target))


def relate(part, tree, kind, target):
    used = {r.get("Id") for r in tree}
    i = 1
    while f"rId{i}" in used:
        i += 1
    rid = f"rId{i}"
    ET.SubElement(tree, q(PKG, "Relationship"), Id=rid, Type=f"{R}/{kind}",
                  Target=posixpath.relpath(target, posixpath.dirname(part)))
    return rid


def override(types, name, kind):
    if not any(x.get("PartName") == "/" + name for x in types):
        ET.SubElement(types, q(CT, "Override"), PartName="/"+name,
                      ContentType=f"application/vnd.openxmlformats-officedocument.presentationml.{kind}+xml")


def common(root):
    tree = ET.SubElement(ET.SubElement(root, q(P, "cSld")), q(P, "spTree"))
    nv = ET.SubElement(tree, q(P, "nvGrpSpPr"))
    ET.SubElement(nv, q(P, "cNvPr"), id="1", name="")
    ET.SubElement(nv, q(P, "cNvGrpSpPr"))
    ET.SubElement(nv, q(P, "nvPr"))
    props = ET.SubElement(tree, q(P, "grpSpPr"))
    xfrm = ET.SubElement(props, q(A, "xfrm"))
    for off, ext in (("off", "ext"), ("chOff", "chExt")):
        ET.SubElement(xfrm, q(A, off), x="0", y="0")
        ET.SubElement(xfrm, q(A, ext), cx="0", cy="0")
    return tree


def placeholder(tree, kind, idx, id_, box=None):
    shape = ET.SubElement(tree, q(P, "sp"))
    nv = ET.SubElement(shape, q(P, "nvSpPr"))
    ET.SubElement(nv, q(P, "cNvPr"), id=str(id_), name={"body":"Notes", "sldImg":"Slide image"}[kind])
    ET.SubElement(nv, q(P, "cNvSpPr"))
    inner = ET.SubElement(nv, q(P, "nvPr"))
    ET.SubElement(inner, q(P, "ph"), {"type":kind, **({"idx":str(idx)} if idx else {})})
    props = ET.SubElement(shape, q(P, "spPr"))
    if box:
        x, y, w, h = map(str, box)
        transform = ET.SubElement(props, q(A, "xfrm"))
        ET.SubElement(transform, q(A, "off"), x=x, y=y)
        ET.SubElement(transform, q(A, "ext"), cx=w, cy=h)
    return shape


def find_or_create_master(parts, types):
    pres = "ppt/presentation.xml"
    relationships = rels(parts, pres)
    entry = next((x for x in relationships if x.get("Type","").endswith("/notesMaster")), None)
    if entry is not None:
        return actual(pres, entry.get("Target"))
    master = "ppt/notesMasters/notesMasterSkill.xml"
    notes = ET.Element(q(P, "notesMaster"))
    tree = common(notes)
    placeholder(tree, "sldImg", 2, 2, [680000, 900000, 5500000, 3093750])
    body = placeholder(tree, "body", 3, 3, [680000, 4320000, 5500000, 3800000])
    tx = ET.SubElement(body, q(P, "txBody"))
    ET.SubElement(tx, q(A, "bodyPr"))
    ET.SubElement(tx, q(A, "lstStyle"))
    ET.SubElement(tx, q(A, "p"))
    colors = {"bg1":"lt1", "tx1":"dk1", "bg2":"lt2", "tx2":"dk2"}
    colors.update({k:k for k in ["accent1","accent2","accent3","accent4","accent5","accent6","hlink","folHlink"]})
    ET.SubElement(notes, q(P, "clrMap"), colors)
    style = ET.SubElement(notes, q(P, "notesStyle"))
    for i in range(1, 10):
        ET.SubElement(ET.SubElement(style, q(A, f"lvl{i}pPr")), q(A, "defRPr"), sz="1200")
    put(parts, master, notes)
    masterrels = ET.Element(q(PKG, "Relationships"))
    theme = sorted(k for k in parts if k.startswith("ppt/theme/theme") and k.endswith(".xml"))[0]
    note_theme = "ppt/theme/notes-theme-skill.xml"
    parts[note_theme] = parts[theme]
    ET.SubElement(types, q(CT, "Override"), PartName="/"+note_theme,
                  ContentType="application/vnd.openxmlformats-officedocument.theme+xml")
    relate(master, masterrels, "theme", note_theme)
    put(parts, relkey(master), masterrels)
    root = ET.fromstring(parts[pres])
    listing = ET.Element(q(P, "notesMasterIdLst"))
    anchor = root.find(q(P, "sldMasterIdLst"))
    root.insert(list(root).index(anchor)+1 if anchor is not None else 0, listing)
    rid = relate(pres, relationships, "notesMaster", master)
    ET.SubElement(listing, q(P, "notesMasterId"), {q(R, "id"):rid})
    put(parts, pres, root)
    put(parts, relkey(pres), relationships)
    override(types, master, "notesMaster")
    return master


def native_notes(parts, slide_parts, notes, write_text):
    if not notes:
        return
    types = ET.fromstring(parts["[Content_Types].xml"])
    master = find_or_create_master(parts, types)
    for item in notes:
        number = item["slide"]
        if not 1 <= number <= len(slide_parts):
            raise ValueError(f"Notes target is outside slide list: {number}")
        slide = slide_parts[number-1]
        slide_rels = rels(parts, slide)
        entry = next((x for x in slide_rels if x.get("Type","").endswith("/notesSlide")), None)
        if entry is not None:
            path = actual(slide, entry.get("Target"))
            node = ET.fromstring(parts[path])
            tree = node.find(f"./{q(P, 'cSld')}/{q(P, 'spTree')}")
        else:
            serial = 1
            path = "ppt/notesSlides/notesSlideSkill1.xml"
            while path in parts:
                serial += 1
                path = f"ppt/notesSlides/notesSlideSkill{serial}.xml"
            node = ET.Element(q(P, "notes"))
            tree = common(node)
            placeholder(tree, "sldImg", 0, 2)
            ET.SubElement(ET.SubElement(node, q(P, "clrMapOvr")), q(A, "masterClrMapping"))
            relate(slide, slide_rels, "notesSlide", path)
            put(parts, relkey(slide), slide_rels)
            nr = ET.Element(q(PKG, "Relationships"))
            relate(path, nr, "notesMaster", master)
            relate(path, nr, "slide", slide)
            put(parts, relkey(path), nr)
            override(types, path, "notesSlide")
        body = None
        for shape in tree.findall(q(P, "sp")):
            ph = shape.find(f"./{q(P, 'nvSpPr')}/{q(P, 'nvPr')}/{q(P, 'ph')}")
            if ph is not None and ph.get("type") == "body":
                body = shape
                break
        if body is None:
            ids = [int(x.get("id")) for x in tree.iter(q(P, "cNvPr"))]
            body = placeholder(tree, "body", 1, max(ids, default=1)+1)
        rendered = [item.get("notes", ""), *item.get("sources", [])]
        write_text(body, "\n".join(x for x in rendered if x))
        put(parts, path, node)
    put(parts, "[Content_Types].xml", types)
