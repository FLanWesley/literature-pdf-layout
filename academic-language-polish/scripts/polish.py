#!/usr/bin/env python3
"""Apply auditable local edits while preserving the manuscript's protected spans."""

import argparse
from difflib import SequenceMatcher
import json
from pathlib import Path
import re


BLANK = re.compile(r"(?:\r?\n[ \t]*){2,}")
PROTECTED = re.compile(
    r"(?P<markup>^ *`{3,}[^`\r\n]*\r?\n[\s\S]*?^ *`{3,}[ \t]*(?=\r?$)"
    r"|`+[^\r\n`]+`+|\[[^\]\r\n]+\]\([^\r\n)]+\))"
    r"|(?P<math>\$\$[\s\S]*?\$\$|(?<!\\)\$[^\r\n$]+\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]"
    r"|\\begin\{(?:align|equation|gather|multline)\*?\}[\s\S]*?\\end\{(?:align|equation|gather|multline)\*?\})"
    r"|(?P<reference>\\(?:cite\w*|(?:auto|page|eq)?ref|label)\*?(?:\[[^\]]*\])*\{[^}]+\}"
    r"|\[(?:\d[\d,\s;–—-]*|@[^\]\r\n]+)\]"
    r"|\b(?:fig(?:ure)?|tab(?:le)?|eq(?:uation)?|section)\.?\s*\d+(?:\.\d+)*(?:\([a-z]\))?"
    r"|(?:图|表|式|附表|附图)\s*\d+(?:[-.]\d+)*(?:[（(][a-z][)）])?)"
    r"|(?P<quantity>(?<![\d.])[+−-]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][+−-]?\d+)?"
    r"(?:[ \t]*(?:%|‰|°[CF]|(?:mV|kV|V|μm|µm|nm|mm|cm|mL|ml|mM|mol|mg|kg|g|ms|min|s|h|Hz|kHz|Pa|MPa|K|dB|rpm|m|km)(?![A-Za-z])))?)"
    r"|(?P<scope>\b(?:not|no|neither|nor|never|without|cannot|may|might|could|only|approximately|roughly|"
    r"at least|at most|up to|less than|more than|associated with|due to|statistically significant)\b"
    r"|未能确定|没有观察到|未观察到|并未|不超过|不低于|未达到|尚不清楚|可能|仅限于|显著性|未检出)",
    re.MULTILINE | re.IGNORECASE,
)


def paragraphs(text):
    starts = [0] + [m.end() for m in BLANK.finditer(text)]
    ends = [m.start() for m in BLANK.finditer(text)] + [len(text)]
    return [(a, b) for a, b in zip(starts, ends) if text[a:b].strip()]


def protected_spans(text):
    return [(m.start(), m.end(), m.lastgroup) for m in PROTECTED.finditer(text)]


def fingerprint(text):
    return [(m.lastgroup, m.group()) for m in PROTECTED.finditer(text)]


def hits(span, start, stop):
    low, high, _ = span
    if start == stop:
        return low < start < high
    return start < high and low < stop


def unique_offset(block, needle):
    if not isinstance(needle, str) or not needle.strip():
        raise ValueError("before must contain original text")
    offset = block.find(needle)
    if offset < 0 or block.find(needle, offset + 1) >= 0:
        raise ValueError("before does not identify one unique span in the paragraph")
    return offset


def paragraph_bounds(blocks, number):
    if type(number) is not int or not 1 <= number <= len(blocks):
        raise ValueError("paragraph number is outside the manuscript")
    return blocks[number - 1]


def lock_pattern(text):
    left = r"(?<![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", text) else ""
    right = r"(?![A-Za-z0-9_])" if re.search(r"[A-Za-z0-9_]$", text) else ""
    return re.compile(left + re.escape(text) + right)


def replace_spans(text, patches):
    for start, stop, row in sorted(patches, key=lambda patch: patch[0], reverse=True):
        text = text[:start] + row["after"] + text[stop:]
    return text


def prepare(text, plan):
    blocks = paragraphs(text)
    guards = protected_spans(text)
    uncertainty = list(plan.get("uncertainty", []))
    locks = {}
    for lock in plan.get("locks", []):
        start, stop = paragraph_bounds(blocks, lock["paragraph"])
        needle = lock["text"]
        if not isinstance(needle, str) or not needle.strip():
            raise ValueError("lock text must be nonempty")
        pattern = lock_pattern(needle)
        mentions = list(pattern.finditer(text[start:stop]))
        if not mentions:
            raise ValueError(f"lock is absent from paragraph {lock['paragraph']}: {needle}")
        locks.setdefault(lock["paragraph"], []).append((pattern, len(mentions)))
        guards.extend((start + m.start(), start + m.end(), "author_or_claim_lock") for m in mentions)

    by_paragraph = {}
    for edit in plan["edits"]:
        try:
            number = edit["paragraph"]
            base, end = paragraph_bounds(blocks, number)
            old, new = edit["before"], edit["after"]
            if not isinstance(new, str) or not all(isinstance(edit.get(k), str) and edit[k].strip() for k in ("type", "reason")):
                raise ValueError("edit needs text, type and a specific reason")
            offset = base + unique_offset(text[base:end], old)
            if old == new:
                raise ValueError("before and after are identical")
            for tag, first, last, _, _ in SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
                if tag == "equal":
                    continue
                for span in guards:
                    if hits(span, offset + first, offset + last):
                        raise ValueError(f"edit touches protected {span[2]}: {text[span[0]:span[1]]}")
            location = {"paragraph": number, "line": text.count("\n", 0, offset) + 1, "start": offset, "end": offset + len(old)}
            by_paragraph.setdefault(number, []).append((offset, offset + len(old), {**edit, "location": location}))
        except (ValueError, KeyError) as exc:
            uncertainty.append({"paragraph": edit.get("paragraph"), "before": edit.get("before"), "reason": str(exc)})

    accepted = []
    for number, changes in by_paragraph.items():
        first, last = paragraph_bounds(blocks, number)
        ordered = sorted(changes, key=lambda patch: patch[0])
        if any(prev[1] > nxt[0] for prev, nxt in zip(ordered, ordered[1:])):
            reason = "overlapping edits must be combined or separated"
        else:
            modified = replace_spans(text[first:last], [(a-first, b-first, row) for a, b, row in ordered])
            intact_locks = all(len(pattern.findall(modified)) == count for pattern, count in locks.get(number, []))
            if intact_locks and fingerprint(text[first:last]) == fingerprint(modified):
                accepted.extend(ordered)
                continue
            reason = "protected wording, quantity, or reference changed at the edit boundary"
        uncertainty.extend({"paragraph": number, "before": row["before"], "reason": reason} for _, _, row in ordered)

    polished = replace_spans(text, accepted)
    changes = [row for _, _, row in sorted(accepted, key=lambda patch: patch[0])]
    return polished, changes, uncertainty, len(blocks)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("show")
    show.add_argument("source", type=Path)
    apply = sub.add_parser("apply")
    apply.add_argument("source", type=Path)
    apply.add_argument("edits", type=Path)
    apply.add_argument("--case", type=Path)
    apply.add_argument("--output", required=True, type=Path)
    apply.add_argument("--name")
    args = parser.parse_args()
    try:
        source = args.source.read_bytes().decode("utf-8-sig")
        if args.command == "show":
            for number, (a, b) in enumerate(paragraphs(source), 1):
                print(f"[{number}]\n{source[a:b]}\n")
            return
        plan = read_json(args.edits)
        case = read_json(args.case) if args.case else {}
        polished, changes, uncertainty, count = prepare(source, plan)
        name = args.name or "polished" + (args.source.suffix or ".txt")
        if Path(name).name != name or name.lower() == "result.json":
            raise ValueError("output name must be a manuscript filename")
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / name).write_bytes(polished.encode("utf-8"))
        status = plan.get("status", "success")
        if status == "success" and len(uncertainty) > len(plan.get("uncertainty", [])):
            status = "partial"
        result = {
            "case_id": case.get("case_id", plan.get("case_id")),
            "input_id": case.get("input_id", plan.get("input_id", args.source.name)),
            "status": status,
            "result": {"manuscript": name, "paragraph_count": count},
            "sources": [{"file": plan.get("source_file", args.source.name)}],
            "changes": changes,
            "uncertainty": uncertainty,
        }
        (args.output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["status"], "changes": len(changes), "uncertainty": len(uncertainty)}))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
