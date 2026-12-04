"""Compile a LaTeX project under an explicit engine and report final log findings."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path


FINDINGS = [
    ("missing_dependency", r"File .+ not found|I can't find file|I couldn't open (?:database|style) file|font .+ cannot be found|cannot find font|fontspec error"),
    ("engine_incompatible", r"requires (?:either )?(?:XeTeX|XeLaTeX|LuaTeX|LuaLaTeX)|requires you to use .*?(?:xelatex|lualatex)"),
    ("undefined_command", r"Undefined control sequence"),
    ("syntax", r"Runaway argument|Missing \$ inserted|Extra [},]|File ended while scanning|Emergency stop|Fatal error|LaTeX Error:|TeX capacity exceeded"),
    ("unresolved_citation", r"Citation .+ undefined|undefined citations|Please \(re\)run Biber|didn.t find a database entry"),
    ("unresolved_reference", r"Reference .+ undefined|undefined references"),
    ("duplicate_label", r"Label .+ multiply defined|multiply[- ]defined labels"),
    ("rerun_required", r"Rerun to get (?:cross-references|outlines)|Label\(s\) may have changed"),
    ("missing_glyph", r"Missing character:|missing glyph"),
    ("layout_overflow", r"Overfull \\[hv]box"),
]
FINDINGS = [(kind, re.compile(pattern, re.I)) for kind, pattern in FINDINGS]
LOCATION = re.compile(r"(?P<file>[^\s()]+\.(?:tex|sty|cls|bbl)):(?P<line>\d+):", re.I)
TECTONIC_LOCATION = re.compile(r"^error:\s+(?P<file>.+?):(?P<line>\d+):", re.I)
SOURCE_LINE = re.compile(r"(?:input line\s+|^\s*l\.)(\d+)", re.I)
BLOCKING = {"missing_dependency", "engine_incompatible", "undefined_command", "syntax"}


def read_text(path):
    return path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""


def findings(contents, evidence):
    result = []
    seen = set()
    lines = contents.splitlines()
    for index, line in enumerate(lines):
        # pdfTeX/XeTeX can wrap warnings and put a source line on a following line.
        context = line
        if re.search(r"(?:Citation|Reference|No file|Font|Overfull)", line, re.I):
            if index + 1 < len(lines) and lines[index + 1].startswith((" ", "(")):
                context += " " + lines[index + 1].strip()
        kind = next((key for key, pattern in FINDINGS if pattern.search(context)), None)
        if not kind:
            continue
        location = TECTONIC_LOCATION.match(line) or LOCATION.search(line)
        number = SOURCE_LINE.search(context)
        if not number and kind in BLOCKING:
            number = next((m for s in lines[index + 1:index + 6] if (m := SOURCE_LINE.match(s))), None)
        source = {}
        if location:
            source = {"file": location["file"], "line": int(location["line"])}
        elif number:
            source = {"line": int(number[1])}
        message = context.strip()
        key = (kind, message, tuple(source.items()))
        if key not in seen:
            seen.add(key)
            result.append({"kind": kind, "message": message, "source": source,
                           "evidence": {"file": evidence, "line": index + 1}})
    return result


def build(entry, args, out):
    engine = args.engine
    executable = "tectonic" if engine == "tectonic" else "latexmk"
    command = ["tectonic", "-X", "compile", "--untrusted", "--keep-logs", "--keep-intermediates"]
    if engine == "tectonic":
        if args.only_cached:
            command.append("--only-cached")
        if args.bundle:
            command += ["--bundle", str(args.bundle)]
        command += ["--outdir", str(out), "--", entry.name]
    else:
        mode = {"pdflatex": "-pdf", "xelatex": "-xelatex", "lualatex": "-lualatex"}[engine]
        command = ["latexmk", "-norc", mode, "-no-shell-escape", "-interaction=nonstopmode",
                   "-halt-on-error", "-file-line-error", "-recorder",
                   f"-outdir={out}", "./" + entry.name]

    report = {"entry": entry.name, "engine": engine, "command": command, "cwd": str(entry.parent),
              "status": "failed", "exit_code": None, "pdf": None, "findings": []}
    missing = [tool for tool in {executable, engine} if not shutil.which(tool)]
    if missing:
        report.update(status="unavailable", reason="Executable unavailable: " + ", ".join(sorted(missing)))
        return report
    versions = {}
    for tool in sorted({executable, engine}):
        version = subprocess.run([tool, "--version"], capture_output=True, text=True,
                                 encoding="utf-8", errors="replace", timeout=10)
        versions[tool] = next((s.strip() for s in version.stdout.splitlines() if s.strip()), None)
    report["versions"] = versions
    settings = {"cwd": entry.parent, "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
                "timeout": args.timeout}
    try:
        process = subprocess.run(command, **settings)
        console = process.stdout
        report["exit_code"] = process.returncode
    except subprocess.TimeoutExpired as exc:
        console = exc.stdout or b""
        report["reason"] = f"Compilation exceeded {args.timeout} seconds"
    except OSError as exc:
        console = str(exc).encode("utf-8")
        report["reason"] = str(exc)
    (out / "console.log").write_bytes(console)
    log = out / (entry.stem + ".log")
    pdf = out / (entry.stem + ".pdf")
    console_text = console.decode("utf-8", errors="replace")
    tex_log = read_text(log)
    report["rounds_observed"] = [s.strip() for s in console_text.splitlines()
                                 if re.search(r"Run number \d+ of rule|Running TeX|Rerunning TeX|Running (?:BibTeX|Biber|xdvipdfmx)", s, re.I)]
    report["logs"] = ["console.log"]
    report["findings"] = findings(tex_log, log.name)
    for blg in sorted(out.glob("*.blg")):
        report["logs"].append(blg.name)
        report["findings"].extend(findings(read_text(blg), blg.name))
    if log.is_file():
        report["logs"].append(log.name)
    if report["exit_code"] != 0 or not tex_log:
        report["findings"].extend(findings(console_text, "console.log"))
        # Put actionable compiler errors with a file and line ahead of first-pass warnings.
        report["findings"].sort(key=lambda item: (
            item["kind"] not in BLOCKING, "file" not in item["source"]
        ))
    if report["exit_code"] == 0 and pdf.is_file() and pdf.stat().st_size > 5:
        data = pdf.read_bytes()
        if data.startswith(b"%PDF-"):
            report["pdf"] = {"path": pdf.name, "sha256": hashlib.sha256(data).hexdigest()}
    if report["pdf"]:
        report["status"] = "compiled_with_findings" if report["findings"] or not tex_log else "compiled"
        if not tex_log:
            report["reason"] = "The TeX log is absent. Diagnostics are incomplete."
    elif "reason" not in report:
        report["reason"] = "Compiler exited unsuccessfully or did not produce a fresh PDF."
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entry", type=Path)
    parser.add_argument("--engine", required=True, choices=("pdflatex", "xelatex", "lualatex", "tectonic"))
    parser.add_argument("--out", required=True, type=Path, help="A fresh directory for this build")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--only-cached", action="store_true", help="Tectonic local cache only")
    parser.add_argument("--bundle", help="Tectonic bundle path or URL")
    args = parser.parse_args()
    entry = args.entry.resolve()
    if entry.suffix.lower() != ".tex" or not entry.is_file():
        parser.error("entry must be an existing .tex file")
    if args.timeout <= 0 or (args.engine != "tectonic" and (args.bundle or args.only_cached)):
        parser.error("use a positive timeout and use --bundle/--only-cached with Tectonic only")
    if args.bundle and Path(args.bundle).exists():
        args.bundle = str(Path(args.bundle).resolve())
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        parser.error("--out must be empty for a clean build")
    try:
        report = build(entry, args, out)
    except (OSError, subprocess.TimeoutExpired) as exc:
        report = {"entry": entry.name, "engine": args.engine, "status": "failed", "reason": str(exc)}
    payload = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    (out / "build.json").write_text(payload, encoding="utf-8")
    print(payload, end="")
    return 0 if report["status"] in {"compiled", "compiled_with_findings"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
