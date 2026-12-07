import pytest

from conftest import base_case
from ffrdi.dataset import assert_split_integrity, conformance_level, validate


def test_synthetic_records_are_schema_valid(records):
    assert all(validate(r) == [] for r in records)
    assert all(r["provenance"]["synthetic"] for r in records)


def test_schema_rejects_identifier_fields_and_bad_values():
    rec = base_case()
    rec["demographics"]["hn"] = "123456"  # additionalProperties false -> no identifiers
    assert validate(rec)
    assert validate(base_case(demographics__age_years=12))  # adults only


def test_synthetic_cannot_enter_real_world_split(records):
    with pytest.raises(ValueError):
        assert_split_integrity(records[:5], "real_world")
    assert_split_integrity(records[:5], "synthetic_benchmark")


def test_conformance_levels():
    assert conformance_level({"bad": 1}) == "L0"
    assert conformance_level(base_case()) == "L1"
    l2 = base_case(bedside_exam__dix_hallpike="positive_typical")
    assert conformance_level(l2) == "L2"
    l2["outcome"] = {"final_diagnosis": "BPPV", "icd10": "H81.1", "confirmation": "follow_up"}
    assert conformance_level(l2) == "L3"
