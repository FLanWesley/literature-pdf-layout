---
name: latex-writing-and-compilation
description: Write, migrate, or repair editable academic LaTeX projects and verify the compiled PDF, equations, tables, references, and template requirements. Use for TeX build errors, journal templates, bibliography, cross-references, or reproducible manuscript builds.
---

# LaTeX writing and compilation

## 1. Read the case and preserve the baseline

- Read `/input/case.json`, `task.md`, the original `output_contract`, and the actual supplied files. Check `environment/resources.yaml` if present for preinstalled tool paths and versions. Follow the case's requested filenames, language, engine, directory layout, and permitted edits. Outside the evaluator, use the caller's paths.
- Inventory the entry point, included files, figures, class/style/font dependencies, bibliography backend, and build instructions. Inspect engine directives, `\documentclass`, `\input` / `\include`, `.bib` paths, and case-sensitive filenames. A standalone manuscript needs a complete entry point. A requested fragment should remain mergeable and be tested with the supplied template or a clearly labeled minimal wrapper.
- Copy the editable project to `/app/work` and retain the original for comparison. List acceptance checks against the actual request. Record fragile anchors before editing, including equation symbols, table values and units, citations, the exact requested format, and any template-required metadata. Build the original once if it exists and is runnable. Keep the diagnostic report for comparison if it reveals a material defect. When starting from prose, transcribe the available content and save a draft early.

## 2. Work from the defect or requirement to the source

- Prioritize the first actionable source error over downstream messages. Use compiler file and line when available. Read the surrounding source and the include chain if the reported line is where TeX noticed an earlier defect. Classify missing files/fonts, engine mismatch, undefined control sequences, syntax errors, unresolved labels/citations, and overflow. For each fix record the root cause, source locator, changed lines, and the evidence that the symptom cleared.
- Keep the supplied template, required packages, engine and bibliography style. Restore a demonstrably missing dependency or correct its path before modifying manuscript semantics. Check option clashes and load order before adding packages. If the case permits an alternative engine, disclose the substitution and verify layout and fonts under it. If a required class, font, asset, or engine is unavailable, keep an editable result and report the concrete blocker.
- For math, compare signs, variables, indices, grouping, units, alignment, labels and numbering to the supplied source. Attach labels inside the actual numbered environment and confirm rendered callouts. Preserve the meaning when breaking lines. A change to a suspected scientific typo requires supporting evidence or an uncertainty item.
- For tables, reconcile every changed value, decimal, unit, header, column order, and footnote to the source. Use the width of the containing environment and wrap prose columns. Use the template-compatible float or multipage environment if required. Check actual page boundaries and repeated headers. Preserve meaningful precision and row-to-header alignment.
- For citations, reconcile each used key against the actual `.bib` record and use the specified BibTeX/Biber backend and style. Keep author order, year, identifiers and title capitalization. Match labels to their intended objects and avoid duplicate keys. Check both the callouts and bibliography in the final PDF. Report missing evidence instead of inventing a reference, value, or template field.

## 3. Build, confirm convergence, and inspect the artifact

Run from the supplied toolchain when the case specifies one. For standard projects, use the bundled Python 3.9+ helper with the selected engine. The helper resolves paths from the entry file directory. For other project roots or prescribed build steps, run the required steps explicitly from the documented working directory and capture their equivalent evidence. Read custom build scripts/configuration before use. Disable shell escape for supplied TeX and avoid executing unreviewed project build configuration.

```bash
python3 /skills/weekly-skill/scripts/build.py /app/work/project/main.tex \
  --engine pdflatex --out /app/work/build-final
```

`pdflatex`, `xelatex`, and `lualatex` use installed latexmk and the chosen engine. `tectonic` uses the installed executable and its bundle for compatible projects when permitted. See [runner and result interface](references/interface.md) for the invocation example, dependencies, report interpretation and limitations.

1. Work on the highest-impact defect or requirement, then rerun in a fresh build directory. Retain the final log and any before/after build evidence that supports the claimed repair. Check the final TeX log, BibTeX/Biber log if applicable, and actual round sequence. Resolve remaining undefined/duplicate labels, citations, rerun warnings, and missing glyphs, or state the affected locations. A PDF can exist while these issues remain.
2. Open the PDF and inspect pages affected by the requested changes. Use rendered pages for math, tables, figures, margins, author blocks and font issues. Use text extraction for callouts, bibliography and numeric spot checks alongside visual inspection. Confirm all requested figures/tables appear, comparisons against source values agree, and overflow warnings do not conceal clipped content. Document exactly what was inspected and any unverified pages or checks.
3. Keep the final editable tree with referenced assets and dependencies needed to rebuild it. Record the template version or hash, TeX engine/distribution version, relevant package/font versions where observable, backend, command, rounds and working directory. Use `unknown` for unobtainable versions. If reproducibility is requested, build the final sources again in a fresh directory and compare page count, rendered/text content and warnings. A PDF hash identifies the exact retained file and can vary with timestamps or metadata across builds.

## 4. Deliver per case

Put the requested result plus the `.tex` project and actual `.pdf` under `/app/output`, with any necessary `.bib`, local style/class files and figures. Keep command logs and minimal diagnostics when they establish acceptance. Include `result.json` with the exact `case_id` and every original `output_contract` field using the requested types. Use case-specific field names and integrate the following information in the appropriate fields.

- Main result and relative artifact paths, including the entry point or fragment, verified PDF if available, and the build record. Include the requested written deliverable itself or a reference to its exact location as specified by the contract.
- A requirement-to-evidence map. Use task/file and page, section, table cell, line range, or bibliography key on the source side and edited `.tex` lines, final PDF pages, or log lines on the output side. Record immutable source values alongside changed numeric or scientific content where appropriate.
- Change history and impact, including the edits that repaired compilation and preserved the underlying content, along with compiler status and separate content/layout verification status.
- Missing materials, ambiguities, failed checks and requested confirmations with impact and an actionable next step. Distinguish a usable partial result from a build blocked by the environment. List only files that exist. Never claim an observed compile, resolved reference, visually verified layout or supplied fact without evidence.

Before handing back, read `result.json` again against the original contract and check linked files from `/app/output`. Confirm the output sources are the sources used for the final build. Keep local scratch files outside the delivered tree.
