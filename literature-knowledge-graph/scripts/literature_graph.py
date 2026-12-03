#!/usr/bin/env python3
"""Check source-specific paragraph evidence and run literature graph queries."""

import argparse
from functools import cache
import json
from pathlib import Path
import re
from xml.etree import ElementTree


EDGE_TERMS = {"source", "relation", "target", "source_id", "basis", "polarity"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def keyed(records, category):
    result = {}
    for record in records:
        key = record.get("id")
        if not isinstance(key, str) or not key.strip() or key in result:
            raise ValueError(f"{category}: missing or duplicate ID {key!r}")
        result[key] = record
    return result


def material_path(root, file):
    path = (root / file).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError(f"material is missing or outside its directory: {file}")
    return path


def json_paragraphs(value, owner=None):
    if isinstance(value, dict):
        owner = value.get("source_id", owner)
        paragraph = next((value[k] for k in ("paragraph_id", "jats_id", "xml_id", "id") if value.get(k) is not None), None)
        text = next((value[k] for k in ("text", "content") if isinstance(value.get(k), str)), None)
        if isinstance(paragraph, (str, int)) and text is not None:
            yield owner, str(paragraph), text
        for child in value.values():
            yield from json_paragraphs(child, owner)
    elif isinstance(value, list):
        for child in value:
            yield from json_paragraphs(child, owner)


@cache
def paragraph_rows(path):
    if path.suffix.lower() == ".xml":
        rows = []
        for element in ElementTree.parse(path).getroot().iter():
            paragraph = element.get("id") or element.get("{http://www.w3.org/XML/1998/namespace}id")
            if element.tag.rsplit("}", 1)[-1] == "p" and paragraph:
                rows.append((None, paragraph, "".join(element.itertext())))
        return rows
    return list(json_paragraphs(read_json(path)))


def source_index(path, owner, tagged_only=False):
    paragraphs = {}
    ambiguous = set()
    for declared_owner, paragraph, text in paragraph_rows(path):
        if (tagged_only or declared_owner is not None) and str(declared_owner) != owner:
            continue
        normalized = " ".join(text.split())
        if paragraph in paragraphs and paragraphs[paragraph] != normalized:
            ambiguous.add(paragraph)
        paragraphs[paragraph] = normalized
    return {key: value for key, value in paragraphs.items() if key not in ambiguous}


def quote_found(paragraph, quote):
    if not isinstance(quote, str) or not quote.strip():
        return False
    needle = " ".join(quote.split())
    left = r"(?<![\d.,+\-−±])" if needle[0].isdigit() else ""
    right = r"(?!\d|[.,]\d)" if needle[-1].isdigit() else ""
    return re.search(left + re.escape(needle) + right, paragraph) is not None


def issue(gaps, scope, reason, detail):
    gaps.append({"scope": scope, "reason": reason, "detail": detail})


def verify_sources(sources, materials, gaps):
    indexes = {}
    seen_files = set()
    seen_dois = set()
    for source_id, source in sources.items():
        try:
            path = material_path(materials, source["file"])
            doi = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", (source.get("doi") or "").strip().casefold())
            if path in seen_files or (doi and doi in seen_dois):
                raise ValueError("this file or DOI already represents a source in the corpus")
            if source.get("paragraph_index"):
                index_path = material_path(materials, source["paragraph_index"])
                index = source_index(index_path, source_id, tagged_only=True)
            else:
                index = source_index(path, source_id)
            if not index:
                raise ValueError("no distinct, addressable paragraphs found for this paper")
            indexes[source_id] = index
            seen_files.add(path)
            if doi:
                seen_dois.add(doi)
            source["paragraph_count"] = len(index)
        except (OSError, ValueError, ElementTree.ParseError) as exc:
            source["paragraph_count"] = 0
            issue(gaps, source_id, "source_unavailable", str(exc))
    return indexes


def verify_evidence(evidence, indexes, gaps):
    for item in evidence.values():
        source_id = item["source_id"]
        paragraph_id = str(item["paragraph_id"])
        paragraph = indexes.get(source_id, {}).get(paragraph_id)
        if paragraph is not None and quote_found(paragraph, item.get("quote")):
            item["verification"] = "matched"
        else:
            item["verification"] = "unverified"
            detail = "source or paragraph ID was not resolved" if paragraph is None else "quote was not found in the stated paragraph"
            issue(gaps, item["id"], "unverified_evidence", f"{source_id}/{paragraph_id}: {detail}")


def verified_papers(record, evidence):
    refs = record.get("evidence_ids", [])
    if not refs or any(ref not in evidence or evidence[ref]["verification"] != "matched" for ref in refs):
        return set()
    return {evidence[ref]["source_id"] for ref in refs}


def review_alignments(records, nodes, evidence, gaps):
    covered = {}
    for record in records.values():
        papers = verified_papers(record, evidence)
        node_ids = record["node_ids"]
        decision = record["decision"]
        reason = record.get("reason", "").strip()
        valid = bool(reason and papers and node_ids and all(key in nodes for key in node_ids))
        if decision == "merged" and valid and len(node_ids) == 1 and len(papers) >= 2:
            node = nodes[node_ids[0]]
            if node.get("scope") in {"concept", "identified"} and set(record["evidence_ids"]) <= set(node["evidence_ids"]):
                covered.setdefault(node_ids[0], set()).update(papers)
                record["verification"] = "matched"
                continue
        if decision == "kept_distinct" and valid and len(set(node_ids)) >= 2:
            record["verification"] = "matched"
            continue
        record["verification"] = "unresolved"
        issue(gaps, record["id"], "unresolved_alignment", reason or "alignment needs distinct candidates and verified evidence")
    return covered


def keep_nodes(nodes, evidence, merges, gaps):
    kept, withheld = {}, []
    for key, node in nodes.items():
        papers = verified_papers(node, evidence)
        if not papers:
            reason = "node lacks verified mention evidence"
        elif len(papers) > 1 and not papers <= merges.get(key, set()):
            reason = "cross-paper node lacks a verified alignment for its sources"
        else:
            node["source_ids"] = sorted(papers)
            kept[key] = node
            continue
        withheld.append({**node, "review_reason": reason})
        issue(gaps, key, "withheld_node", reason)
    return kept, withheld


def keep_edges(edges, nodes, evidence, gaps):
    kept, withheld = [], []
    for edge in edges.values():
        edge.setdefault("basis", "direct")
        edge.setdefault("polarity", "affirmed")
        edge.setdefault("status", "supported")
        study = edge["source_id"]
        papers = verified_papers(edge, evidence)
        endpoints = [nodes.get(edge[side]) for side in ("source", "target")]
        if edge["status"] != "supported" or edge["basis"] not in {"direct", "reported"}:
            reason = edge.get("reason") or "relation is inferred, uncertain, or conflicting"
        elif None in endpoints:
            reason = "at least one endpoint lacks a verified node"
        elif study not in papers:
            reason = "relation evidence is unresolved or omits the specified study"
        elif edge["basis"] == "direct" and (papers != {study} or any(study not in node["source_ids"] for node in endpoints)):
            reason = "direct relation mixes evidence or endpoints from different studies"
        else:
            kept.append(edge)
            continue
        withheld.append({**edge, "review_reason": reason})
        issue(gaps, edge["id"], "withheld_edge", reason)
    return kept, withheld


def match(edge, pattern, bindings):
    current = bindings.copy()
    for field, term in pattern.items():
        if field == "conditions":
            facts = edge.get("conditions", {})
            if any(key not in facts or facts[key] != value for key, value in term.items()):
                return None
            continue
        actual = edge.get(field)
        if isinstance(term, str) and term.startswith("?"):
            if actual is None or (term in current and current[term] != actual):
                return None
            current[term] = actual
        elif term != actual:
            return None
    return current


def join_patterns(patterns, edges):
    matches = [({}, [])]
    for pattern in patterns:
        next_matches = []
        for prior, path in matches:
            for edge in edges:
                bindings = match(edge, pattern, prior)
                if bindings is not None:
                    next_matches.append((bindings, path + [edge]))
        matches = next_matches
    return matches


def run_queries(graph, queries):
    output = []
    nodes = {node["id"]: node for node in graph["nodes"]}
    uncertain_edges = graph.get("withheld_edges", [])
    uncertain_ids = {row["id"] for row in uncertain_edges}
    for query in keyed(queries, "query").values():
        patterns = [{"polarity": "affirmed", **pattern} for pattern in query["patterns"]]
        if not patterns or any(pattern.keys() - EDGE_TERMS - {"conditions"} for pattern in patterns):
            raise ValueError(f"{query['id']}: query needs supported edge filters")
        matches = join_patterns(patterns, graph["edges"])
        edge_ids, node_ids, evidence_ids, papers = set(), set(), set(), set()
        bindings_output = []
        for bindings, path in matches:
            match_ids = [edge["id"] for edge in path]
            bindings_output.append({"bindings": bindings, "edge_ids": match_ids})
            edge_ids.update(match_ids)
            for edge in path:
                node_ids.update((edge["source"], edge["target"]))
                evidence_ids.update(edge["evidence_ids"])
                papers.add(edge["source_id"])
        for key in node_ids:
            evidence_ids.update(nodes[key]["evidence_ids"])
        unresolved = set()
        if uncertain_edges:
            for _, path in join_patterns(patterns, graph["edges"] + uncertain_edges):
                unresolved.update(edge["id"] for edge in path if edge["id"] in uncertain_ids)
        missing = set(query.get("required_source_ids", [])) - papers
        if matches:
            status = "partial" if missing or unresolved else "answered"
        else:
            status = "undetermined" if unresolved or missing else "no_supported_match"
        output.append({
            "id": query["id"], "question": query["question"], "status": status,
            "matches": bindings_output, "matched_source_ids": sorted(papers),
            "missing_source_ids": sorted(missing), "unresolved_edge_ids": sorted(unresolved),
            "subgraph": {"node_ids": sorted(node_ids), "edge_ids": sorted(edge_ids), "evidence_ids": sorted(evidence_ids)},
        })
    return output


def build(document, materials):
    if not {"case_id", "input_id", "status"} <= document.keys():
        raise ValueError("result needs case_id, input_id and status")
    gaps = document.setdefault("uncertainty", [])
    initial_gap_count = len(gaps)
    document.setdefault("changes", [])
    graph = document["result"]
    sources = keyed(document["sources"], "source")
    evidence = keyed(document["evidence"], "evidence")
    nodes = keyed(graph["nodes"], "node")
    edges = keyed(graph["edges"], "edge")
    indexes = verify_sources(sources, materials, gaps)
    verify_evidence(evidence, indexes, gaps)
    merges = review_alignments(keyed(graph.get("alignments", []), "alignment"), nodes, evidence, gaps)
    confirmed_nodes, graph["withheld_nodes"] = keep_nodes(nodes, evidence, merges, gaps)
    graph["nodes"] = list(confirmed_nodes.values())
    graph["edges"], graph["withheld_edges"] = keep_edges(edges, confirmed_nodes, evidence, gaps)
    represented = {edge["source_id"] for edge in graph["edges"]}
    for source_id in sorted(indexes.keys() - represented):
        issue(gaps, source_id, "no_supported_relations", "no confirmed relation from this paper in the extracted graph")
    graph["query_results"] = run_queries(graph, graph.get("queries", []))
    if len(graph["query_results"]) < 3:
        issue(gaps, "queries", "incomplete_queries", "fewer than three queries were executed")
    if document["status"] == "success" and len(gaps) > initial_gap_count:
        document["status"] = "partial" if graph["nodes"] else "unavailable"
    return document


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    build_cmd = commands.add_parser("build")
    build_cmd.add_argument("draft", type=Path)
    build_cmd.add_argument("--materials", required=True, type=Path)
    build_cmd.add_argument("--output", required=True, type=Path)
    query_cmd = commands.add_parser("query")
    query_cmd.add_argument("graph", type=Path)
    query_cmd.add_argument("questions", type=Path)
    query_cmd.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.command == "build":
            output = build(read_json(args.draft), args.materials.resolve())
        else:
            document = read_json(args.graph)
            output = {"case_id": document["case_id"], "input_id": document["input_id"],
                      "query_results": run_queries(document["result"], read_json(args.questions))}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    main()
