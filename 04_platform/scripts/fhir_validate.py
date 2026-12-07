"""Run the official HL7 FHIR Validator (validator_cli.jar) on the OVD-CDM FHIR artefacts.

Regenerates the conformance resources (03_standard/fhir/), the PlanDefinition and the CQL Library, and validates them
together with the two example bundles in results/fhir_validation/inputs/. The bundles carry a triage assessment produced
by the full FF-RDI platform, which is not part of this repository, so they are shipped as fixed inputs.

Environment: JAVA (default "java" on PATH, JRE 17+), FHIR_VALIDATOR_JAR (default tools/fhir-validator/validator_cli.jar).
Writes: results/fhir_validation/{outcome.json,summary.json,validator.log}.
Usage: python scripts/fhir_validate.py   (exit 1 on any error)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ECO = ROOT.parent
sys.path.insert(0, str(ROOT))

from ffrdi.interop import triage_plandefinition  # noqa: E402
from ffrdi.interop.conformance import conformance_resources, cql_library  # noqa: E402

IG = ECO / "03_standard" / "fhir"
OUT = ROOT / "results" / "fhir_validation"
INP = OUT / "inputs"
FIXED = ["bundle_hybrid_stroke.json", "bundle_rules_only_bppv.json"]


def main() -> int:
    IG.mkdir(parents=True, exist_ok=True)
    for r in conformance_resources():
        (IG / f"{r['resourceType']}-{r['id']}.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    generated = {
        "plandefinition_triage_titrate.json": triage_plandefinition(),
        "library_triage_titrate_cql.json": cql_library(),
    }
    for name, res in generated.items():
        (INP / name).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    files = FIXED + list(generated)
    java = os.environ.get("JAVA") or "java"
    jar = os.environ.get("FHIR_VALIDATOR_JAR", str(ECO / "tools" / "fhir-validator" / "validator_cli.jar"))
    cmd = [java, "-jar", jar, *[str(INP / n) for n in files], "-version", "4.0.1", "-ig", str(IG),
           "-output", str(OUT / "outcome.json")]
    log = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (OUT / "validator.log").write_text(log.stdout + log.stderr, encoding="utf-8")
    o = json.loads((OUT / "outcome.json").read_text(encoding="utf-8"))
    items = o["entry"] if o.get("resourceType") == "Bundle" else [{"resource": o}]
    summary = {"validator": next((l for l in log.stdout.splitlines() if "FHIR Validation tool" in l), ""), "files": {}}
    for e in items:
        r = e["resource"]
        src = next((x.get("valueString") for x in r.get("extension", []) if "file" in x.get("url", "")), "?")
        iss = r.get("issue", [])
        summary["files"][Path(src).name] = {
            "counts": dict(Counter(i["severity"] for i in iss)),
            "errors": [{"where": (i.get("expression") or i.get("location") or [""])[0], "text": i.get("details", {}).get("text", "")}
                       for i in iss if i["severity"] in ("error", "fatal")],
            "warnings": sorted(Counter(i.get("details", {}).get("text", "")[:160] for i in iss if i["severity"] == "warning").items(),
                               key=lambda kv: -kv[1]),
        }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v["counts"] for k, v in summary["files"].items()}, indent=1))
    return 1 if any(v["errors"] for v in summary["files"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
