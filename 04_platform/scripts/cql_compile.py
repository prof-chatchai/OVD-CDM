"""Compile every CQL library to ELM JSON with the official cqframework translator (cql-to-elm-cli 5.8.0, tools/cql/lib)
and fail on any error or warning. Usage: python scripts/cql_compile.py   (exit 1 on problems)"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ECO = Path(__file__).resolve().parents[2]
CQL_DIR = ECO / "03_standard" / "fhir" / "cql"
ELM_DIR = ECO / "03_standard" / "fhir" / "elm"


def compile_all() -> dict:
    java = os.environ.get("JAVA") or "java"  # set JAVA to a JRE 17+ if java is not on PATH
    cp = os.environ.get("CQL_LIB", str(ECO / "tools" / "cql" / "lib" / "*"))  # cql-to-elm-cli 5.8.0 jars
    ELM_DIR.mkdir(parents=True, exist_ok=True)
    report = {}
    for cql in sorted(CQL_DIR.glob("*.cql")):
        r = subprocess.run([str(java), "-cp", cp, "org.cqframework.cql.cql2elm.cli.Main", "--input", str(cql),
                            "--output", str(ELM_DIR), "--format", "JSON", "--signatures", "All"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        out = r.stdout + r.stderr
        msgs = [l.strip() for l in out.splitlines() if l.strip().startswith(("Error", "Warning"))]
        elm = ELM_DIR / f"{cql.stem}.json"
        defs = len(json.loads(elm.read_text(encoding="utf-8"))["library"]["statements"]["def"]) if elm.exists() else 0
        report[cql.name] = {"ok": r.returncode == 0 and "completed successfully" in out and not msgs,
                            "messages": msgs, "defines": defs}
    (ECO / "04_platform" / "results" / "cql_compile.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report


if __name__ == "__main__":
    rep = compile_all()
    print(json.dumps(rep, indent=1))
    sys.exit(0 if all(v["ok"] for v in rep.values()) else 1)
