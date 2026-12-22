"""Experiments added after review of v0.1.2. Synthetic records only.

E1b random donor swaps: one clinical field takes the value of another random record. The swaps are drawn without
    reference to the schema or the plausibility rules, so detection is not guaranteed by construction.
E2b three arms over 30 seeds: not_done kept / recoded as null / recoded as normal, urgency by the reference rules.
E3  round trip of the examination block through FHIR R4, with and without dataAbsentReason; causes of level 1.
Writes results/representation_tests.json. Usage: python scripts/representation_tests.py
"""
from __future__ import annotations

import copy
import json
import random
import statistics as st
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from ffrdi.dataset import SyntheticCaseGenerator, conformance_level, validate  # noqa: E402
from ffrdi.dataset.plausibility import plausibility  # noqa: E402
from ffrdi.domain import Case  # noqa: E402
from ffrdi.interop.fhir import exam_from_bundle, to_bundle  # noqa: E402
from ffrdi.triage import TriageTiTrATEEngine  # noqa: E402
from stress_tests import NORMAL, faults, wilson  # noqa: E402

N, SEEDS, RATES, GAP = 1500, range(2026, 2056), (0.10, 0.25, 0.40), 0.12
SWAP_BLOCKS = ("demographics", "history", "timing", "triggers", "descriptors", "associated", "vitals",
               "bedside_exam", "ancillary_tests", "imaging", "proms", "outcome")


def swaps(recs: list[dict], per_record: int = 4) -> dict:
    rng = random.Random(11)
    n, schema_hit, plaus_hit, by_block, hit_block, rules = 0, 0, 0, Counter(), Counter(), Counter()
    for r in recs:
        for _ in range(per_record):
            while True:
                b = rng.choice(SWAP_BLOCKS)
                f, d = rng.choice(sorted(r[b])), rng.choice(recs)
                if d[b][f] != r[b][f]:
                    break
            x = copy.deepcopy(r)
            x[b][f] = d[b][f]
            n += 1
            by_block[b] += 1
            schema_hit += bool(validate(x))
            new = set(plausibility(x)) - set(plausibility(r))
            plaus_hit += bool(new)
            hit_block[b] += bool(new)
            rules.update(new)
    return {"swaps": n, "schema_rejected": schema_hit, "plausibility_flagged": plaus_hit, "flagged_ci95": wilson(plaus_hit, n),
            "by_block": {b: [hit_block[b], by_block[b]] for b in SWAP_BLOCKS}, "rules_fired": dict(rules)}


def arms(job: tuple) -> dict:
    seed, rate = job
    eng = TriageTiTrATEEngine()
    n = null_changed = lowered = raised = stroke = 0
    for r in SyntheticCaseGenerator(seed=seed, exam_missing_rate=rate).generate(N):
        ex = r["bedside_exam"]
        if "not_done" not in ex.values():
            continue
        n += 1
        base = eng.assess(Case(r)).level
        nul = {**r, "bedside_exam": {k: None if v == "not_done" else v for k, v in ex.items()}}
        nor = {**r, "bedside_exam": {k: NORMAL[k] if v == "not_done" else v for k, v in ex.items()}}
        null_changed += eng.assess(Case(nul)).level != base
        b = eng.assess(Case(nor)).level
        lowered += b < base
        raised += b > base
        stroke += b < base and r["outcome"]["final_diagnosis"] == "POSTERIOR_STROKE_TIA"
    return {"seed": seed, "rate": rate, "n": n, "null_changed": null_changed, "lowered": lowered, "raised": raised, "stroke": stroke}


def targeted(r: dict) -> list[str]:
    """Examinations whose absence keeps a record at level 1 (continuous or positional episodic course)."""
    ex = r["bedside_exam"]
    if r["timing"]["pattern"] == "continuous":
        return ["spontaneous_nystagmus"] if ex["spontaneous_nystagmus"] in (None, "not_done") else ["head_impulse", "skew"]
    return ["dix_hallpike", "supine_roll"]


def round_trip(recs: list[dict]) -> dict:
    rng = random.Random(13)
    exact = plain_exact = 0
    states, cause = Counter(), Counter()
    for r in recs:
        x = copy.deepcopy(r)
        for k, v in x["bedside_exam"].items():  # simulated recording gap, independent of non-performance
            if k in NORMAL and rng.random() < GAP:
                x["bedside_exam"][k] = None
        exam = x["bedside_exam"]
        states.update("not_done" if v == "not_done" else "null" if v is None else "value" for v in exam.values())
        b = to_bundle(x)
        exact += exam_from_bundle(b) == exam
        obs = next(e["resource"] for e in b["entry"] if e["resource"]["resourceType"] == "Observation")
        obs["component"] = [c for c in obs["component"] if "dataAbsentReason" not in c]  # values only: absent items omitted
        got = exam_from_bundle(b)
        plain_exact += {k: got.get(k) for k in exam} == exam
        if conformance_level(x) == "L1":
            miss = {exam[k] for k in targeted(x) if exam[k] in (None, "not_done")}
            cause["not_performed" if miss == {"not_done"} else "not_recorded" if miss == {None} else "both"] += 1
    return {"records": len(recs), "gap_rate": GAP, "exam_states": dict(states), "exact_with_data_absent_reason": exact,
            "exact_values_only": plain_exact, "level1_total": sum(cause.values()), "level1_cause": dict(cause)}


def main() -> int:
    recs = SyntheticCaseGenerator(seed=2026).generate(N)
    rng = random.Random(7)
    contra = sum(bool(plausibility(faults(r, rng)["contradictory_timing_semantic"])) for r in recs)
    clean = Counter(x for r in recs for x in plausibility(r))
    with ProcessPoolExecutor(4) as ex:
        runs = list(ex.map(arms, [(s, q) for q in RATES for s in SEEDS]))
    e2 = {}
    for q in RATES:
        a = [x for x in runs if x["rate"] == q]
        pct = [100 * x["lowered"] / x["n"] for x in a]
        e2[f"{q:.2f}"] = {"seeds": len(a), "records_with_not_done": sum(x["n"] for x in a),
                          "null_changed": sum(x["null_changed"] for x in a), "lowered": sum(x["lowered"] for x in a),
                          "raised": sum(x["raised"] for x in a), "stroke_lowered": sum(x["stroke"] for x in a),
                          "seeds_with_stroke_lowered": sum(x["stroke"] > 0 for x in a),
                          "lowered_pct_mean": round(st.mean(pct), 2), "lowered_pct_sd": round(st.stdev(pct), 2),
                          "lowered_pct_min": round(min(pct), 2), "lowered_pct_max": round(max(pct), 2)}
    out = {"plausibility": {"clean_records": len(recs), "clean_flagged": sum(bool(plausibility(r)) for r in recs), "clean_rules": dict(clean),
                            "contradictory_timing_flagged": contra},
           "donor_swaps": swaps(recs), "three_arms": e2, "round_trip": round_trip(recs), "per_seed": runs}
    (ROOT / "results" / "representation_tests.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "per_seed"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
