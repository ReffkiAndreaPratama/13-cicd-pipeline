"""Local CI pipeline: compile -> test -> package, with a JSON report.

Mirrors the GitHub Actions workflow in .github/workflows/ci.yml so "green
locally" means green in CI. Each step is a function taking the project root
and returning (ok, detail); run_pipeline aggregates them and writes
ci_report.json. Exit code is 0 only when every step passes.

Usage: python ci.py [--root .] [--skip-package]
"""

import argparse
import hashlib
import json
import py_compile
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

SKIP_DIRS = {".git", "__pycache__", "dist", ".venv", "venv", "node_modules"}


def python_files(root: Path):
    out = []
    for path in sorted(root.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        out.append(path)
    return out


def step_compile(root: Path):
    files = python_files(root)
    errors = []
    for path in files:
        try:
            py_compile.compile(str(path), doraise=True)
        except (py_compile.PyCompileError, SyntaxError) as exc:
            errors.append(f"{path.relative_to(root)}: {exc}")
    if errors:
        return False, "; ".join(errors[:5])
    return True, f"{len(files)} file(s) compiled"


def step_tests(root: Path):
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
        cwd=root, capture_output=True, text=True, timeout=600,
    )
    tail = (proc.stderr.strip().splitlines() or [""])[-1]
    if proc.returncode != 0:
        return False, tail or f"exit {proc.returncode}"
    return True, tail


def project_version(root: Path) -> str:
    init = root / "tinystats" / "__init__.py"
    if init.exists():
        match = re.search(r'__version__\s*=\s*"([^"]+)"', init.read_text(encoding="utf-8"))
        if match:
            return match.group(1)
    return "0.0.0"


def step_package(root: Path):
    version = project_version(root)
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    artifact = dist / f"tinystats-{version}.zip"
    with zipfile.ZipFile(artifact, "w", zipfile.ZIP_DEFLATED) as zf:
        pkg = root / "tinystats"
        for path in sorted(pkg.glob("*.py")):
            zf.write(path, f"tinystats/{path.name}")
        for extra in ("pyproject.toml", "README.md"):
            candidate = root / extra
            if candidate.exists():
                zf.write(candidate, extra)
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    (dist / f"tinystats-{version}.zip.sha256").write_text(f"{digest}  {artifact.name}\n", encoding="utf-8")
    return True, f"{artifact.name} sha256={digest[:12]}…"


STEPS = [("compile", step_compile), ("test", step_tests), ("package", step_package)]


def run_pipeline(root: Path, do_package: bool = True, report_path: Path | None = None):
    root = Path(root)
    report = {"root": str(root), "started_at": time.time(), "steps": [], "status": "passed"}
    for name, fn in STEPS:
        if name == "package" and not do_package:
            continue
        started = time.time()
        try:
            ok, detail = fn(root)
        except Exception as exc:  # a step crashing is a failed step, with evidence
            ok, detail = False, f"{type(exc).__name__}: {exc}"
        report["steps"].append({
            "name": name, "status": "passed" if ok else "failed",
            "detail": detail, "seconds": round(time.time() - started, 3),
        })
        if not ok:
            report["status"] = "failed"
    report["finished_at"] = time.time()
    if report_path is not None:
        Path(report_path).write_text(json.dumps(report, indent=2), encoding="utf-8")
    return (0 if report["status"] == "passed" else 1), report


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the local CI pipeline.")
    parser.add_argument("--root", default=".")
    parser.add_argument("--skip-package", action="store_true")
    args = parser.parse_args(argv)

    root = Path(args.root)
    code, report = run_pipeline(root, do_package=not args.skip_package,
                                report_path=root / "ci_report.json")
    for step in report["steps"]:
        print(f"[{step['status']:>6}] {step['name']:<8} {step['detail']} ({step['seconds']}s)")
    print(f"pipeline {report['status'].upper()} — report: ci_report.json")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
