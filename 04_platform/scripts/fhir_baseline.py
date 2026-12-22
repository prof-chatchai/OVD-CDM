"""E1c baseline: the E1 faults carried into plain FHIR R4 bundles and checked with the HL7 validator (no OVD-CDM profile).

Shows which constraints OVD-CDM adds to base FHIR R4; most could also be written as a FHIR profile.
Needs FHIR_VALIDATOR_JAR and JAVA as in fhir_validate.py. Writes results/fhir_baseline.json.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ffrdi.dataset import SyntheticCaseGenerator  # noqa: E402
from ffrdi.interop.fhir import _component, to_bundle  # noqa: E402

IG = ROOT.parent / "03_standard" / "fhir"
N = 20


def res(b: dict, kind: str) -> dict:
    return next(e["resource"] for e in b["entry"] if e["resource"]["resourceType"] == kind)


def comp(b: dict, key: str) -> dict:
    return next(c for c in res(b, "Observation")["component"] if c["code"]["coding"][0]["code"] == key)


def put(b: dict, key: str, new: dict) -> None:
    obs = res(b, "Observation")
    obs["component"] = [c for c in obs["component"] if c["code"]["coding"][0]["code"] != key] + [new]


def variants(rec: dict) -> dict[str, dict]:
    out = {"clean": to_bundle(rec)}
    def new() -> dict:
        return copy.deepcopy(out["clean"])
    b = new(); res(b, "Patient")["identifier"] = [{"system": "urn:example:hn", "value": "HN0012345"}]; out["identifier_field"] = b
    b = new(); res(b, "Patient")["extension"][0]["valueInteger"] = 130; out["age_out_of_range"] = b
    b = new(); put(b, "bedside_exam.head_impulse", _component("bedside_exam", "head_impulse", "positive")); out["invalid_code"] = b
    b = new(); res(b, "Provenance").pop("extension"); out["missing_synthetic_flag"] = b
    b = new(); res(b, "Observation")["note"] = [{"text": "patient says room spins"}]; out["free_text"] = b
    b = new(); put(b, "bedside_exam.gait_grade", _component("bedside_exam", "gait_grade", -1)); out["gait_grade_type_or_range"] = b
    b = new()
    put(b, "timing.pattern", _component("timing", "pattern", "continuous"))
    put(b, "timing.episode_duration", _component("timing", "episode_duration", "lt_1min")); out["contradictory_timing"] = b
    b = new(); obs = res(b, "Observation")
    obs["component"] = [c for c in obs["component"] if not c["code"]["coding"][0]["code"].startswith("bedside_exam.")]
    out["targeted_exam_absent"] = b
    return out


def main() -> int:
    recs = SyntheticCaseGenerator(seed=2026).generate(N)
    java = os.environ.get("JAVA") or "java"
    jar = os.environ["FHIR_VALIDATOR_JAR"]
    errs: dict[str, set] = {}
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for i, r in enumerate(recs):
            for k, b in variants(r).items():
                p = Path(tmp) / f"{k}__{i:02d}.json"
                p.write_text(json.dumps(b), encoding="utf-8")
                files.append(str(p))
        out = Path(tmp) / "outcome.json"
        log = subprocess.run([java, "-jar", jar, *files, "-version", "4.0.1", "-ig", str(IG), "-tx", "n/a", "-output", str(out)],
                             capture_output=True, text=True, encoding="utf-8", errors="replace")
        o = json.loads(out.read_text(encoding="utf-8"))
    tot, texts = Counter(), {}
    for e in o["entry"]:
        r = e["resource"]
        src = next(x["valueString"] for x in r["extension"] if "file" in x["url"])
        k, i = Path(src).stem.split("__")
        tot[k] += 1
        bad = {x["details"]["text"][:110] for x in r.get("issue", []) if x["severity"] in ("error", "fatal")}
        if bad:
            errs.setdefault(k, set()).add(i)
            texts.setdefault(k, sorted(bad)[0])
    summary = {"validator": next((l.strip() for l in log.stdout.splitlines() if "FHIR Validation tool" in l), ""), "records": N,
               "terminology_server": "off", "rejected": {k: [len(errs.get(k, ())), tot[k]] for k in tot}, "example_error": texts}
    (ROOT / "results" / "fhir_baseline.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
