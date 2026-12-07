"""Domain entities: Case (OVD-CDM record wrapper), Syndrome, Level, Mode, label set."""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Any, Optional

LABELS: tuple[str, ...] = (
    "BPPV",
    "VESTIBULAR_NEURITIS",
    "MENIERE",
    "VESTIBULAR_MIGRAINE",
    "POSTERIOR_STROKE_TIA",
    "CENTRAL_OTHER",
    "ORTHOSTATIC_CARDIO",
    "FUNCTIONAL_PPPD",
)
DANGEROUS_LABELS = frozenset({"POSTERIOR_STROKE_TIA", "CENTRAL_OTHER"})

# ICD-10 primary code per label. Verify against ICD-10-TM before clinical use (HITL2).
ICD10_BY_LABEL = {
    "BPPV": "H81.1",
    "VESTIBULAR_NEURITIS": "H81.2",
    "MENIERE": "H81.0",
    "VESTIBULAR_MIGRAINE": "G43.8",
    "POSTERIOR_STROKE_TIA": "I63.9",
    "CENTRAL_OTHER": "H81.4",
    "ORTHOSTATIC_CARDIO": "I95.1",
    "FUNCTIONAL_PPPD": "F45.8",
}


class Syndrome(str, Enum):
    """TiTrATE syndromes (four acute + chronic + undetermined)."""

    T_EVS = "T_EVS"  # triggered episodic
    S_EVS = "S_EVS"  # spontaneous episodic
    T_AVS = "T_AVS"  # triggered (post-exposure) acute
    S_AVS = "S_AVS"  # spontaneous acute
    CHRONIC = "CHRONIC"
    UNDETERMINED = "UNDETERMINED"


class Level(IntEnum):
    """Disposition. Ordered so that max() = most urgent (monotone escalation)."""

    OBSERVE = 0
    NON_URGENT = 1
    URGENT = 2


class Mode(str, Enum):
    PATIENT = "patient"
    CLINICIAN = "clinician"


@dataclass(frozen=True)
class Case:
    """Read-only wrapper around one OVD-CDM record (dict)."""

    data: dict = field(repr=False)

    def get(self, path: str, default: Any = None) -> Any:
        node: Any = self.data
        for key in path.split("."):
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return default if node is None else node

    def flag(self, path: str) -> bool:
        """True only if explicitly recorded True (null/absent -> False)."""
        return self.get(path) is True

    def any_flag(self, *paths: str) -> bool:
        return any(self.flag(p) for p in paths)

    @property
    def case_id(self) -> str:
        return self.data.get("case_id", "")

    @property
    def age(self) -> int:
        return int(self.get("demographics.age_years", 0))

    @property
    def synthetic(self) -> bool:
        return bool(self.get("provenance.synthetic", False))

    @property
    def label(self) -> Optional[str]:
        return self.get("outcome.final_diagnosis")

    @property
    def dangerous_central(self) -> Optional[bool]:
        lab = self.label
        return None if lab is None else lab in DANGEROUS_LABELS

    @property
    def vascular_risk(self) -> bool:
        """Age >= 60 with at least one vascular risk factor, or prior stroke/TIA or AF at any age."""
        rf = self.any_flag("history.hypertension", "history.diabetes", "history.dyslipidemia", "history.smoking")
        return self.any_flag("history.prior_stroke_tia", "history.atrial_fibrillation") or (self.age >= 60 and rf)

    def with_changes(self, changes: dict[str, Any]) -> "Case":
        """Return a new Case with dotted-path changes applied (used by counterfactuals)."""
        data = copy.deepcopy(self.data)
        for path, value in changes.items():
            node = data
            keys = path.split(".")
            for key in keys[:-1]:
                node = node.setdefault(key, {})
            node[keys[-1]] = value
        return Case(data)
