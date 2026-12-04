#!/usr/bin/env python3
"""Bind citations to verified record IDs before rendering a synchronized manuscript."""

import argparse
from collections import defaultdict
from bisect import bisect_right
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote


PROTECTED = re.compile(
    r"^ *(\x60{3,}|~{3,})[^\r\n]*\r?\n[\s\S]*?^ *\1[ \t]*(?=\r?$)"
    r"|\x60+[^\x60\r\n]+\x60+|\$\$[\s\S]*?\$\$|(?<!\\)\$[^$\r\n]+\$|\\\([\s\S]*?\\\)|\\\[[\s\S]*?\\\]"
    r"|!?\[[^\]\r\n]*\]\([^\r\n)]*\)",
    re.MULTILINE,
)
CANDIDATE = re.compile(
    r"\[\s*\d+(?:\s*[,;，、–—-]\s*\d+)*\s*\]"
    r"|\[[^\]\r\n]*@[\w:-]+[^\]\r\n]*\]"
    r"|\\(?:cite\w*|autocite|parencite|textcite|nocite)\*?(?:\[[^\]\r\n]*\])*\{[^{}\r\n]+\}"
    r"|[（(](?=[^()（）\r\n]*[A-Za-z\u3400-\u9fff])[^()（）\r\n]{1,160}?[，,\s][12]\d{3}[a-z]?"
    r"(?:[;,；，][^()（）\r\n]+)?[)）]"
)
ASCII_FOLD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")
ROLES = {"support", "background", "existing"}
NUMERIC_MARK = re.compile(r"\[\s*\d+(?:\s*[,;，、–—-]\s*\d+)*\s*\]")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def normalize_doi(value):
    raw = (value or "").strip()
    proxy = re.match(r"https?://(?:dx\.)?doi\.org/", raw, flags=re.I)
    if proxy:
        raw = unquote(re.split(r"[?#]", raw[proxy.end():], maxsplit=1)[0])
    else:
        raw = re.sub(r"^doi:\s*", "", raw, flags=re.I)
    doi = raw.translate(ASCII_FOLD)
    return doi if re.fullmatch(r"10\.\d+/\S+", doi) else ""


def comparable(value):
    if isinstance(value, list):
        return tuple(comparable(item) for item in value)
    text = unicodedata.normalize("NFKC", str(value)).casefold()
    return "".join(ch for ch in text if ch.isalnum())


def library_index(records, changes, uncertainty):
    library = {}
    for row in records:
        key = row["id"]
        if not isinstance(key, str) or not key.strip() or key in library:
            raise ValueError(f"invalid or duplicate reference ID: {key!r}")
        library[key] = dict(row)
    by_doi = defaultdict(list)
    aliases = {}
    blocked = {}
    for key, row in library.items():
        if row.get("state") == "excluded":
            blocked[key] = row.get("reason") or "library record excluded"
            fields = {name: row[name] for name in ("old_number", "title", "authors", "year", "doi", "source") if name in row}
            changes.append({"action": "exclude_record", "id": key, "reason": blocked[key], "original_record": fields})
        elif row.get("redirect_to"):
            continue
        else:
            doi = normalize_doi(row.get("doi"))
            if row.get("doi") and not doi:
                uncertainty.append({"id": key, "reason": "DOI syntax could not be verified", "value": row["doi"]})
            if doi:
                row["doi"] = doi
                by_doi[doi].append(key)
            aliases[key] = key

    for doi, ids in by_doi.items():
        if len(ids) < 2:
            continue
        conflicts = []
        for field in ("title", "authors", "year", "version", "venue"):
            values = {comparable(library[key][field]) for key in ids if library[key].get(field)}
            if len(values) > 1:
                conflicts.append(field)
        if conflicts:
            reason = "same DOI with conflicting " + ", ".join(conflicts)
            for key in ids:
                blocked[key] = reason
            uncertainty.append({"ids": ids, "doi": doi, "reason": reason})
            continue
        primary = max(ids, key=lambda key: sum(bool(library[key].get(field)) for field in (
            "title", "authors", "year", "venue", "pages", "entry", "source",
        )))
        for key in ids:
            aliases[key] = primary
            if key != primary:
                for field, value in library[key].items():
                    if value and not library[primary].get(field):
                        library[primary][field] = value
                changes.append({"action": "merge_record", "from": key, "to": primary, "doi": doi,
                                "source": library[key].get("source"), "basis": "same normalized DOI and compatible identity metadata"})

    for key, row in library.items():
        target = row.get("redirect_to")
        if not target or key in blocked:
            continue
        basis = row.get("redirect_basis")
        if target in aliases and target not in blocked and isinstance(basis, str) and basis.strip():
            aliases[key] = aliases[target]
            changes.append({"action": "merge_record", "from": key, "to": aliases[target], "basis": basis,
                            "source": row.get("source")})
        else:
            blocked[key] = "manual identity link needs a usable target and verified basis"
            uncertainty.append({"id": key, "reason": blocked[key]})
    return library, aliases, blocked


def line_starts(text):
    return [0] + [m.end() for m in re.finditer("\n", text)]


def spans(text):
    return [(m.start(), m.end()) for m in PROTECTED.finditer(text)]


def inventory(text, starts, protected):
    result = []
    for match in CANDIDATE.finditer(text):
        if any(match.start() < b and a < match.end() for a, b in protected):
            continue
        line = bisect_right(starts, match.start())
        result.append({"line": line, "column": match.start() - starts[line - 1] + 1,
                       "anchor": match.group(), "start": match.start(), "end": match.end()})
    return result


def location(text, starts, row):
    line, anchor = row["line"], row["anchor"]
    if type(line) is not int or not 1 <= line <= len(starts) or not isinstance(anchor, str) or not anchor.strip():
        raise ValueError("citation needs a valid line and nonempty original anchor")
    left = starts[line - 1]
    right = starts[line] if line < len(starts) else len(text)
    content = text[left:right].rstrip("\r\n")
    if "column" in row:
        offset = row["column"] - 1
        if offset < 0 or content[offset:offset + len(anchor)] != anchor:
            raise ValueError(f"anchor does not match line {line}, column {row['column']}")
    else:
        offset = content.find(anchor)
        if offset < 0 or content.find(anchor, offset + 1) >= 0:
            raise ValueError(f"anchor needs one exact match on line {line}: {anchor!r}")
    return left + offset, left + offset + len(anchor)


def bibliography_entry(row):
    if isinstance(row.get("entry"), str) and row["entry"].strip():
        return row["entry"].strip()
    parts = [", ".join(row.get("authors") or []), row.get("title"), row.get("venue"), str(row.get("year") or "")]
    details = ", ".join(str(row[key]) for key in ("volume", "issue", "pages") if row.get(key))
    tail = "https://doi.org/" + row["doi"] if normalize_doi(row.get("doi")) else row.get("url")
    return ". ".join(str(value).rstrip(".") for value in [*parts, details, tail] if value) + "."


def original_numbers(text):
    """Expand a numeric group against the supplied old roster, including missing slots."""
    labels = []
    for part in re.split(r"[,;，、]", text[1:-1]):
        ends = [int(value) for value in re.split(r"[-–—]", part)]
        if len(ends) == 1:
            labels.append(ends[0])
            continue
        if len(ends) != 2:
            labels.append(part.strip())
            continue
        first, last = ends
        if last < first or last - first + 1 > 1000:
            labels.append(part.strip())
            continue
        labels.extend(range(first, last + 1))
    return list(dict.fromkeys(str(value) for value in labels))


def bind_old_markers(candidates, plan, starts, text):
    """Carry known original labels through the edit, allowing explicit edits to override them."""
    explicit = plan.get("citations", [])
    original = defaultdict(list)
    for record in plan["library"]:
        if record.get("old_number") is not None:
            original[str(record["old_number"])].append(record["id"])
    for label, identity in plan.get("original_labels", {}).items():
        original[label] = identity if isinstance(identity, list) else [identity]

    overrides = [location(text, starts, row) for row in explicit
                 if row.get("action", "replace") in {"replace", "remove", "ignore"}]
    auto = []
    for candidate in candidates:
        anchor = candidate["anchor"]
        if any(a <= candidate["start"] and candidate["end"] <= b for a, b in overrides):
            continue
        if plan.get("bind_numeric") and NUMERIC_MARK.fullmatch(anchor):
            labels = original_numbers(anchor)
        elif anchor in original:
            labels = [anchor]
        else:
            continue

        links, gaps = [], []
        for label in labels:
            ids = list(dict.fromkeys(original.get(label, [])))
            if not ids:
                gaps.append(f"Original label {label} has no supplied record")
            for key in ids:
                links.append({"id": key, "role": "existing", "original_label": label,
                              "basis": f"Original label {label} in the supplied reference roster"})
        auto.append({**candidate, "links": links, "binding": "original_roster", "gaps": gaps})
    return [*explicit, *auto]


def apply_plan(text, plan):
    style = plan.get("style", "numeric")
    if style not in {"numeric", "author-year"}:
        raise ValueError("style must be numeric or author-year")
    pending_marker = plan.get("pending_marker", "[citation to verify]")
    if not isinstance(pending_marker, str) or not pending_marker.strip() or "\n" in pending_marker or CANDIDATE.search(pending_marker):
        raise ValueError("pending_marker must be a single-line review marker distinct from an active citation")
    changes = list(plan.get("changes", []))
    uncertainty = list(plan.get("uncertainty", []))
    library, aliases, blocked = library_index(plan["library"], changes, uncertainty)
    starts, protected = line_starts(text), spans(text)
    candidates = inventory(text, starts, protected)
    covered = set()
    operations = []
    labels = defaultdict(set)
    if style == "author-year":
        for key in set(aliases.values()) - blocked.keys():
            label = library[key].get("label")
            if label:
                labels[label.strip().casefold()].add(key)

    for row in bind_old_markers(candidates, plan, starts, text):
        a, b = location(text, starts, row)
        action = row.get("action", "replace")
        if action not in {"replace", "insert_before", "insert_after", "remove", "ignore"}:
            raise ValueError(f"unsupported citation action: {action!r}")
        if action in {"remove", "ignore"} and not row.get("reason"):
            raise ValueError(f"{action} requires a reason at line {row['line']}")
        if action in {"replace", "remove"}:
            contained = [c for c in candidates if a <= c["start"] and c["end"] <= b]
            if contained:
                remainder = text[a:b]
                for c in reversed(contained):
                    remainder = remainder[:c["start"] - a] + remainder[c["end"] - a:]
                if remainder.strip(" \t,;，、"):
                    raise ValueError(f"replacement anchor includes text outside the citation at line {row['line']}")
        if action in {"replace", "remove", "ignore"}:
            covered.update(c["start"] for c in candidates if a <= c["start"] and c["end"] <= b)
        entry = {"line": row["line"], "column": a - starts[row["line"] - 1] + 1,
                 "action": action, "anchor": row["anchor"], "reason": row.get("reason"), "links": [],
                 "binding": row.get("binding", "explicit")}
        if row.get("claim"):
            entry["claim"] = row["claim"]
        if row.get("limitation"):
            entry["limitation"] = row["limitation"]
            uncertainty.append({"line": row["line"], "anchor": row["anchor"], "reason": row["limitation"]})
        if action == "ignore":
            entry["after"] = row["anchor"]
            operations.append((a, b, entry, []))
            continue
        start, stop = ((a, a) if action == "insert_before" else (b, b) if action == "insert_after" else (a, b))
        if any((start < j and i < stop) or (start == stop and i < start < j) for i, j in protected):
            raise ValueError(f"citation edit touches protected markup at line {row['line']}")
        ids = []
        gaps = list(row.get("gaps", []))
        group_targets = defaultdict(set)
        if entry["binding"] == "original_roster":
            for link in row.get("links", []):
                key = link["id"]
                group_targets[link["original_label"]].add(aliases.get(key, key))
        for link in [] if action == "remove" else row.get("links", []):
            key, role, basis = link["id"], link.get("role"), link.get("basis")
            ref = aliases.get(key)
            record = library.get(ref, {})
            original = library.get(key, {})
            label = record.get("label")
            if len(group_targets[link.get("original_label")]) > 1:
                issue = "Original label points to distinct records and needs instance-level resolution"
            elif key in blocked or ref in blocked:
                issue = blocked.get(key) or blocked[ref]
            elif role == "uncertain" and isinstance(basis, str) and basis.strip():
                issue = basis
            elif not ref or not record.get("title") or not record.get("source"):
                issue = "usable bibliographic identity or source is missing"
            elif role not in ROLES or not isinstance(basis, str) or not basis.strip():
                issue = "claim-to-reference link needs an accepted role and specific evidence"
            elif style == "author-year" and (not label or len(labels[label.strip().casefold()]) != 1):
                issue = "author-year label is missing or ambiguous"
            else:
                issue = None
            entry["links"].append({**link, "original_label": link.get("original_label", original.get("old_number")),
                                   "resolved_id": ref if issue is None else None, "issue": issue})
            if issue:
                uncertainty.append({"line": row["line"], "id": key, "reason": issue, "basis": basis})
                gaps.append(issue)
            elif ref not in ids:
                ids.append(ref)
        uncertainty.extend({"line": row["line"], "anchor": row["anchor"], "reason": gap}
                           for gap in row.get("gaps", []))
        if action != "remove" and not ids and not row.get("links"):
            if not gaps and not row.get("limitation"):
                uncertainty.append({"line": row["line"], "anchor": row["anchor"],
                                    "reason": row.get("reason") or "citation could not be resolved"})
        entry["gaps"] = list(dict.fromkeys(gaps))
        if row.get("pending_marker") is not None:
            marker = row["pending_marker"]
            if not isinstance(marker, str) or not marker.strip() or "\n" in marker or CANDIDATE.search(marker):
                raise ValueError(f"invalid pending marker at line {row['line']}")
            entry["pending_marker"] = marker
            if not gaps and not row.get("limitation"):
                uncertainty.append({"line": row["line"], "anchor": row["anchor"], "reason": marker})
        operations.append((start, stop, entry, ids))

    unresolved = [c for c in candidates if c["start"] not in covered]
    if unresolved:
        uncertainty.extend({**c, "reason": "unclassified citation candidate; resolve or mark ignore before reordering"} for c in unresolved)
        return text, plan.get("original_references", ""), [], changes, uncertainty, []

    ordered = sorted(operations, key=lambda item: (item[0], item[1]))
    numbers = {}
    output = []
    mapping = []
    last = 0
    for start, stop, entry, ids in ordered:
        action = entry["action"]
        if action == "ignore":
            mapping.append(entry)
            continue
        if start < last:
            raise ValueError(f"overlapping edits at line {entry['line']}")
        for key in ids:
            numbers.setdefault(key, len(numbers) + 1)
        if action == "remove":
            rendered = ""
        elif not ids:
            rendered = entry.get("pending_marker", pending_marker)
        elif style == "numeric":
            digits = [str(n) for n in sorted(numbers[key] for key in ids)]
            rendered = ", ".join(f"[{n}]" for n in digits) if plan.get("numeric_group") == "separate" else "[" + ", ".join(digits) + "]"
        else:
            rendered = "(" + "; ".join(library[key]["label"] for key in sorted(ids, key=lambda key: library[key]["label"].casefold())) + ")"
        if ids and (entry["gaps"] or entry.get("pending_marker")):
            rendered += " " + entry.get("pending_marker", pending_marker)
        if action == "insert_after":
            rendered = " " + rendered
        if action == "insert_before":
            rendered += " "
        output.extend([text[last:start], rendered])
        last = stop
        for link in entry["links"]:
            key = link["resolved_id"]
            link["new_label"] = (numbers[key] if style == "numeric" else library[key]["label"]) if key else None
        entry.update({"before": text[start:stop], "after": rendered, "reference_ids": ids})
        mapping.append(entry)
        changes.append(entry)
    output.append(text[last:])
    ids = list(numbers)
    if style == "author-year":
        ids.sort(key=lambda key: (library[key].get("sort_key") or library[key]["label"]).casefold())
    refs = []
    rendered_refs = []
    for key in ids:
        line = bibliography_entry(library[key])
        if style == "numeric":
            line = f"[{numbers[key]}] " + line
        refs.append({**library[key], "number": numbers[key] if style == "numeric" else None, "rendered": line})
        rendered_refs.append(line)
    return "".join(output), "\n\n".join(rendered_refs), mapping, changes, uncertainty, refs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    scan = sub.add_parser("scan")
    scan.add_argument("body", type=Path)
    apply = sub.add_parser("apply")
    apply.add_argument("body", type=Path)
    apply.add_argument("plan", type=Path)
    apply.add_argument("--case", type=Path)
    apply.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        text = args.body.read_bytes().decode("utf-8-sig")
        if args.command == "scan":
            print(json.dumps(inventory(text, line_starts(text), spans(text)), ensure_ascii=False, indent=2))
            return
        plan = read_json(args.plan)
        case = read_json(args.case) if args.case else {}
        revised, bib, mapping, changes, uncertainty, refs = apply_plan(text, plan)
        heading = plan.get("references_heading", "References")
        manuscript_name = "manuscript.md"
        body = revised + (("\n\n## " + heading + "\n\n" + bib.rstrip() + "\n") if bib else "")
        result = {
            "case_id": case.get("case_id", plan.get("case_id")),
            "input_id": case.get("input_id", plan.get("input_id", args.body.name)),
            "status": "partial" if uncertainty else "success",
            "result": {"manuscript": manuscript_name, "bibliography": "references.md", "references": refs,
                       "citation_map": mapping,
                       "coverage": {
                           "automatic_bindings": sum(row["binding"] == "original_roster" for row in mapping),
                           "supported_locations": sum(any(link.get("new_label") is not None and link["role"] == "support"
                                                          for link in row["links"]) for row in mapping),
                           "locations_requiring_review": sum(bool(row.get("gaps") or row.get("limitation") or
                                                                   row.get("pending_marker")) for row in mapping),
                       }},
            "sources": [{"file": plan.get("source_file", args.body.name)}] + [
                {"id": row["id"], "source": row.get("source")} for row in plan["library"]
            ],
            "changes": changes, "uncertainty": uncertainty,
        }
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / manuscript_name).write_bytes(body.encode("utf-8"))
        (args.output / "references.md").write_text((bib.rstrip() + "\n") if bib else "", encoding="utf-8")
        (args.output / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["status"], "citations": len(mapping), "references": len(refs)}))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
