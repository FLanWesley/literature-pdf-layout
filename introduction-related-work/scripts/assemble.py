#!/usr/bin/env python3
"""Check claim provenance and assemble a manuscript from drafted paragraphs."""

import argparse
from functools import cache
import json
from pathlib import Path
import re
import subprocess


PRIOR_ROLES = {"context", "prior_method", "prior_result", "limitation"}
STUDY_ROLES = {"method", "result", "plan"}
CROSS_REFERENCE = re.compile(
    r"\b(?:fig(?:ure)?|tab(?:le)?|eq(?:uation)?|section)\.?\s*\d+(?:\.\d+)*"
    r"|(?:图|表|附表|附图|§|第)\s*\d+(?:\.\d+)*",
    re.I,
)
QUANTITY = re.compile(
    r"(?<![A-Za-z0-9_.])[+−-]?(?:\d+(?:[.,]\d+)*|\.\d+)(?:[eE][+−-]?\d+)?"
    r"(?:[ \t]*(?:%|‰|°[CF]|(?:mV|kV|V|μm|µm|nm|mm|cm|mL|mol|mg|kg|ms|min|s|h|Hz|kHz|Pa|MPa|K|dB|rpm)(?![A-Za-z])))?"
    r"(?![A-Za-z0-9_])"
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def indexed(records, category):
    index = {}
    for row in records:
        key = row.get("id")
        if not isinstance(key, str) or not key.strip() or key in index:
            raise ValueError(f"{category}: missing or duplicate ID {key!r}")
        index[key] = row
    return index


def normalized(text):
    return " ".join(text.split())


def contains_excerpt(text, quote):
    needle = normalized(quote)
    left = r"(?<![\d.,+−-])" if needle[0].isdigit() else ""
    right = r"(?!\d|[.,]\d)" if needle[-1].isdigit() else ""
    return re.search(left + re.escape(needle) + right, normalized(text)) is not None


def quantities(text):
    cleaned = CROSS_REFERENCE.sub("", text)
    return {re.sub(r"\s+", "", m.group()).replace("−", "-") for m in QUANTITY.finditer(cleaned)}


def work_identity(source):
    doi = str(source.get("doi") or "").strip().lower()
    if doi:
        return "doi", re.sub(r"^(?:doi:\s*|https?://(?:dx\.)?doi\.org/)", "", doi)
    return "entry", normalized(source.get("entry") or source["file"]).casefold()


@cache
def excerpt_text(path, page):
    if path.suffix.lower() == ".pdf":
        result = subprocess.run(
            ["pdftotext", "-enc", "UTF-8", "-f", str(page), "-l", str(page), str(path), "-"],
            capture_output=True, check=True,
        )
        return result.stdout.decode("utf-8")
    return path.read_text(encoding="utf-8-sig")


def verify_evidence(row, sources, materials):
    source = sources[row["source_id"]]
    role = row["role"]
    allowed = PRIOR_ROLES if source["kind"] == "prior" else STUDY_ROLES if source["kind"] == "study" else set()
    if role not in allowed:
        raise ValueError("evidence role does not match the material's origin")
    if not isinstance(row.get("locator"), str) or not row["locator"].strip():
        raise ValueError("evidence needs an actual source locator")
    path = (materials / source["file"]).resolve()
    if not path.is_relative_to(materials) or not path.is_file():
        raise ValueError(f"material is missing or outside materials directory: {source['file']}")
    page = row.get("page")
    if path.suffix.lower() == ".pdf" and (type(page) is not int or page < 1):
        raise ValueError("PDF evidence needs a physical page number")
    if row.get("mode") == "visual":
        if not isinstance(row.get("observation"), str) or not row["observation"].strip():
            raise ValueError("visual evidence needs a specific observation from the original")
        return "visual_locator"
    quote = row.get("quote")
    if not isinstance(quote, str) or not quote.strip():
        raise ValueError("text evidence needs a source excerpt")
    text = excerpt_text(path, page)
    if "lines" in row:
        start, end = row["lines"]
        lines = text.splitlines()
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= len(lines):
            raise ValueError("evidence line range is outside the source")
        text = "\n".join(lines[start - 1:end])
    if not contains_excerpt(text, quote):
        raise ValueError("excerpt was not found at the stated source location")
    return "text_match"


def check_claim(item, evidence, sources, style):
    text = item["text"].strip()
    kind = item["kind"]
    refs = item.get("evidence_ids", [])
    if not text:
        return "empty prose", []
    if kind == "transition":
        if refs or quantities(text):
            return "a factual or cited sentence needs a claim kind", []
        return None, []
    if not refs or any(key not in evidence or not evidence[key].get("verification") for key in refs):
        return "claim needs verified and locatable evidence", []
    rows = [evidence[key] for key in refs]
    priors = list(dict.fromkeys(row["source_id"] for row in rows if row["role"] in PRIOR_ROLES))
    roles = {row["role"] for row in rows}
    if kind in {"background", "related"} and not priors:
        return "prior-work claim needs external research evidence", []
    if kind == "comparison":
        distinct_works = {work_identity(sources[key]) for key in priors}
        if len(distinct_works) < 2 or not str(item.get("axis", "")).strip():
            return "comparison needs a common axis and two distinct prior works", []
    if kind == "gap" and ("limitation" not in roles or not str(item.get("scope", "")).strip()):
        return "gap needs a defined scope and evidence of what the reviewed work covers or omits", []
    if kind in STUDY_ROLES and kind not in roles:
        return f"{kind} claim needs evidence from the corresponding part of this study", []
    if kind not in {"background", "related", "comparison", "gap"} | STUDY_ROLES:
        return "unknown claim kind", []
    if kind in STUDY_ROLES:
        numeric_roles = {"method", "result"} if kind == "result" else {kind}
        numeric_rows = [row for row in rows if row["role"] in numeric_roles]
    else:
        numeric_rows = rows
    supported_numbers = set().union(*(quantities(row.get("quote") or row.get("observation") or "") for row in numeric_rows))
    if kind not in STUDY_ROLES:
        supported_numbers.update(str(sources[key]["year"]) for key in priors if sources[key].get("year") is not None)
    missing = quantities(text) - supported_numbers
    if missing:
        return "quantities not found in the relevant source excerpts: " + ", ".join(sorted(missing)), []
    if style != "none" and any(not sources[key].get("entry") for key in priors):
        return "external citation is missing a supplied reference entry", []
    if style == "author-year" and any(not sources[key].get("label") for key in priors):
        return "external citation is missing its author-year label", []
    return None, priors


def attach_citation(text, citation):
    if not citation:
        return text
    if text[-1] in ".!?。！？；;":
        return text[:-1].rstrip() + " " + citation + text[-1]
    return text + " " + citation


def assemble(draft, materials, case=None):
    case = case or {}
    sources = indexed(draft["sources"], "source")
    evidence = indexed(draft["evidence"], "evidence")
    sections = draft["sections"]
    entries = indexed((item for section in sections for paragraph in section["paragraphs"] for item in paragraph), "claim")
    style = draft.get("style", "numeric")
    if style not in {"numeric", "author-year", "none"}:
        raise ValueError("style must be numeric, author-year or none")
    uncertainty = list(draft.get("uncertainty", []))
    for row in evidence.values():
        row.pop("verification", None)
        try:
            row["verification"] = verify_evidence(row, sources, materials)
        except (KeyError, OSError, TypeError, ValueError, subprocess.CalledProcessError) as exc:
            uncertainty.append({"evidence_id": row["id"], "reason": str(exc)})
    checked = {identifier: check_claim(item, evidence, sources, style) for identifier, item in entries.items()}

    reference_order = {}
    claims, changes, parts = [], list(draft.get("changes", [])), []
    withheld = 0
    spacer = "" if draft.get("language", "").lower() in {"zh", "zh-cn", "中文"} else " "
    for section in sections:
        paragraphs = []
        for paragraph_no, paragraph in enumerate(section["paragraphs"], 1):
            units = []
            for item in paragraph:
                reason, prior = checked[item["id"]]
                for gap in item.get("addresses", []):
                    if gap not in entries or entries[gap]["kind"] != "gap" or checked[gap][0] is not None:
                        reason = reason or f"claimed gap link {gap!r} does not resolve to a supported gap"
                audit = {**item, "section": section["heading"], "paragraph": paragraph_no}
                if reason:
                    withheld += 1
                    claims.append({**audit, "status": "withheld", "reason": reason})
                    uncertainty.append({"claim_id": item["id"], "reason": reason})
                    continue
                for key in prior:
                    reference_order.setdefault(key, len(reference_order) + 1)
                if style == "numeric" and prior:
                    citation = "[" + ", ".join(str(reference_order[key]) for key in prior) + "]"
                elif style == "author-year" and prior:
                    cited = sorted(prior, key=lambda key: sources[key]["label"].casefold())
                    citation = "(" + "; ".join(sources[key]["label"] for key in cited) + ")"
                else:
                    citation = ""
                units.append(attach_citation(item["text"].strip(), citation))
                claims.append({**audit, "status": "rendered", "citation": citation, "source_ids": prior})
            if units:
                paragraphs.append(spacer.join(units))
        if paragraphs:
            parts.append("## " + section["heading"] + "\n\n" + "\n\n".join(paragraphs))

    references = ""
    if style != "none" and reference_order:
        keys = list(reference_order)
        if style == "author-year":
            keys.sort(key=lambda key: (sources[key].get("sort_key") or sources[key]["label"]).casefold())
        lines = []
        for key in keys:
            prefix = f"[{reference_order[key]}] " if style == "numeric" else ""
            lines.append(prefix + sources[key]["entry"])
        references = "\n\n".join(lines) + "\n"
        parts.append("## " + draft.get("references_heading", "References") + "\n\n" + references.rstrip())

    status = draft.get("status", "success")
    if withheld and status == "success":
        status = "partial" if parts else "unavailable"
    result = {
        "case_id": case.get("case_id", draft.get("case_id")),
        "input_id": case.get("input_id", draft.get("input_id")),
        "status": status,
        "result": {"manuscript": "manuscript.md", "bibliography": "references.md", "claims": claims},
        "sources": list(sources.values()), "evidence": list(evidence.values()),
        "changes": changes, "uncertainty": uncertainty,
    }
    return "\n\n".join(parts) + ("\n" if parts else ""), references, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--materials", type=Path, required=True)
    parser.add_argument("--case", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        draft = read_json(args.draft)
        case = read_json(args.case) if args.case else {}
        text, references, result = assemble(draft, args.materials.resolve(), case)
        args.output.mkdir(parents=True, exist_ok=True)
        for name, content in (("manuscript.md", text), ("references.md", references)):
            (args.output / name).write_bytes(content.encode("utf-8"))
        (args.output / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        claims = result["result"]["claims"]
        print(json.dumps({"status": result["status"], "rendered": sum(c["status"]=="rendered" for c in claims),
                          "withheld": sum(c["status"]=="withheld" for c in claims)}))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
