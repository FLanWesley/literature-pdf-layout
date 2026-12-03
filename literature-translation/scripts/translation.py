"""Protect source terms and facts, then assemble a paragraph-aligned translation."""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys


TOKEN = re.compile(r"\[\[LT\d+_\d+\]\]")
SPACE = r"[ \t\u00a0\u2009\u202f]"
NUMBER = r"[+\-−]?(?:(?:\d{1,3}(?:[,\u202f]\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?:[eE][+\-−]?\d+)?"
POWER = rf"(?:{SPACE}*×{SPACE}*10(?:\^[+\-−]?\d+|[⁺⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+))?"
UNIT_NAMES = (
    "mg", "µg", "μg", "ng", "kg", "g", "km", "cm", "mm", "µm", "μm", "nm", "m",
    "h", "min", "s", "ms", "µs", "μs", "ns", "L", "mL", "µL", "μL", "mol", "mmol",
    "µmol", "μmol", "mM", "µM", "μM", "Hz", "kHz", "MHz", "GHz", "Pa", "kPa", "MPa",
    "mV", "V", "mA", "A", "W", "kW", "eV", "N", "K", "°C", "°F", "ppm", "ppb", "%", "％", "‰",
)
UNIT = "(?:" + "|".join(map(re.escape, sorted(UNIT_NAMES, key=len, reverse=True))) + ")"
UNIT += r"(?:[²³⁻⁰¹⁴⁵⁶⁷⁸⁹]+|\^[+\-−]?\d+)?"
PROTECTED = re.compile(
    rf"""
    (?P<formula>\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|
                (?<![\\$])\$(?![\s$])[^\n$]+?(?<![\s\\])\$(?!\$))
    |(?P<citation>\[\s*\d+(?:\s*[,;–-]\s*\d+)*\s*\]|\[@[^\]\r\n]+\]|
                  \\(?:cite[a-zA-Z]*|ref|eqref)\{{[^{{}}\r\n]+\}})
    |(?P<value>(?:[<>≤≥≈]=?{SPACE}*|(?<![A-Za-z0-9_.])){NUMBER}{POWER}
               (?:\([a-zA-Z]\))?
               (?:{SPACE}*[±–−-]{SPACE}*{NUMBER}{POWER})?
               (?:{SPACE}*{UNIT}(?:{SPACE}*[/·]{SPACE}*{UNIT})*)?
               (?![A-Za-z0-9_]|\.\d))
    """,
    re.VERBOSE,
)


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    kind: str
    source: str
    replacement: str


def read_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8-sig") as stream:
        for index, line in enumerate(stream, 1):
            if line.strip():
                try:
                    row = json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"{path.name}:{index}: {error.msg}") from error
                if not isinstance(row, dict):
                    raise ValueError(f"{path.name}:{index}: expected a JSON object")
                rows.append(row)
    return rows


def dump_rows(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def literal_pattern(text: str) -> str:
    leading = r"(?<![A-Za-z0-9_])" if re.match(r"[A-Za-z0-9_]", text) else ""
    trailing = r"(?![A-Za-z0-9_])" if re.search(r"[A-Za-z0-9_]$", text) else ""
    return leading + re.escape(text) + trailing


def load_glossary(path: Path | None) -> dict[str, str]:
    if path is None:
        return {}
    pairs = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(pairs, dict) or any(
        not term.strip() or not isinstance(target, str) or not target.strip()
        for term, target in pairs.items()
    ):
        raise ValueError("Glossary must map nonempty source phrases to nonempty target phrases.")
    return pairs


def collect_spans(text: str, glossary: dict[str, str], keep: list[str]) -> list[Span]:
    spans = []
    protected = list(PROTECTED.finditer(text))

    def add(matches, kind: str, replacement: str | None = None) -> None:
        for match in matches:
            left, right = match.span()
            if any(left < span.end and right > span.start for span in spans):
                continue
            source = match.group()
            spans.append(Span(left, right, kind, source, source if replacement is None else replacement))

    for item in sorted(keep, key=len, reverse=True):
        if not item or item not in text:
            raise ValueError("Each keep item must appear verbatim in its source segment.")
        add(re.finditer(re.escape(item), text), "verbatim")
    for match in protected:
        if match.lastgroup in ("formula", "citation"):
            add((match,), match.lastgroup)
    for term in sorted(glossary, key=len, reverse=True):
        add(re.finditer(literal_pattern(term), text), "term", glossary[term])
    for match in protected:
        if match.lastgroup == "value":
            add((match,), "value")
    return sorted(spans, key=lambda span: span.start)


def prepare(segments: list[dict], glossary: dict[str, str]) -> list[dict]:
    if not segments:
        raise ValueError("Provide at least one source segment.")
    prepared = []
    used_ids = set()
    for index, row in enumerate(segments, 1):
        segment_id, source, text = row.get("id"), row.get("source"), row.get("text")
        if not isinstance(segment_id, str) or not segment_id.strip() or segment_id in used_ids:
            raise ValueError(f"Source segment {index} needs a unique nonempty string id.")
        used_ids.add(segment_id)
        file = source.get("file") if isinstance(source, dict) else None
        if not isinstance(file, str) or not file.strip() or len(source) < 2:
            raise ValueError(f"Source segment {segment_id} needs a file and source locator.")
        record = {
            "id": segment_id,
            "kind": row.get("kind", "paragraph"),
            "source": source,
            "source_text": text,
        }
        if text is None:
            reason = row.get("read_error")
            if not isinstance(reason, str) or not reason.strip():
                raise ValueError(f"Source segment {segment_id}: missing text needs a read_error.")
            prepared.append({**record, "protected_text": None, "replacements": {}, "read_error": reason})
            continue
        if not isinstance(text, str) or not text.strip() or TOKEN.search(text):
            raise ValueError(f"Source segment {segment_id} needs text with no reserved LT markers.")
        keep = row.get("keep", [])
        if not isinstance(keep, list) or any(not isinstance(value, str) for value in keep):
            raise ValueError(f"Source segment {segment_id}: keep must be a list of literal strings.")
        replacements = {}
        pieces, cursor = [], 0
        for count, span in enumerate(collect_spans(text, glossary, keep), 1):
            token = f"[[LT{index}_{count}]]"
            pieces.extend((text[cursor:span.start], token))
            replacements[token] = {
                "kind": span.kind,
                "source": span.source,
                "value": span.replacement,
            }
            cursor = span.end
        pieces.append(text[cursor:])
        prepared.append({
            **record,
            "protected_text": "".join(pieces),
            "replacements": replacements,
        })
    return prepared


def restore_segment(row: dict, draft: dict | None, duplicate: bool) -> tuple[str | None, list[dict]]:
    if row.get("read_error"):
        return None, [{"code": "source_unreadable", "detail": row["read_error"]}]
    if duplicate:
        return None, [{"code": "duplicate_translation"}]
    if draft is None:
        return None, [{"code": "missing_translation"}]
    notes = draft.get("uncertainty", [])
    if not isinstance(notes, list) or any(not isinstance(note, str) for note in notes):
        raise ValueError(f"Translation {row['id']}: uncertainty must be a list of strings.")
    issues = [{"code": "translator_review", "detail": note} for note in notes if note.strip()]
    translated = draft.get("translation")
    if not isinstance(translated, str) or not translated.strip():
        return None, issues + [{"code": "unavailable_translation"}]

    replacements = row["replacements"]
    seen = Counter(TOKEN.findall(translated))
    token_issues = [
        {"code": "marker_count", "marker": token, "source": item["source"], "found": seen[token]}
        for token, item in replacements.items()
        if seen[token] != 1
    ]
    token_issues.extend(
        {"code": "foreign_marker", "marker": token}
        for token in seen
        if token not in replacements
    )
    if token_issues:
        return None, issues + token_issues

    extra = [match.group() for match in PROTECTED.finditer(TOKEN.sub(" ", translated))]
    if extra:
        issues.append({"code": "unprotected_literal", "detail": extra})
    text = TOKEN.sub(lambda match: replacements[match.group()]["value"], translated)
    return text, issues


def assemble(prepared: list[dict], drafts: list[dict], case: dict, input_id=None) -> dict:
    if not prepared or not isinstance(case, dict) or "case_id" not in case:
        raise ValueError("Assemble requires prepared segments and the original case_id.")
    expected = {row["id"] for row in prepared}
    draft_counts = Counter()
    by_id = {}
    problems = []
    for row in drafts:
        segment_id = row.get("id")
        if not isinstance(segment_id, str) or segment_id not in expected:
            problems.append({"segment_id": segment_id, "code": "unknown_segment"})
            continue
        draft_counts[segment_id] += 1
        by_id[segment_id] = row

    segments = []
    glossary = {}
    for row in prepared:
        segment_id = row["id"]
        target, issues = restore_segment(row, by_id.get(segment_id), draft_counts[segment_id] > 1)
        status = "untranslated"
        if target is not None:
            status = "needs_review" if issues else "ready"
        for issue in issues:
            problems.append({"segment_id": segment_id, "source": row["source"], **issue})
        for item in row["replacements"].values():
            if item["kind"] == "term":
                glossary[item["source"]] = item["value"]
        segments.append({
            "id": segment_id,
            "kind": row["kind"],
            "source": row["source"],
            "source_text": row["source_text"],
            "translation": target,
            "status": status,
        })

    counts = Counter(row["status"] for row in segments)
    files = list(dict.fromkeys(row["source"]["file"] for row in prepared))
    if input_id is None:
        input_id = case.get("input_id")
    if input_id is None:
        input_id = files[0] if len(files) == 1 else case["case_id"]
    status = "success"
    if problems:
        status = "partial" if counts["ready"] or counts["needs_review"] else "unable_to_determine"
    return {
        "case_id": case["case_id"],
        "input_id": input_id,
        "status": status,
        "segments": segments,
        "sources": files,
        "glossary": glossary,
        "coverage": {
            "requested": len(segments),
            "ready": counts["ready"],
            "needs_review": counts["needs_review"],
            "untranslated": counts["untranslated"],
        },
        "uncertainty": problems,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    preparation = commands.add_parser("prepare")
    preparation.add_argument("--segments", type=Path, required=True)
    preparation.add_argument("--glossary", type=Path)
    preparation.add_argument("--output", type=Path, required=True)
    assembly = commands.add_parser("assemble")
    assembly.add_argument("--prepared", type=Path, required=True)
    assembly.add_argument("--translations", type=Path, required=True)
    assembly.add_argument("--case", type=Path, required=True)
    assembly.add_argument("--input-id")
    assembly.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            dump_rows(args.output, prepare(read_jsonl(args.segments), load_glossary(args.glossary)))
        else:
            case = json.loads(args.case.read_text(encoding="utf-8-sig"))
            result = assemble(read_jsonl(args.prepared), read_jsonl(args.translations), case, args.input_id)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
