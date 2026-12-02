"""Extract PDF text in visual reading order with source coordinates."""

import argparse
from bisect import bisect_left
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
SECTION = re.compile(
    r"^(?:\d+(?:\.\d+)*[.)]?\s*)?"
    r"(?:abstract|keywords|introduction|background|(?:materials and )?methods|"
    r"results|discussion|conclusions?|references|bibliography|appendix(?:\s+[A-Z])?|"
    r"摘要|关键词|引言|背景|研究方法|结果|讨论|结论|参考文献|附录)$",
    re.I,
)
NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+[^\W\d_]", re.UNICODE)
MISSING_GLYPH = re.compile(r"\(cid:\d+\)|\ufffd")
COORDINATE_SYSTEM = "PDF points, [x0, top, x1, bottom] from the top-left"
ISSUE_DETAILS = {
    "no_extractable_body_text": "The page has no extractable body text. Inspect the page image.",
    "unmapped_glyphs": "Some glyphs lack a Unicode mapping. Compare affected text with the page image.",
    "rotated_text_requires_order_review": "Verify the order of the rotated text against the original page.",
    "mostly_raster_page": "A large image covers the page and little body text was extracted. Inspect the image.",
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


def nearby_count(left: list[float], right: list[float], tolerance: float) -> int:
    right = sorted(right)
    count = 0
    for y in left:
        index = bisect_left(right, y - tolerance)
        if index < len(right) and right[index] <= y + tolerance:
            count += 1
    return count


def find_gutter(runs: list[list[list[Word]]], page: Page) -> float | None:
    x0, _, x1, _ = page.box
    width = x1 - x0
    spans = [
        box_for(run)
        for row in runs
        for run in row
        if run[-1].box[2] - run[0].box[0] >= width * 0.145
    ]
    winner = None
    best_score = None
    for offset in range(30, 71):
        x = x0 + width * offset / 100
        left = [center_y(box) for box in spans if box[2] <= x - 2]
        right = [center_y(box) for box in spans if box[0] >= x + 2]
        if min(len(left), len(right)) < 4:
            continue
        tolerance = max(11, page.size * 1.75)
        paired = min(nearby_count(left, right, tolerance), nearby_count(right, left, tolerance))
        crossing = len(spans) - len(left) - len(right)
        if paired < 4 or 2 * paired <= crossing:
            continue
        score = (2 * paired - crossing, paired, -abs(offset - 50))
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
        output.append({"box": table.bbox, "cells": cells})
    return output


def read_page(pdf_page) -> Page:
    clean = pdf_page.dedupe_chars(tolerance=0.75)
    extracted = clean.extract_words(x_tolerance=2, y_tolerance=3, return_chars=True, expand_ligatures=False)
    words = [
        Word(
            item["text"],
            coordinates(item),
            median(char["size"] for char in item["chars"]),
            any("bold" in char["fontname"].lower() for char in item["chars"]),
            item["upright"],
        )
        for item in extracted
    ]
    tables = ruled_tables(clean)
    body = [
        word for word in words
        if word.upright and not any(point_in_box(word, table["box"]) for table in tables)
    ]
    size = median(word.size for word in body) if body else 10
    page = Page(
        pdf_page.page_number,
        pdf_page.bbox,
        pdf_page.rotation,
        size,
        visual_rows(body, size),
        [word for word in words if not word.upright],
        [coordinates(image) for image in pdf_page.images],
        tables,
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
    if CAPTION.match(text) and (line.size < page.size * 0.97 or line.bold or re.search(r"[:：]", text[:18])):
        return "caption"
    if SECTION.fullmatch(text) or (
        len(text) <= 95 and NUMBERED_HEADING.match(text) and (line.bold or line.size > page.size * 1.08)
    ):
        return "heading"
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
            "cells": table["cells"],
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
        for row in table["cells"]
        for cell in row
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
        "image_regions_pt": [rounded(box) for box in page.images],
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
    return {
        "input": path.name,
        "status": "partial" if issues else "success",
        "coordinate_system": COORDINATE_SYSTEM,
        "page_count": len(parsed),
        "pages": parsed,
        "issues": issues,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--case", type=Path, help="Case JSON containing the original case_id")
    parser.add_argument("--input-id", help="Original material identifier, if supplied separately")
    parser.add_argument("--output", type=Path, required=True, help="Path for the UTF-8 JSON result")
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
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
