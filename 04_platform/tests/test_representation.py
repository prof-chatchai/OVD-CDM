from conftest import base_case
from ffrdi.dataset.plausibility import plausibility
from ffrdi.interop.fhir import DAR, exam_from_bundle, to_bundle


def test_absent_reasons_use_standard_fhir_codes_and_round_trip():
    rec = base_case(bedside_exam__head_impulse="not_done", bedside_exam__skew=None, bedside_exam__gait_grade=2)
    b = to_bundle(rec)
    assert exam_from_bundle(b) == rec["bedside_exam"]
    obs = next(e["resource"] for e in b["entry"] if e["resource"]["resourceType"] == "Observation")
    codes = [c["dataAbsentReason"]["coding"][0] for c in obs["component"] if "dataAbsentReason" in c]
    assert codes == [{"system": DAR, "code": "not-performed"}, {"system": DAR, "code": "unknown"}]


def test_plausibility_flags_contradictions_and_passes_generator_output(records):
    assert not any(plausibility(r) for r in records)
    assert plausibility(base_case(timing__pattern="continuous")) == ["P1"]
    assert plausibility(base_case(triggers__spontaneous=True)) == ["P4"]
    assert plausibility(base_case(outcome={"confirmation": "imaging", "final_diagnosis": "BPPV", "icd10": "I63.9"})) == ["P7", "P9"]
