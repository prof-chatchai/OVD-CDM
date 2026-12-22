"""HL7 FHIR R4 export (collection Bundle). Codes in the local `ovd` CodeSystem until SNOMED/LOINC
binding is approved (HITL2); ICD-10 is used for the diagnosis.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from ..domain import Case
from .conformance import EXT_AGE, EXT_SYNTH, narrative

OVD_CS = "https://github.com/prof-chatchai/OVD-CDM/CodeSystem/ovd"
ICD10 = "http://hl7.org/fhir/sid/icd-10"
AIAST = {"system": "http://terminology.hl7.org/CodeSystem/v3-ObservationValue", "code": "AIAST",
         "display": "Artificial Intelligence asserted"}
NS = uuid.UUID("6f3c1b0e-4865-4430-9a1d-0b5e7a1c0001")


def _id(case_id: str, kind: str) -> str:
    return str(uuid.uuid5(NS, f"{case_id}/{kind}"))


def _entry(res: dict) -> dict:
    return {"fullUrl": f"urn:uuid:{res['id']}", "resource": res}


def _value(v) -> dict:
    if isinstance(v, bool):
        return {"valueBoolean": v}
    if isinstance(v, (int, float)):
        return {"valueQuantity": {"value": v}}
    return {"valueCodeableConcept": {"coding": [{"system": OVD_CS, "code": str(v)}]}}


DAR = "http://terminology.hl7.org/CodeSystem/data-absent-reason"


def _component(block: str, k: str, v) -> dict:
    """'not_done' and an unrecorded examination use the standard FHIR dataAbsentReason codes, not local values."""
    code = {"code": {"coding": [{"system": OVD_CS, "code": f"{block}.{k}"}]}}
    if v is None or v == "not_done":
        return {**code, "dataAbsentReason": {"coding": [{"system": DAR, "code": "unknown" if v is None else "not-performed"}]}}
    return {**code, **_value(v)}


def _components(record: dict) -> list[dict]:
    return [_component(block, k, v)
            for block in ("timing", "triggers", "associated", "bedside_exam")
            for k, v in (record.get(block) or {}).items() if v is not None or block == "bedside_exam"]


def exam_from_bundle(bundle: dict) -> dict:
    """Read the bedside examination block back from an exported bundle (round-trip check)."""
    obs = next(e["resource"] for e in bundle["entry"] if e["resource"]["resourceType"] == "Observation")
    out = {}
    for c in obs["component"]:
        block, k = c["code"]["coding"][0]["code"].split(".")
        if block != "bedside_exam":
            continue
        if "dataAbsentReason" in c:
            out[k] = "not_done" if c["dataAbsentReason"]["coding"][0]["code"] == "not-performed" else None
        elif "valueQuantity" in c:
            out[k] = c["valueQuantity"]["value"]
        elif "valueBoolean" in c:
            out[k] = c["valueBoolean"]
        else:
            out[k] = c["valueCodeableConcept"]["coding"][0]["code"]
    return out


def _risk(c: Case, assessment: dict, ref: dict) -> dict:
    pred = assessment.get("prediction") or {}
    versions = assessment.get("versions") or {}
    ra = {"resourceType": "RiskAssessment", "id": _id(c.case_id, "risk"), "status": "final",
          # HL7 AI Transparency on FHIR IG (trial use): AI-influenced resources carry AIAST in meta.security
          **({"meta": {"security": [AIAST]}} if pred else {}), **ref,
          "method": {"text": versions.get("model") or f"rules-only ({versions.get('rules', 'triage-titrate')})"},
          "prediction": [{"qualitativeRisk": {"coding": [{"system": OVD_CS, "code": assessment["final_level"]}]},
                          **({"rationale": assessment["clinician_rationale"]} if assessment.get("clinician_rationale") else {})}]}
    if pred:
        ra["prediction"].append({"outcome": {"text": "dangerous central cause"}, "probabilityDecimal": pred["p_dangerous_central"]})
    return ra


def to_bundle(record: dict, assessment: dict | None = None) -> dict:
    """OVD-CDM record (+ optional assessment) -> FHIR R4 collection Bundle (validated with the HL7 validator, 0 errors)."""
    c = Case(record)
    pid, eid = _id(c.case_id, "patient"), _id(c.case_id, "encounter")
    ref = {"subject": {"reference": f"urn:uuid:{pid}"}, "encounter": {"reference": f"urn:uuid:{eid}"}}
    src = c.get("provenance.source")
    comps = _components(record)
    resources = [
        {"resourceType": "Patient", "id": pid, "gender": c.get("demographics.sex", "unknown"),
         "extension": [{"url": EXT_AGE, "valueInteger": c.age}]},
        {"resourceType": "Encounter", "id": eid, "status": "finished",
         "class": {"system": "http://terminology.hl7.org/CodeSystem/v3-ActCode", "code": {"ed": "EMER", "patient_app": "VR"}.get(src, "AMB")},
         "subject": ref["subject"]},
        {"resourceType": "Observation", "id": _id(c.case_id, "findings"), "status": "final",
         "code": {"coding": [{"system": OVD_CS, "code": "ovd-encounter-findings"}]}, **ref, "component": comps},
    ]
    if c.label:
        resources.append({"resourceType": "Condition", "id": _id(c.case_id, "dx"),
                          "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                                    "code": "encounter-diagnosis"}]}],
                          "code": {"coding": [{"system": ICD10, "code": c.get("outcome.icd10")}, {"system": OVD_CS, "code": c.label}]},
                          **ref})
    if assessment:
        resources.append(_risk(c, assessment, ref))
    resources.append({"resourceType": "Provenance", "id": _id(c.case_id, "prov"), "target": [{"reference": f"urn:uuid:{eid}"}],
                      "recorded": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),  # export time, not a clinical date
                      "agent": [{"who": {"display": c.get("provenance.recorder_role", "unknown")}}],
                      "extension": [{"url": EXT_SYNTH, "valueBoolean": c.synthetic}]})
    summary = {"Patient": f"Pseudonymous adult, age {c.age}", "Encounter": f"Dizziness encounter ({src})",
               "Observation": f"{len(comps)} OVD-CDM findings (timing, triggers, symptoms, exam)",
               "Condition": f"Final diagnosis {c.label}", "RiskAssessment": f"Disposition {(assessment or {}).get('final_level')}",
               "Provenance": f"Record provenance; synthetic={c.synthetic}"}
    for r in resources:  # dom-6: human-readable narrative on every resource
        r["text"] = narrative(summary[r["resourceType"]])
    return {"resourceType": "Bundle", "type": "collection", "entry": [_entry(r) for r in resources]}
