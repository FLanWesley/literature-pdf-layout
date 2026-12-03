#!/usr/bin/env python3
"""Index source lines and validate evidence links in structured paper notes."""

import argparse
import json
from pathlib import Path
import re
import subprocess


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def positive_integer(value):
    return type(value) is int and value > 0


def write_index(args):
    pdf = args.source.suffix.lower() == ".pdf"
    if args.page_text and not pdf:
        raise ValueError("--page-text requires a PDF source")
    if not args.source.is_file():
        raise ValueError(f"source file is missing: {args.source}")

    if args.page_text:
        content = args.page_text.read_text(encoding="utf-8-sig")
        method = "supplied_page_text"
    elif pdf:
        extracted = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", str(args.source.resolve()), "-"],
            capture_output=True,
            check=True,
        )
        content = extracted.stdout.decode("utf-8")
        method = "pdftotext_layout"
    else:
        content = args.source.read_text(encoding="utf-8-sig")
        method = "utf8_text"

    page_texts = content.removesuffix("\f").split("\f") if pdf else [content]
    pages = [text.splitlines() for text in page_texts]
    index = {
        "file": args.name or args.source.name,
        "paged": pdf,
        "method": method,
        "pages": pages,
    }
    args.output.write_text(json.dumps(index, ensure_ascii=False) + "\n", encoding="utf-8")
    empty_pages = [number for number, lines in enumerate(pages, 1) if not any(line.strip() for line in lines)]
    print(json.dumps({"file": index["file"], "pages": len(pages), "empty_text_pages": empty_pages}))


def show_lines(args):
    index = read_json(args.index)
    if not 1 <= args.page <= len(index["pages"]):
        raise ValueError(f"page {args.page} is outside the index")
    lines = index["pages"][args.page - 1]
    start, end = args.lines or (1, len(lines))
    if args.lines and not 1 <= start <= end <= len(lines):
        raise ValueError("line range is outside the indexed page")
    for number, line in enumerate(lines[start - 1:end], start):
        print(f"{number:>4}  {line}")


def quote_matches(quote, lines):
    normalized_quote = " ".join(quote.split()) if isinstance(quote, str) else ""
    if not normalized_quote:
        return False
    start = r"(?<![\d.,+\-−±])" if normalized_quote[0].isdigit() else ""
    end = r"(?!\d|[.,]\d)" if normalized_quote[-1].isdigit() else ""
    return re.search(start + re.escape(normalized_quote) + end, " ".join(" ".join(lines).split())) is not None


def anchor_error(anchor, indexes):
    index = indexes.get(anchor.get("file"))
    if index is None:
        return "no source index for file"
    page = anchor.get("page")
    if index["paged"]:
        if not positive_integer(page) or page > len(index["pages"]):
            return "PDF page is outside the source index"
    elif page is not None:
        return "plain text has line numbers only"

    if anchor.get("mode") == "visual":
        locator = anchor.get("locator")
        if not index["paged"] or not isinstance(locator, str) or not locator.strip():
            return "visual evidence needs a PDF page and a specific locator"
        return None

    lines = index["pages"][(page or 1) - 1]
    extent = anchor.get("lines")
    if (
        not isinstance(extent, list)
        or len(extent) != 2
        or not all(positive_integer(number) for number in extent)
        or not extent[0] <= extent[1] <= len(lines)
    ):
        return "line range is outside the source page"
    first, last = extent
    if not quote_matches(anchor.get("quote"), lines[first - 1:last]):
        return "quote was not found at the stated lines"
    return None


def check_notes(args):
    indexes = {}
    for path in args.indexes:
        index = read_json(path)
        name = index["file"]
        if name in indexes:
            raise ValueError(f"duplicate source file key: {name}")
        indexes[name] = index

    document = read_json(args.notes)
    errors = []
    evidence_ids = set()
    text_count = 0
    visual_count = 0
    for anchor in document["evidence"]:
        anchor_id = anchor.get("id")
        if not isinstance(anchor_id, str) or not anchor_id.strip() or anchor_id in evidence_ids:
            errors.append(f"missing or duplicate evidence ID: {anchor_id!r}")
            continue
        evidence_ids.add(anchor_id)
        error = anchor_error(anchor, indexes)
        if error:
            errors.append(f"{anchor_id}: {error}")
        elif anchor.get("mode") == "visual":
            visual_count += 1
        else:
            text_count += 1

    sections = document["result"]["sections"]
    notes = [note for section in sections for note in section["notes"]]
    if document.get("status") == "success" and not notes:
        errors.append("success needs at least one note")
    entry_ids = set()
    for entry in sections + notes:
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip() or entry_id in entry_ids:
            errors.append(f"missing or duplicate section or note ID: {entry_id!r}")
            continue
        entry_ids.add(entry_id)
        refs = entry.get("evidence_ids")
        if not isinstance(refs, list) or not refs:
            errors.append(f"{entry_id}: needs an evidence reference")
        else:
            for ref in refs:
                if not isinstance(ref, str) or ref not in evidence_ids:
                    errors.append(f"{entry_id}: unknown evidence ID {ref!r}")

    print(json.dumps({
        "ok": not errors,
        "text_anchors": text_count,
        "visual_anchors_to_review_on_page": visual_count,
        "errors": errors,
    }, ensure_ascii=False, indent=2))
    return int(bool(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    index = commands.add_parser("index", help="make a page/line index from a source file")
    index.add_argument("source", type=Path)
    index.add_argument("output", type=Path)
    index.add_argument("--name", help="source file key used in evidence records")
    index.add_argument("--page-text", type=Path, help="UTF-8 extraction separated by PDF page breaks")
    index.set_defaults(action=write_index)

    show = commands.add_parser("show", help="print numbered source lines")
    show.add_argument("index", type=Path)
    show.add_argument("--page", type=int, default=1)
    show.add_argument("--lines", type=int, nargs=2, metavar=("FIRST", "LAST"))
    show.set_defaults(action=show_lines)

    check = commands.add_parser("check", help="validate the notes' evidence references")
    check.add_argument("notes", type=Path)
    check.add_argument("indexes", type=Path, nargs="+")
    check.set_defaults(action=check_notes)

    args = parser.parse_args()
    try:
        return args.action(args)
    except subprocess.CalledProcessError as exc:
        parser.exit(2, exc.stderr.decode("utf-8", errors="replace").strip() + "\n")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
