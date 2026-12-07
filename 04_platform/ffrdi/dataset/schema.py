"""OVD-CDM schema loading, validation and conformance levels (L1/L2/L3)."""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from ..domain import Case

_DEFAULT = Path(__file__).resolve().parents[3] / "03_standard" / "schema" / "ovd_case.schema.json"


def schema_path() -> Path:
    return Path(os.environ.get("OVD_SCHEMA_PATH", _DEFAULT))


@lru_cache(maxsize=1)
def load_schema() -> dict:
    with open(schema_path(), encoding="utf-8") as fh:
        return json.load(fh)


@lru_cache(maxsize=1)
def _validator() -> Draft202012Validator:
    return Draft202012Validator(load_schema())


def validate(record: dict) -> list[dict]:
    """Return field-level errors ([] = valid)."""
    errors = sorted(_validator().iter_errors(record), key=lambda e: list(e.absolute_path))
    return [{"path": ".".join(str(p) for p in e.absolute_path) or "$", "message": e.message} for e in errors]


def conformance_level(record: dict) -> str:
    """L0 invalid · L1 triage-ready · L2 CDSS-ready · L3 research-grade (see SPEC §7)."""
    if validate(record):
        return "L0"
    case = Case(record)
    if not _targeted_exam_complete(case, record.get("bedside_exam") or {}):
        return "L1"
    if case.label and case.get("outcome.confirmation") in ("imaging", "follow_up", "consensus"):
        return "L3"
    return "L2"


def _targeted_exam_complete(case: Case, exam: dict) -> bool:
    """L2 rule: the targeted exam that the TiTrATE pattern calls for has been performed."""
    def done(k: str) -> bool:
        return exam.get(k) not in (None, "not_done")

    pattern = case.get("timing.pattern")
    if pattern == "continuous":
        no_nystagmus_with_gait = exam.get("spontaneous_nystagmus") == "absent" and exam.get("gait_grade") is not None
        return done("spontaneous_nystagmus") and (no_nystagmus_with_gait or (done("head_impulse") and done("skew")))
    if pattern == "episodic" and case.any_flag("triggers.positional_lying_rolling", "triggers.head_movement"):
        return done("dix_hallpike") or done("supine_roll")
    return bool(exam)
