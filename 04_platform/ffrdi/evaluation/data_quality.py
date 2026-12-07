"""Dataset quality report aligned to ISO/IEC 5259-2 / ISO/IEC 25012 characteristics and the
IEEE 2801-2022 dataset QMS factors (completeness, validity, consistency, label quality, provenance).
Measures are computed, not asserted; the mapping to standard characteristics is our interpretation.
"""
from __future__ import annotations

from collections import Counter

from ..domain import Case, Syndrome
from ..triage import TriageTiTrATEEngine
from ..dataset.schema import conformance_level, validate

KEY_FIELDS = ["timing.pattern", "timing.episode_duration", "timing.symptom_days", "triggers.spontaneous",
              "bedside_exam.spontaneous_nystagmus", "bedside_exam.head_impulse", "bedside_exam.skew",
              "bedside_exam.gait_grade", "bedside_exam.dix_hallpike", "outcome.final_diagnosis"]


def _completeness(cases: list[Case]) -> dict:
    """ISO/IEC 25012 completeness: share of records where the field is recorded and the test was performed."""
    def present(v) -> bool:
        return v is not None and v != "not_done"
    return {f: round(sum(present(c.get(f)) for c in cases) / len(cases), 3) for f in KEY_FIELDS}


def _titrate_inconsistencies(cases: list[Case]) -> int:
    """ISO/IEC 25012 consistency: a continuous course must never map to an episodic TiTrATE syndrome."""
    eng = TriageTiTrATEEngine()
    episodic = (Syndrome.T_EVS, Syndrome.S_EVS)
    return sum(c.get("timing.pattern") == "continuous" and eng.classify_syndrome(c) in episodic for c in cases)


def quality_report(records: list[dict]) -> dict:
    n = len(records)
    cases = [Case(r) for r in records]
    completeness = _completeness(cases)
    inconsistent = _titrate_inconsistencies(cases)
    confirm = Counter(c.get("outcome.confirmation") for c in cases)
    return {
        "n_records": n,
        "validity_schema_conformant": round(sum(not validate(r) for r in records) / n, 4),        # 5259/25012 accuracy-syntactic
        "completeness_key_fields": completeness,                                                # 25012 completeness
        "consistency_titrate_violations": inconsistent,                                         # 25012 consistency
        "conformance_levels": dict(Counter(conformance_level(r) for r in records)),
        "label_confirmation": dict(confirm),                                                    # IEEE 2801 annotation quality
        "label_balance": dict(Counter(c.label for c in cases)),
        "provenance_synthetic_share": round(sum(c.synthetic for c in cases) / n, 4),            # 25012 traceability
        "standard_mapping_note": "Characteristics mapped to ISO/IEC 25012 / 5259-2 and IEEE 2801-2022 by the authors; not a conformity assessment.",
    }
