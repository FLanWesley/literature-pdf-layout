#!/usr/bin/env python3
"""Check evidence locators and export qualified scientific claims to TriG."""

import argparse
from datetime import datetime, timezone
from functools import cache
import json
from pathlib import Path
import re
import subprocess
import uuid


PREFIXES = """@prefix np: <http://www.nanopub.org/nschema#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix prov: <http://www.w3.org/ns/prov#> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
@prefix npt: <urn:evidence-nanopub:terms:> .
"""


def entities(records, category):
    by_id = {}
    for record in records:
        key = record.get("id")
        if not isinstance(key, str) or not key.strip() or key in by_id:
            raise ValueError(f"{category}: missing or duplicate ID {key!r}")
        by_id[key] = record
    return by_id


def text_present(value):
    return isinstance(value, str) and bool(value.strip())


def material_path(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"material is missing or outside the materials directory: {name}")
    return path


@cache
def read_text(path):
    return path.read_text(encoding="utf-8-sig")


@cache
def pdf_page(path, page):
    result = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", "-f", str(page), "-l", str(page), str(path), "-"],
        check=True, capture_output=True,
    )
    return result.stdout.decode("utf-8").removesuffix("\f")


def contains_quote(text, quote):
    needle = " ".join(quote.split())
    before = r"(?<![\d.,+\-−±])" if needle[0].isdigit() else ""
    after = r"(?!\d|[.,]\d)" if needle[-1].isdigit() else ""
    return re.search(before + re.escape(needle) + after, " ".join(text.split())) is not None


def verify_evidence(root, source, item):
    if not text_present(item.get("locator")):
        raise ValueError("a specific locator is required")
    path = material_path(root, source["file"])
    is_pdf = path.suffix.lower() == ".pdf"
    page = item.get("page")
    if is_pdf and (type(page) is not int or page < 1):
        raise ValueError("PDF evidence requires a positive physical page number")

    mode = item.get("mode", "text")
    if mode == "visual":
        if not text_present(item.get("observation")):
            raise ValueError("visual evidence requires an observation from the original")
        return "visual_locator"

    quote = item.get("quote")
    if mode != "text" or not text_present(quote):
        raise ValueError("text evidence requires an original quote")
    state = "text_match"
    if is_pdf and source.get("page_text"):
        pages = read_text(material_path(root, source["page_text"])).removesuffix("\f").split("\f")
        if page > len(pages):
            raise ValueError("PDF page exceeds the supplied page transcript")
        text = pages[page - 1]
        state = "page_text_match"
    elif is_pdf:
        text = pdf_page(path, page)
    else:
        text = read_text(path)

    if "lines" in item:
        first, last = item["lines"]
        lines = text.splitlines()
        if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(lines):
            raise ValueError("line range is outside the source excerpt")
        text = "\n".join(lines[first - 1:last])
    if not contains_quote(text, quote):
        raise ValueError("quote was not found at the stated locator")
    return state


def literal(value):
    if type(value) not in (str, int, float, bool):
        raise ValueError(f"expected a text, numeric or boolean RDF value, got {value!r}")
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def graph(name, triples):
    lines = "\n".join(f"  {subject} {predicate} {object_} ." for subject, predicate, object_ in triples)
    return f"<{name}> {{\n{lines}\n}}"


def render(uri, claim, proof, created):
    nano = f"<{uri}>"
    assertion, provenance, info = (f"{uri}#{part}" for part in ("assertion", "provenance", "pubinfo"))
    statement = f"<{uri}#statement>"
    entity = f"<{uri}#subject>"
    head_triples = [
        (nano, "a", "np:Nanopublication"),
        (nano, "np:hasAssertion", f"<{assertion}>"),
        (nano, "np:hasProvenance", f"<{provenance}>"),
        (nano, "np:hasPublicationInfo", f"<{info}>"),
    ]
    assertion_triples = [
        (statement, "a", "rdf:Statement"),
        (statement, "rdf:subject", entity),
        (entity, "rdfs:label", literal(claim["subject"])),
        (statement, "rdf:predicate", "npt:" + claim["relation"]),
        (statement, "rdf:object", literal(claim["object"])),
        (statement, "dct:description", literal(claim["assertion"])),
        (statement, "npt:polarity", literal(claim.get("polarity", "affirmed"))),
    ]
    if claim.get("unit"):
        assertion_triples.append((statement, "npt:unit", literal(claim["unit"])))
    for number, (label, value) in enumerate(sorted(claim.get("qualifiers", {}).items()), 1):
        node = f"<{uri}#qualifier{number}>"
        assertion_triples.extend([
            (statement, "npt:qualifier", node),
            (node, "rdfs:label", literal(label)),
            (node, "rdf:value", literal(value)),
        ])

    prov_triples = [
        (f"<{assertion}>", "npt:assessment", literal(claim["assessment"])),
        (f"<{assertion}>", "npt:confidenceBasis", literal(claim["confidence_basis"])),
    ]
    source_nodes = {}
    for number, (role, item, source) in enumerate(proof, 1):
        piece = f"<{uri}#evidence{number}>"
        if source["id"] not in source_nodes:
            node = f"<{uri}#source{len(source_nodes) + 1}>"
            source_nodes[source["id"]] = node
            for key, predicate in (
                ("id", "npt:sourceId"), ("file", "npt:sourceFile"), ("title", "dct:title"),
                ("year", "npt:sourceYear"), ("version", "npt:sourceVersion"),
                ("doi", "npt:doi"), ("url", "npt:sourceUrl"), ("identifier", "dct:identifier"),
            ):
                if source.get(key) is not None:
                    prov_triples.append((node, predicate, literal(source[key])))
            prov_triples.extend((node, "dct:creator", literal(author)) for author in source.get("authors") or [])
        prov_triples.extend([
            (f"<{assertion}>", "prov:wasDerivedFrom", piece),
            (piece, "prov:wasDerivedFrom", source_nodes[source["id"]]),
            (piece, "dct:identifier", literal(item["id"])),
            (piece, "npt:evidenceRole", literal(role)),
            (piece, "npt:verification", literal(item["verification"])),
            (piece, "dct:description", literal(item["locator"])),
        ])
        for key, predicate in (("quote", "npt:quote"), ("observation", "npt:observation"), ("page", "npt:page")):
            if item.get(key) is not None:
                prov_triples.append((piece, predicate, literal(item[key])))
        if "lines" in item:
            first, last = item["lines"]
            prov_triples.extend([(piece, "npt:firstLine", literal(first)), (piece, "npt:lastLine", literal(last))])

    return "\n\n".join([
        graph(f"{uri}#head", head_triples),
        graph(assertion, assertion_triples),
        graph(provenance, prov_triples),
        graph(info, [
            (nano, "dct:creator", literal("Evidence-linked Nanopublications Skill")),
            (nano, "dct:created", literal(created) + "^^xsd:dateTime"),
        ]),
    ])


def assemble(document, materials):
    scope = [document["case_id"], document["input_id"]]
    sources = entities(document["sources"], "source")
    evidence = entities(document["evidence"], "evidence")
    claims = entities(document["result"]["claims"], "claim")
    gaps = document.setdefault("uncertainty", [])
    document.setdefault("changes", [])

    for item in evidence.values():
        source = sources[item["source_id"]]
        try:
            item["verification"] = verify_evidence(materials, source, item)
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            item["verification"] = "unverified"
            detail = exc.stderr.decode("utf-8", errors="replace").strip() if isinstance(exc, subprocess.CalledProcessError) else str(exc)
            gaps.append({"scope": item["id"], "reason": "unverified_evidence", "detail": detail})

    exported = {}
    missing_claim = False
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for claim in claims.values():
        assessment = claim["assessment"]
        polarity = claim.get("polarity", "affirmed")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", claim["relation"]):
            raise ValueError(f"{claim['id']}: relation must be a lowercase identifier")
        if assessment not in {"direct", "inferred", "unresolved", "conflict"} or polarity not in {"affirmed", "negated"}:
            raise ValueError(f"{claim['id']}: invalid assessment or polarity")
        if not all(text_present(claim.get(key)) for key in ("subject", "assertion", "confidence_basis")):
            raise ValueError(f"{claim['id']}: subject, assertion and confidence_basis are required")
        proof = []
        valid_support = False
        missing_support = []
        contradiction = False
        for link in claim["evidence_links"]:
            item, role = evidence[link["id"]], link["role"]
            if role not in {"support", "context", "contradicts"}:
                raise ValueError(f"{claim['id']}: unsupported evidence role {role!r}")
            contradiction |= role == "contradicts"
            if item["verification"] == "unverified":
                if role == "support":
                    missing_support.append(item["id"])
            else:
                valid_support |= role == "support"
                proof.append((role, item, sources[item["source_id"]]))

        claim["nanopub_uri"] = claim["artifact"] = None
        if assessment in {"unresolved", "conflict"} or contradiction or missing_support or not valid_support:
            missing_claim = True
            reason = "conflict" if contradiction or assessment == "conflict" else "insufficient_evidence"
            detail = claim["confidence_basis"]
            if missing_support:
                detail = "Unverified supporting evidence: " + ", ".join(missing_support)
            elif not valid_support and assessment not in {"unresolved", "conflict"} and not contradiction:
                detail = "No verified supporting evidence."
            claim["export_status"] = reason
            gaps.append({"scope": claim["id"], "reason": reason, "detail": detail})
            continue
        claim["export_status"] = "exported"
        claim_payload = {key: value for key, value in claim.items() if key not in {"id", "nanopub_uri", "artifact"}}
        signature = json.dumps([scope, claim_payload, proof], sort_keys=True, ensure_ascii=False)
        uri = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, signature)}"
        exported[uri] = render(uri, claim, proof, created)
        claim["nanopub_uri"], claim["artifact"] = uri, "nanopublications.trig"

    if missing_claim and document["status"] == "success":
        document["status"] = "partial" if exported else "unavailable"
    document["result"]["exported_count"] = len(exported)
    return PREFIXES + "\n" + "\n\n".join(exported.values()) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--materials", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        document = json.loads(read_text(args.draft))
        trig = assemble(document, args.materials.resolve())
        args.output.mkdir(parents=True, exist_ok=True)
        (args.output / "nanopublications.trig").write_text(trig, encoding="utf-8")
        (args.output / "result.json").write_text(json.dumps(document, ensure_ascii=False, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps({"status": document["status"], "exported_count": document["result"]["exported_count"]}))


if __name__ == "__main__":
    main()
