"""Two experiments that test the model rather than the generator.

F1 fault injection: corrupt valid synthetic records with six realistic error types and count how many the schema rejects.
F2 not-performed-as-normal: recode every 'not_done' bedside examination to its normal value, as a representation without
   a not-performed code would, rerun the guideline triage rules and count cases whose urgency level falls.

Synthetic records only (seed 2026, 1500 records). Writes results/stress_tests.json.
Usage: python scripts/stress_tests.py
"""
from __future__ import annotations

import copy
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ffrdi.dataset import SyntheticCaseGenerator, validate  # noqa: E402
from ffrdi.domain import Case  # noqa: E402
from ffrdi.triage import TriageTiTrATEEngine  # noqa: E402

NORMAL = {"spontaneous_nystagmus": "absent", "head_impulse": "normal", "skew": "absent",
          "finger_rub_new_loss": "no", "romberg": "normal", "dix_hallpike": "negative", "supine_roll": "negative"}


def faults(rec: dict, rng: random.Random) -> dict[str, dict]:
    out = {}
    r = copy.deepcopy(rec); r["demographics"]["hospital_number"] = "HN0012345"; out["identifier_field"] = r
    r = copy.deepcopy(rec); r["demographics"]["age_years"] = rng.choice([12, 17, 130]); out["age_out_of_range"] = r
    r = copy.deepcopy(rec); r["bedside_exam"]["head_impulse"] = rng.choice(["abnormal", "positive", "N/A"]); out["invalid_code"] = r
    r = copy.deepcopy(rec); r["provenance"].pop("synthetic", None); out["missing_synthetic_flag"] = r
    r = copy.deepcopy(rec); r["timing"]["free_text_note"] = "patient says room spins"; out["free_text"] = r
    r = copy.deepcopy(rec); r["bedside_exam"]["gait_grade"] = rng.choice([-1, 4, "2"]); out["gait_grade_type_or_range"] = r
    # semantic fault the schema is not designed to catch: well-typed but clinically contradictory timing
    r = copy.deepcopy(rec); r["timing"]["pattern"] = "continuous"; r["timing"]["episode_duration"] = "lt_1min"
    out["contradictory_timing_semantic"] = r
    return out


def main() -> int:
    recs = SyntheticCaseGenerator(seed=2026).generate(1500)
    rng = random.Random(7)
    det, tot = Counter(), Counter()
    for rec in recs:
        for kind, bad in faults(rec, rng).items():
            tot[kind] += 1
            det[kind] += bool(validate(bad))
    f1 = {k: {"injected": tot[k], "rejected": det[k]} for k in tot}

    eng = TriageTiTrATEEngine()
    lowered, raised, changed, with_not_done = 0, 0, Counter(), 0
    by_syndrome, by_dx = Counter(), Counter()
    dx_total = Counter(r["outcome"]["final_diagnosis"] for r in recs)
    for rec in recs:
        ex = rec.get("bedside_exam") or {}
        if not any(v == "not_done" for v in ex.values()):
            continue
        with_not_done += 1
        alt = copy.deepcopy(rec)
        for k, v in alt["bedside_exam"].items():
            if v == "not_done" and k in NORMAL:
                alt["bedside_exam"][k] = NORMAL[k]
        a, b = eng.assess(Case(rec)), eng.assess(Case(alt))
        assert not validate(alt), "recoded record must stay schema-valid"
        if b.level < a.level:
            lowered += 1
            by_dx[rec["outcome"]["final_diagnosis"]] += 1
            by_syndrome[str(a.syndrome.value if hasattr(a.syndrome, "value") else a.syndrome)] += 1
            changed[f"{a.level.name}->{b.level.name}"] += 1
        elif b.level > a.level:
            raised += 1
    f2 = {"records": len(recs), "records_with_not_done": with_not_done, "urgency_lowered": lowered,
          "urgency_raised": raised, "transitions": dict(changed), "lowered_by_syndrome": dict(by_syndrome),
          "lowered_by_final_diagnosis": dict(by_dx), "final_diagnosis_totals": dict(dx_total),
          "stroke_urgent_original": sum(1 for r in recs if r["outcome"]["final_diagnosis"] == "POSTERIOR_STROKE_TIA"
                                        and eng.assess(Case(r)).level.name == "URGENT")}
    out = {"seed": 2026, "fault_injection": f1, "not_done_as_normal": f2}
    (ROOT / "results" / "stress_tests.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
