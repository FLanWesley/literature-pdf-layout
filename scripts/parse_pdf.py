"""Extract PDF text in visual reading order with source coordinates."""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
from statistics import median

import pdfplumber
from pdfplumber.utils.exceptions import PdfminerException


Box = tuple[float, float, float, float]
PAGE_NUMBER = re.compile(r"(?:page\s+)?\d{1,5}(?:\s*(?:/|of)\s*\d{1,5})?", re.I)
CAPTION = re.compile(r"^(?:fig(?:ure)?\.?|table|图|表)\s*[A-Z]?\d+(?:[.-]\d+)*", re.I)
TABLE_CAPTION = re.compile(r"^(?:table|表)\s*[A-Z]?\d+(?:[.-]\d+)*\s*[:.：]", re.I)
SECTION = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?\s*)?"
    r"(?:abstract|keywords|introduction|background|(?:materials and )?methods|"
    r"results|discussion|conclusions?|references|bibliography|appendix(?:\s+[A-Z])?|"
    r"摘要|关键词|引言|背景|研究方法|结果|讨论|结论|参考文献|附录)$",
    re.I,
)
NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+[^\W\d_]", re.UNICODE)
MISSING_GLYPH = re.compile(r"\(cid:\d+\)|\ufffd")
EMPHASIZED_FONT = re.compile(r"bold|demi|semibold|-medi", re.I)
COORDINATE_SYSTEM = "PDF points, [x0, top, x1, bottom] from the top-left"
ISSUE_DETAILS = {
    "no_extractable_body_text": "The page has no extractable body text. Inspect the page image.",
    "unmapped_glyphs": "Some glyphs lack a Unicode mapping. Compare affected text with the page image.",
    "rotated_text_requires_order_review": "Verify the order of the rotated text against the original page.",
    "mostly_raster_page": "A large image covers the page and little body text was extracted. Inspect the image.",
    "inferred_table_structure": "Horizontal rules and aligned text locate a table. Check inferred columns, blank positions and spanning headers against the rendered page.",
}


@dataclass(frozen=True)
class Word:
    text: str
    box: Box
    size: float
    bold: bool
    upright: bool


@dataclass(frozen=True)
class Line:
    text: str
    box: Box
    size: float
    bold: bool


@dataclass
class Page:
    number: int
    box: Box
    rotation: int
    size: float
    rows: list[list[Word]]
    rotated: list[Word]
    images: list[Box]
    tables: list[dict]
    corrections: list[dict]


def box_for(objects) -> Box:
    boxes = [obj.box for obj in objects]
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def coordinates(item: dict) -> Box:
    return tuple(item[key] for key in ("x0", "top", "x1", "bottom"))


def rounded(box: Box) -> list[float]:
    return [round(point, 2) for point in box]


def center_y(box: Box) -> float:
    return (box[1] + box[3]) / 2


def point_in_box(word: Word, box: Box) -> bool:
    x = (word.box[0] + word.box[2]) / 2
    y = center_y(word.box)
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def visual_rows(words: list[Word], size: float) -> list[list[Word]]:
    tolerance = max(2.0, min(4.0, size * 0.36))
    rows = []
    for word in sorted(words, key=lambda item: center_y(item.box)):
        if not rows or center_y(word.box) - center_y(rows[-1][0].box) > tolerance:
            rows.append([])
        rows[-1].append(word)
    return [sorted(row, key=lambda item: item.box[0]) for row in rows]


def line_from(words: list[Word]) -> Line:
    text = words[0].text
    for previous, word in zip(words, words[1:]):
        gap = word.box[0] - previous.box[2]
        if gap > max(0.75, 0.09 * min(previous.size, word.size)):
            text += " "
        text += word.text
    return Line(
        text,
        box_for(words),
        median(word.size for word in words),
        sum(word.bold for word in words) * 2 >= len(words),
    )


def horizontal_runs(row: list[Word], gap: float) -> list[list[Word]]:
    runs = [[row[0]]]
    for previous, word in zip(row, row[1:]):
        if word.box[0] - previous.box[2] > gap:
            runs.append([])
        runs[-1].append(word)
    return runs


def find_gutter(runs: list[list[list[Word]]], page: Page) -> float | None:
    x0, _, x1, _ = page.box
    width = x1 - x0
    spans = [
        box_for(run)
        for row in runs
        for run in row
        if run[-1].box[2] - run[0].box[0] >= width * 0.145
    ]
    bucket_size = max(42, page.size * 5)
    winner, best_score = None, None
    for offset in range(30, 71):
        x = x0 + width * offset / 100
        sides = ([box for box in spans if box[2] <= x - 2], [box for box in spans if box[0] >= x + 2])
        left, right = (Counter(int(center_y(box) / bucket_size) for box in side) for side in sides)
        continuing = [k for k in left.keys() & right.keys() if left[k] >= 2 and right[k] >= 2]
        support = sum(min(left[k], right[k]) for k in continuing)
        if support < 4:
            continue
        crossing = sum(box[0] < x + 2 and box[2] > x - 2
                       for box in spans if int(center_y(box) / bucket_size) in continuing)
        gap = min(box[0] for box in sides[1]) - max(box[2] for box in sides[0])
        score = (2 * support - crossing, support, gap, -abs(offset - 50))
        if score[0] <= 0:
            continue
        if best_score is None or score > best_score:
            winner, best_score = x, score
    return winner


def ruled_tables(pdf_page) -> list[dict]:
    output = []
    if len(pdf_page.edges) < 4:
        return output
    for table in pdf_page.find_tables():
        text_rows = table.extract(x_tolerance=2, y_tolerance=3)
        filled = [[index for index, text in enumerate(row) if text and text.strip()] for row in text_rows]
        if sum(bool(row) for row in filled) < 2 or len({col for row in filled for col in row}) < 2:
            continue
        cells = [
            [
                {"text": text, "bbox_pt": rounded(box)} if box is not None else None
                for text, box in zip(text_row, row.cells)
            ]
            for text_row, row in zip(text_rows, table.rows)
        ]
        output.append({"box": table.bbox, "cells": cells, "method": "ruled"})
    return output


def overlapping(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def caption_near(words: list[Word], box: Box, size: float) -> list[Line]:
    x0, top, x1, bottom = box
    band_words = [word for word in words if x0 - 32 <= word.box[0] < x1
                  and (top - 3 * size <= center_y(word.box) < top
                       or bottom < center_y(word.box) <= bottom + 3 * size)]
    lines = [line_from(run) for row in visual_rows(band_words, size)
             for run in horizontal_runs(row, max(10, size * 1.10))]
    return [line for line in lines if TABLE_CAPTION.match(line.text)]


def aligned_table_rows(words: list[Word], box: Box, size: float) -> dict:
    rows = visual_rows([word for word in words if point_in_box(word, box)], size)
    groups = [[line_from(run) for run in horizontal_runs(row, max(5, size * 0.70))] for row in rows]
    widths = Counter(len(row) for row in groups if len(row) >= 2)
    count = max(widths, key=lambda n: (widths[n], n), default=0)
    full = [row for row in groups if count and len(row) == count]
    cuts = []
    for col in range(count - 1):
        end = max(row[col].box[2] for row in full)
        start = min(row[col + 1].box[0] for row in full)
        if end >= start:
            cuts = []
            break
        cuts.append((end + start) / 2)
    infer = len(full) >= 2 and bool(cuts)
    cells, line_groups = [], []
    for words_in_row, runs in zip(rows, groups):
        line_groups.append([{"text": run.text, "bbox_pt": rounded(run.box)} for run in runs])
        if not infer:
            continue
        spans = [tuple(sum(word.box[0] >= cut for cut in cuts) for word in run)
                 for run in horizontal_runs(words_in_row, max(5, size * 0.70))]
        # A run crossing a cut may be a spanning header. Preserve its original geometry.
        if any(min(span) != max(span) for span in spans) or any(
            run.box[0] < cut < run.box[2] for run in runs for cut in cuts
        ):
            cells.append(None)
            continue
        columns = [[] for _ in range(count)]
        for word in words_in_row:
            columns[sum(word.box[0] >= cut for cut in cuts)].append(word)
        cells.append([
            {"text": line_from(column).text, "bbox_pt": rounded(box_for(column))} if column else None
            for column in columns
        ])
    return {"cells": cells, "row_runs": line_groups, "column_cuts_pt": [round(cut, 2) for cut in cuts] if infer else []}


def horizontal_tables(pdf_page, words: list[Word], ruled: list[dict], size: float) -> list[dict]:
    groups = []
    minimum = (pdf_page.bbox[2] - pdf_page.bbox[0]) * 0.23
    for edge in sorted(pdf_page.edges, key=lambda e: e["top"]):
        if edge["orientation"] != "h" or edge["x1"] - edge["x0"] < minimum:
            continue
        for group in groups:
            last = group[-1]
            if abs(last["x0"] - edge["x0"]) < 3 and abs(last["x1"] - edge["x1"]) < 3 and edge["top"] - last["top"] < 9 * size:
                group.append(edge)
                break
        else:
            groups.append([edge])
    output = []
    for group in groups:
        first, last = group[0], group[-1]
        box = (min(edge["x0"] for edge in group), first["top"], max(edge["x1"] for edge in group), last["top"])
        if len({round(edge["top"], 1) for edge in group}) < 3 or box[3] - box[1] < 2 * size:
            continue
        if any(overlapping(box, table["box"]) for table in ruled):
            continue
        captions = caption_near(words, box, size)
        if len(captions) != 1:
            continue
        table = aligned_table_rows(words, box, size)
        if sum(len(row) >= 2 for row in table["row_runs"]) < 2:
            continue
        caption = captions[0]
        output.append({"box": box, "method": "horizontal_rules", **table,
                       "caption_anchor": {"text": caption.text, "bbox_pt": rounded(caption.box)}})
    return output


def compose_negated_equals(page) -> list[dict]:
    # TeX can draw a CMSY negation slash over '=' with zero advance.
    chars = page.chars
    equals = {tuple(char["matrix"]): index for index, char in enumerate(chars) if char["text"] == "="}
    replacements, overlays, changes = {}, set(), []
    for index, char in enumerate(chars):
        font = char["fontname"].split("+")[-1]
        target = equals.get(tuple(char["matrix"]))
        if (target is None or char["text"] != "6" or not re.fullmatch(r"CMSY\d+", font)
                or abs(char["x1"] - char["x0"]) > 0.05):
            continue
        base = chars[target]
        if abs(base["size"] - char["size"]) > 0.05 or target in replacements:
            continue
        replacements[target] = {**base, "text": "≠"}
        overlays.add(index)
        changes.append({"rule": "tex_negation_overlay", "from": [char["text"], base["text"]],
                        "to": "≠", "font": font, "bbox_pt": rounded(coordinates(base)),
                        "overlay_bbox_pt": rounded(coordinates(char))})
    if changes:
        page.objects["char"] = [replacements.get(i, c) for i, c in enumerate(chars) if i not in overlays]
    return changes


def read_page(pdf_page) -> Page:
    clean = pdf_page.dedupe_chars(tolerance=0.75)
    corrections = compose_negated_equals(clean)
    extracted = clean.extract_words(x_tolerance=2, y_tolerance=3, return_chars=True, expand_ligatures=False)
    words = [
        Word(
            item["text"],
            coordinates(item),
            median(char["size"] for char in item["chars"]),
            any(EMPHASIZED_FONT.search(char["fontname"]) for char in item["chars"]),
            item["upright"],
        )
        for item in extracted
    ]
    tables = ruled_tables(clean)
    size = median(word.size for word in words if word.upright) if any(word.upright for word in words) else 10
    tables.extend(horizontal_tables(clean, [word for word in words if word.upright], tables, size))
    body = [
        word for word in words
        if word.upright and not any(point_in_box(word, table["box"]) for table in tables)
    ]
    size = median(word.size for word in body) if body else size
    page = Page(
        pdf_page.page_number,
        pdf_page.bbox,
        pdf_page.rotation,
        size,
        visual_rows(body, size),
        [word for word in words if not word.upright],
        [coordinates(image) for image in pdf_page.images],
        tables,
        corrections,
    )
    pdf_page.close()
    return page


def margin_key(line: Line, page: Page) -> tuple | None:
    x0, top, x1, bottom = page.box
    margin_depth = (bottom - top) * 0.075
    if line.box[3] <= top + margin_depth:
        edge = "header"
    elif line.box[1] >= bottom - margin_depth:
        edge = "footer"
    else:
        return None
    text = re.sub(r"\d+", "#", line.text.casefold())
    return edge, round((line.box[0] - x0) / (x1 - x0) * 10), text


def line_kind(line: Line, page: Page) -> str:
    text = line.text.strip()
    if page.number == 1 and line.size >= page.size * 1.4 and line.box[1] < page.box[3] * 0.32:
        return "title"
    if CAPTION.match(text) and (line.size < page.size * 0.97 or line.bold or re.search(r"[:：]", text[:18])):
        return "caption"
    if SECTION.fullmatch(text) or (
        len(text) <= 95 and NUMBERED_HEADING.match(text) and (line.bold or line.size > page.size * 1.08)
    ):
        return "heading"
    if re.search(r"[=∑√∫≈≤≥]", text) and re.search(r"\(\d+(?:\.\d+)*\)$", text):
        return "numbered_formula_candidate"
    if line.size <= page.size * 0.83 and re.match(r"^(?:[*†‡]|\d{1,2}\s+)", text):
        if line.box[1] >= page.box[1] + (page.box[3] - page.box[1]) * 0.70:
            return "footnote"
    return "body"


def lane_for(box: Box, gutter: float | None) -> str:
    if gutter is None:
        return "single"
    if box[0] < gutter < box[2]:
        return "spanning"
    return "left" if box[2] <= gutter else "right"


def text_record(line: Line, lane: str, kind: str) -> dict:
    return {"kind": kind, "lane": lane, "text": line.text, "bbox_pt": rounded(line.box)}


def order_regions(regions: list[dict], gutter: float | None) -> list[dict]:
    regions.sort(key=lambda region: (region["bbox_pt"][1], region["bbox_pt"][0]))
    if gutter is None:
        return regions
    ordered, left, right = [], [], []
    for region in regions:
        if region["lane"] == "spanning":
            ordered.extend(left)
            ordered.extend(right)
            ordered.append(region)
            left, right = [], []
        elif region["lane"] == "left":
            left.append(region)
        else:
            right.append(region)
    return ordered + left + right


def paragraph_index(content: list[dict], size: float) -> list[dict]:
    paragraphs = []
    previous = None
    for block in content:
        if block["kind"] not in {"body", "title", "heading", "caption", "footnote", "numbered_formula_candidate"}:
            previous = None
            continue
        x, top, right, bottom = block["bbox_pt"]
        continuation = False
        if previous is not None and block["kind"] == previous["kind"] and block["lane"] == previous["lane"]:
            prev_x, _, _, prev_bottom = previous["bbox_pt"]
            continuation = (-1 <= top - prev_bottom <= 0.8 * size and x - prev_x < 0.85 * size
                            and block["kind"] in {"body", "title"})
        if continuation:
            p = paragraphs[-1]
            p["block_ids"].append(block["id"])
            p["bbox_pt"] = [min(x, p["bbox_pt"][0]), p["bbox_pt"][1], max(right, p["bbox_pt"][2]), bottom]
        else:
            paragraphs.append({"kind": block["kind"], "lane": block["lane"],
                               "bbox_pt": block["bbox_pt"], "block_ids": [block["id"]]})
        previous = block
    return paragraphs


def parse_page(page: Page, recurring: Counter) -> dict:
    rows, furniture = [], []
    for row in page.rows:
        line = line_from(row)
        key = margin_key(line, page)
        if key is not None and (recurring[key] >= 2 or PAGE_NUMBER.fullmatch(line.text.strip())):
            furniture.append(text_record(line, "margin", key[0]))
        else:
            rows.append(row)

    runs = [horizontal_runs(row, max(9, page.size * 1.22)) for row in rows]
    gutter = find_gutter(runs, page)
    regions = []
    for row, groups in zip(rows, runs):
        if gutter is None:
            lanes = [("single", row)]
        elif any(lane_for(box_for(run), gutter) == "spanning" for run in groups):
            lanes = [("spanning", row)]
        else:
            lanes = [
                (lane, [word for word in row if lane_for(word.box, gutter) == lane])
                for lane in ("left", "right")
            ]
        for lane, words in lanes:
            if words:
                line = line_from(words)
                regions.append(text_record(line, lane, line_kind(line, page)))
    for table in page.tables:
        regions.append({
            "kind": "table",
            "lane": lane_for(table["box"], gutter),
            "bbox_pt": rounded(table["box"]),
            **{key: value for key, value in table.items() if key != "box"},
        })

    content = order_regions(regions, gutter)
    rotated = [
        {"kind": "rotated_text", "lane": "margin", "text": word.text, "bbox_pt": rounded(word.box)}
        for word in page.rotated
    ]
    blocks = content + furniture + rotated
    for index, block in enumerate(blocks, 1):
        block["id"] = f"p{page.number:03d}-b{index:03d}"

    table_text = (
        cell["text"] or ""
        for table in page.tables
        for row in table.get("row_runs", table["cells"])
        for cell in row or []
        if cell is not None
    )
    captured = "\n".join([block.get("text", "") for block in blocks] + list(table_text))
    issues = []
    if not content:
        issues.append("no_extractable_body_text")
    if MISSING_GLYPH.search(captured):
        issues.append("unmapped_glyphs")
    if rotated:
        issues.append("rotated_text_requires_order_review")
    if any(table["method"] == "horizontal_rules" for table in page.tables):
        issues.append("inferred_table_structure")
    if content and sum(len(block.get("text", "")) for block in content) < 90:
        page_area = (page.box[2] - page.box[0]) * (page.box[3] - page.box[1])
        if any((box[2] - box[0]) * (box[3] - box[1]) >= page_area * 0.5 for box in page.images):
            issues.append("mostly_raster_page")
    return {
        "page": page.number,
        "bbox_pt": rounded(page.box),
        "rotation_deg": page.rotation,
        "layout": "two_column" if gutter is not None else "single_column",
        "gutter_x_pt": round(gutter, 2) if gutter is not None else None,
        "blocks": blocks,
        "reading_order": [block["id"] for block in content],
        "paragraphs": paragraph_index(content, page.size),
        "image_regions_pt": [rounded(box) for box in page.images],
        "corrections": page.corrections,
        "issues": issues,
    }


def parse_pdf(path: Path) -> dict:
    with pdfplumber.open(path, unicode_norm=None) as pdf:
        pages = [read_page(page) for page in pdf.pages]
    recurring = Counter()
    for page in pages:
        recurring.update({key for row in page.rows if (key := margin_key(line_from(row), page)) is not None})
    parsed = [parse_page(page, recurring) for page in pages]
    issues = [{"page": page["page"], "codes": page["issues"]} for page in parsed if page["issues"]]
    sections = []
    for page in parsed:
        for block in page["blocks"]:
            if block["kind"] != "heading":
                continue
            marker = re.match(r"^(\d+(?:\.\d+)*)[.)]?\s+", block["text"])
            sections.append({"title": block["text"], "page": page["page"], "block_id": block["id"],
                             "bbox_pt": block["bbox_pt"],
                             "level": len(marker[1].split(".")) if marker else 1})
    return {
        "input": path.name,
        "status": "partial" if issues else "success",
        "coordinate_system": COORDINATE_SYSTEM,
        "page_count": len(parsed),
        "pages": parsed,
        "sections": sections,
        "issues": issues,
    }


def text_view(pages: list[dict]) -> str:
    lines = []
    for page in pages:
        lines.append(f"\n## PDF page {page['page']} ({page['layout']})")
        blocks = {block["id"]: block for block in page["blocks"]}
        for id_ in page["reading_order"]:
            block = blocks[id_]
            if block["kind"] == "table":
                lines.append(f"[{id_} table {block['method']}]")
                rows = block.get("row_runs", block["cells"])
                lines.extend(" | ".join((cell.get("text") or "") if cell else "" for cell in row)
                             for row in rows if row is not None)
            else:
                lines.append(f"[{id_}] {block['text']}")
    return "\n".join(lines).lstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--case", type=Path, help="Case JSON containing the original case_id")
    parser.add_argument("--input-id", help="Original material identifier, if supplied separately")
    parser.add_argument("--output", type=Path, required=True, help="Path for the UTF-8 JSON result")
    parser.add_argument("--text-output", type=Path, help="Optional ordered page text with evidence block IDs")
    args = parser.parse_args()

    case = {}
    input_id = args.input_id
    exit_code = 0
    try:
        if args.case is not None:
            manifest = json.loads(args.case.read_text(encoding="utf-8-sig"))
            if not isinstance(manifest, dict) or "case_id" not in manifest:
                raise ValueError("Case JSON must contain case_id.")
            case = {"case_id": manifest["case_id"]}
            if input_id is None:
                input_id = manifest.get("input_id")
        result = parse_pdf(args.pdf)
    except (OSError, PdfminerException, ValueError) as error:
        result = {
            "input": args.pdf.name,
            "status": "failed",
            "coordinate_system": COORDINATE_SYSTEM,
            "page_count": 0,
            "pages": [],
            "issues": [{"code": type(error).__name__, "detail": str(error) or "PDF could not be read"}],
        }
        exit_code = 2

    result.update(case)
    result["input_id"] = args.pdf.name if input_id is None else input_id
    result["sources"] = [
        {"input_id": result["input_id"], "page": page["page"], "bbox_pt": page["bbox_pt"]}
        for page in result["pages"]
    ]
    result["uncertainty"] = (
        result["issues"] if exit_code else [
            {"page": page["page"], "code": code, "detail": ISSUE_DETAILS[code]}
            for page in result["pages"]
            for code in page["issues"]
        ]
    )
    for issue in result["uncertainty"]:
        if issue.get("code") == "inferred_table_structure":
            page = result["pages"][issue["page"] - 1]
            issue["regions"] = [{"block_id": block["id"], "bbox_pt": block["bbox_pt"]}
                                for block in page["blocks"] if block.get("method") == "horizontal_rules"]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.text_output is not None and not exit_code:
        args.text_output.parent.mkdir(parents=True, exist_ok=True)
        args.text_output.write_text(text_view(result["pages"]), encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
