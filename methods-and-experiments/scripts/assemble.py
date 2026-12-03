#!/usr/bin/env python3
"""Assemble a manuscript and parameter table from the same traceable run settings."""

import argparse
import csv
from decimal import Decimal, InvalidOperation
from functools import cache
import json
from pathlib import Path
import re


PRIORITY = {"default": 0, "specified": 1, "actual": 2}
TOKEN = re.compile(r"\{\{([a-zA-Z0-9_.-]+)\}\}")
CROSS_REFERENCE = re.compile(r"\b(?:fig(?:ure)?|tab(?:le)?|eq(?:uation)?|section)\.?\s*\d+(?:\.\d+)*|(?:图|表|附表|附图|§|第)\s*\d+(?:\.\d+)*", re.I)
NUMBER = re.compile(r"(?<![A-Za-z0-9_.-])[+−-]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][+−-]?\d+)?(?![A-Za-z0-9_]|\.\d)")


@cache
def read_text(path):
    return path.read_text(encoding="utf-8-sig")


@cache
def read_json(path):
    return json.loads(read_text(path))


@cache
def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def indexed(rows, category):
    records = {}
    for row in rows:
        key = row.get("id")
        if not isinstance(key, str) or not key.strip() or key in records:
            raise ValueError(f"{category}: missing or duplicate ID {key!r}")
        records[key] = row
    return records


def display(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return ", ".join(display(part) for part in value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def comparable(value):
    if isinstance(value, list):
        return ("list", tuple(comparable(part) for part in value))
    if isinstance(value, dict):
        return ("object", tuple((key, comparable(part)) for key, part in sorted(value.items())))
    return ("scalar", display(value))


def contains_excerpt(full, quote):
    needle = " ".join(quote.split())
    if not needle:
        return False
    left = r"(?<![\d.,+−-])" if needle[0].isdigit() else ""
    right = r"(?!\d|[.,]\d)" if needle[-1].isdigit() else ""
    return re.search(left + re.escape(needle) + right, " ".join(full.split())) is not None


def pick_json(node, pointer):
    if pointer == "":
        return node
    if not pointer.startswith("/"):
        raise ValueError("JSON pointer must start with '/'")
    for part in pointer[1:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            if not re.fullmatch(r"0|[1-9]\d*", part):
                raise ValueError("invalid JSON array index")
            node = node[int(part)]
        else:
            node = node[part]
    return node


def extract(row, root):
    location = row.get("locator")
    if not isinstance(location, str) or not location.strip():
        raise ValueError("evidence needs a specific locator")
    path = (root / row["file"]).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"material is missing or outside the material directory: {row['file']}")
    if "pointer" in row:
        value = pick_json(read_json(path), row["pointer"])
    elif "row" in row:
        record = row["row"]
        if type(record) is not int or record < 1:
            raise ValueError("CSV record number must be positive")
        value = read_csv(path)[record - 1][row["column"]]
    else:
        text = read_text(path)
        if "lines" in row:
            first, last = row["lines"]
            lines = text.splitlines()
            if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(lines):
                raise ValueError("line range is outside the source")
            text = "\n".join(lines[first - 1:last])
        quote = row["quote"]
        if not contains_excerpt(text, quote):
            raise ValueError("excerpt not found at the specified location")
        value = row.get("value", quote)
        if "value" in row and not contains_excerpt(quote, display(value)):
            raise ValueError("the stated value was not found in the excerpt")
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValueError("source has no usable value")
    return value


def resolve(fact, evidence):
    usable = []
    for row in fact["observations"]:
        state, evidence_id = row["state"], row["evidence_id"]
        if state not in PRIORITY:
            raise ValueError(f"unknown state {state!r}")
        source = evidence.get(evidence_id, {})
        if source.get("verification") == "matched":
            usable.append({**row, "value": source["value"]})
    if not usable:
        return {**fact, "status": "missing", "reason": "No observation could be verified."}
    state = max((r["state"] for r in usable), key=PRIORITY.get)
    strongest = [r for r in usable if r["state"] == state]
    if len({comparable(r["value"]) for r in strongest}) > 1:
        return {**fact, "status": "conflict", "reason": "Conflicting values at the same evidence level.",
                "observed_values": usable}
    value = strongest[0]["value"]
    unit = fact.get("unit", "")
    if unit:
        unit_row = evidence.get(fact.get("unit_evidence_id"), {})
        selected = [evidence[r["evidence_id"]] for r in strongest]
        unit_sources = [r.get("quote", display(r["value"])) for r in selected]
        if unit_row.get("verification") == "matched":
            unit_sources.append(unit_row.get("quote", display(unit_row["value"])))
        if not any(re.search(r"(?<![A-Za-z])" + re.escape(unit) + r"(?![A-Za-z])", text) for text in unit_sources):
            return {**fact, "status": "missing_unit", "reason": "The stated unit is missing from the supplied unit evidence.",
                    "observed_values": usable}
    text = display(value)
    if unit:
        text += ("" if unit in {"%", "‰"} else " ") + unit
    return {**fact, "status": "resolved", "value": value, "effective_state": state, "display": text,
            "selected_evidence_ids": [r["evidence_id"] for r in strongest], "observed_values": usable}


def derive_difference(fact, facts, zh):
    left_id, right_id = fact["difference"]
    left, right = facts.get(left_id, {}), facts.get(right_id, {})
    if any(r.get("status") != "resolved" or r["effective_state"] == "default" for r in (left, right)):
        return {**fact, "status": "missing", "reason": "Difference needs two verified non-default values."}
    unit = left.get("unit", "")
    if unit != right.get("unit", ""):
        return {**fact, "status": "missing_unit", "reason": "Difference needs values in the same unit."}
    try:
        value = Decimal(str(left["value"])) - Decimal(str(right["value"]))
        if not value.is_finite():
            raise InvalidOperation
    except InvalidOperation:
        return {**fact, "status": "missing", "reason": "Difference needs two finite numerical values."}
    if unit == "%":
        unit = "个百分点" if zh else "percentage points"
    number = format(value, "f")
    if "." in number:
        number = number.rstrip("0").rstrip(".")
    selected = list(dict.fromkeys(left["selected_evidence_ids"] + right["selected_evidence_ids"]))
    return {**fact, "status": "resolved", "value": number, "unit": unit, "effective_state": "derived",
            "display": f"{number} {unit}".strip(), "selected_evidence_ids": selected, "observed_values": []}


def table_cell(value):
    return str(value).replace("|", "\\|").replace("\r", "").replace("\n", "<br>")


def table(headers, rows):
    def line(values):
        return "| " + " | ".join(table_cell(v) for v in values) + " |"
    return "\n".join([line(headers), line(["---"] * len(headers)), *(line(row) for row in rows)]) + "\n"


def comparison_rows(checks, facts):
    for check in checks:
        left = facts.get(check["left"], {})
        right = facts.get(check["right"], {})
        if any(x.get("status") != "resolved" or x["effective_state"] == "default" for x in (left, right)):
            outcome = "unknown"
        elif (comparable(left["value"]), left.get("unit")) != (comparable(right["value"]), right.get("unit")):
            outcome = "different"
        else:
            outcome = "matched"
        yield {**check, "left_display": left.get("display"), "right_display": right.get("display"), "status": outcome}


def assemble(draft, root, case=None):
    case = case or {}
    evidence = indexed(draft["evidence"], "evidence")
    uncertainty = list(draft.get("uncertainty", []))
    changes = list(draft.get("changes", []))
    zh = draft.get("language", "").lower() in {"zh", "zh-cn", "中文"}
    for row in evidence.values():
        try:
            row["value"] = extract(row, root)
            row["verification"] = "matched"
        except (OSError, ValueError, TypeError, IndexError, KeyError) as exc:
            row["verification"] = "unverified"
            uncertainty.append({"evidence_id": row["id"], "reason": str(exc)})
    supplied = indexed(draft["facts"], "fact")
    facts = {key: resolve(row, evidence) for key, row in supplied.items() if "difference" not in row}
    for key, row in supplied.items():
        if "difference" in row:
            facts[key] = derive_difference(row, facts, zh)
    for fact in facts.values():
        if fact["status"] != "resolved":
            uncertainty.append({"fact_id": fact["id"], "reason": fact["reason"]})
        elif any(comparable(row["value"]) != comparable(fact["value"]) for row in fact["observed_values"]):
            changes.append({"fact_id": fact["id"], "selected_evidence_ids": fact["selected_evidence_ids"],
                            "reason": "Selected the most direct evidence for this run and setting."})
    comparisons = list(comparison_rows(draft.get("comparisons", []), facts))
    comparison_status = {row["label"]: row["status"] for row in comparisons}

    spacer = "" if zh else " "
    missing = "待核" if zh else "unconfirmed"
    units, parts, seen = [], [], set()
    for section in draft["sections"]:
        paragraphs = []
        for number, paragraph in enumerate(section["paragraphs"], 1):
            rendered = []
            for unit in paragraph:
                uid = unit["id"]
                if uid in seen:
                    raise ValueError(f"duplicate manuscript unit ID {uid!r}")
                seen.add(uid)
                raw = unit["text"].strip()
                bindings = list(dict.fromkeys(TOKEN.findall(raw)))
                extra = unit.get("evidence_ids", [])
                unsupported = [key for key in bindings if facts.get(key, {}).get("status") != "resolved"]
                unmatched = [label for label in unit.get("requires_matched", []) if comparison_status.get(label) != "matched"]
                audit = {**unit, "section": section["heading"], "paragraph": number, "fact_ids": bindings}
                if not raw:
                    issue = "empty manuscript unit"
                elif unsupported:
                    issue = "unresolved facts: " + ", ".join(unsupported)
                elif unmatched:
                    issue = "comparison requirements are not matched: " + ", ".join(unmatched)
                elif "{{" in TOKEN.sub("", raw) or "}}" in TOKEN.sub("", raw):
                    issue = "unrecognized fact binding"
                elif NUMBER.search(CROSS_REFERENCE.sub("", TOKEN.sub("", raw))):
                    issue = "numeric text needs a fact binding"
                elif any(evidence.get(key, {}).get("verification") != "matched" for key in extra):
                    issue = "unverified evidence link"
                elif not bindings and not extra and unit.get("kind") != "transition":
                    issue = "a substantive manuscript unit needs source evidence"
                else:
                    issue = None
                if issue:
                    units.append({**audit, "status": "withheld", "reason": issue})
                    uncertainty.append({"claim_id": uid, "reason": issue})
                    continue

                def substitute(match):
                    fact = facts[match[1]]
                    suffix = ("（默认值）" if zh else " (default)") if fact["effective_state"] == "default" else ""
                    return fact["display"] + suffix

                text = TOKEN.sub(substitute, raw)
                refs = list(dict.fromkeys([
                    *extra,
                    *(key for fact_id in bindings for key in facts[fact_id]["selected_evidence_ids"]),
                    *(facts[fact_id]["unit_evidence_id"] for fact_id in bindings if facts[fact_id].get("unit_evidence_id")),
                ]))
                rendered.append(text)
                units.append({**audit, "rendered": text, "status": "rendered", "evidence_ids": refs})
            if rendered:
                paragraphs.append(spacer.join(rendered))
        if paragraphs:
            parts.append("## " + section["heading"] + "\n\n" + "\n\n".join(paragraphs))

    titles = ("项目", "适用范围", "值", "记录性质", "来源") if zh else ("Setting", "Scope", "Value", "Record", "Source")
    states = {"actual": "实际", "specified": "指定", "default": "默认", "derived": "计算"} if zh else {
        "actual": "actual", "specified": "specified", "default": "default", "derived": "calculated",
    }
    gaps = {"conflict": "记录冲突", "missing_unit": "单位待核"} if zh else {
        "conflict": "conflicting records", "missing_unit": "unit unconfirmed",
    }
    rows = []
    for fact in facts.values():
        if fact.get("table", True) is False:
            continue
        refs = fact.get("selected_evidence_ids") or [r["evidence_id"] for r in fact.get("observations", [])]
        references = ", ".join(f"{evidence[key]['file']} ({evidence[key]['locator']})" for key in refs if key in evidence)
        rows.append((fact["label"], fact["scope"], fact.get("display", gaps.get(fact["status"], missing)),
                     states.get(fact.get("effective_state"), missing), references))
    parameters = table(titles, rows)
    if rows:
        parts.append("## " + draft.get("table_heading", "参数与来源" if zh else "Settings and provenance") + "\n\n" + parameters.rstrip())
    if comparisons and draft.get("show_comparison_table"):
        headers = ("条件", "实验臂 A", "实验臂 B", "核查") if zh else ("Condition", "Arm A", "Arm B", "Check")
        labels = {"matched":"一致", "different":"不同", "unknown":"待核"} if zh else {s:s for s in ("matched","different","unknown")}
        checks = ((r["label"], r["left_display"] or missing, r["right_display"] or missing, labels[r["status"]]) for r in comparisons)
        parts.append("## " + draft.get("comparison_heading", "对照条件" if zh else "Comparison conditions") + "\n\n" + table(headers, checks).rstrip())
    status = draft.get("status", "success")
    if status == "success" and (any(f["status"] != "resolved" for f in facts.values()) or any(u["status"] == "withheld" for u in units)):
        status = "partial" if any(u["status"] == "rendered" for u in units) else "unavailable"
    result = {
        "case_id": case.get("case_id", draft.get("case_id")), "input_id": case.get("input_id", draft.get("input_id")),
        "status": status, "result": {"manuscript": "manuscript.md", "parameters": "parameters.md",
                                     "facts": list(facts.values()), "claims": units, "comparisons": comparisons},
        "sources": list(dict.fromkeys(row["file"] for row in evidence.values())), "evidence": list(evidence.values()),
        "changes": changes, "uncertainty": uncertainty,
    }
    return "\n\n".join(parts) + ("\n" if parts else ""), parameters, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--materials", type=Path, required=True)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        text, parameters, result = assemble(read_json(args.draft), args.materials.resolve(), read_json(args.case) if args.case else None)
        args.output.mkdir(parents=True, exist_ok=True)
        for name, value in (("manuscript.md", text), ("parameters.md", parameters)):
            (args.output / name).write_bytes(value.encode("utf-8"))
        (args.output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({"status": result["status"], "facts": len(result["result"]["facts"]),
                          "claims": len(result["result"]["claims"])}))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
