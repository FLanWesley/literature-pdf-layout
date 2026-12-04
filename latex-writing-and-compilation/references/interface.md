# Build and evidence interface

The helper uses Python 3.9+ and its standard library. Use the pinned environment's installed TeX binaries or the equivalent tools from an official TeX Live or MiKTeX distribution. Install latexmk, the requested engine, the template's packages, and BibTeX or Biber as required by the project. The alternative Tectonic path requires Tectonic 0.15+ and its compatible resource bundle. `--only-cached` keeps Tectonic offline if the bundle has already been populated. `--bundle /path/to/bundle` selects a specific local bundle. Use the bundle digest if available. Tectonic does not substitute for projects that require Biber or a specific original engine. Choose the engine explicitly and retain the case's working directory and custom pipeline when prescribed.

## Minimal invocation example

Save this illustrative input as `main.tex`.

```tex
\documentclass{article}
\begin{document}
Equation~\ref{eq:mean} gives the mean.
\begin{equation}
  \bar{x} = \frac{1}{n}\sum_{i=1}^{n} x_i.\label{eq:mean}
\end{equation}
\end{document}
```

```bash
python3 /skills/weekly-skill/scripts/build.py main.tex --engine pdflatex --out build-example
```

Illustrative build report excerpt, with the digest and evidence omitted here for brevity.

```json
{"entry":"main.tex","engine":"pdflatex","status":"compiled","pdf":{"path":"main.pdf"},"findings":[]}
```

`build.json` and the logs are in the selected build directory. Paths in a finding's `evidence` refer to that directory. A source line can be present without a file when TeX omits the file name. Use actual include context to locate it. The script preserves source files and requires a fresh empty output directory. The script returns zero when a fresh PDF was written, including `compiled_with_findings`. Read the report and final logs before accepting any result. `unavailable` means a required executable was absent. `failed` covers unsuccessful execution, timeout, or a missing output PDF. Compiler output is diagnostic evidence and may include cascading symptoms or warnings specific to an earlier pass. Use the final log and PDF to decide what persisted. The parser covers common messages and requires manual inspection for custom classes, package-specific warnings and scientific or layout acceptance.

## Compact case result pattern

This illustrative pattern uses generic keys. Use the actual case contract's names and types verbatim and replace every illustrative locator with an observed one.

```json
{
  "case_id": "illustrative-mean",
  "status": "completed",
  "main_result": {"entry": "project/main.tex", "pdf": "main.pdf", "build_report": "build/build.json"},
  "evidence": [{"requirement": "Preserve the labeled mean formula", "source": "input/main.tex:4-5", "output": "project/main.tex:4-5; main.pdf p. 1", "verification": "Equation (1) is rendered and the prose callout resolves to it."}],
  "changes": [],
  "uncertainty": []
}
```
