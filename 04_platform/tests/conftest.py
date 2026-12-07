import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ffrdi.dataset import SyntheticCaseGenerator  # noqa: E402


@pytest.fixture(scope="session")
def records():
    return SyntheticCaseGenerator(seed=99).generate(300)


def base_case(**over):
    rec = {
        "schema_version": "0.1.0", "case_id": "TEST-0001",
        "provenance": {"source": "ed", "synthetic": True, "consent_basis": "not_applicable_synthetic", "deidentified": True},
        "demographics": {"age_years": 45, "sex": "female"},
        "history": {}, "timing": {"pattern": "episodic", "episode_duration": "lt_1min", "symptom_days": 3},
        "triggers": {"positional_lying_rolling": True, "spontaneous": False}, "associated": {},
    }
    for path, v in over.items():
        node = rec
        keys = path.split("__")
        for k in keys[:-1]:
            node = node.setdefault(k, {})
        node[keys[-1]] = v
    return rec
