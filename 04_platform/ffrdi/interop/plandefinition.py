"""Export the Triage-TiTrATE rule set as a FHIR R4 PlanDefinition (eca-rule), following the structure
of the HL7 CPG-on-FHIR IG (STU2, 2.0.0). Conditions are human-readable (`text/plain`) in v0.1;
authoring them as CQL (Using CQL with FHIR IG) needs the SNOMED/LOINC binding first (HITL2).
"""
from __future__ import annotations

from .. import __version__
from .conformance import HOST_EVALUATED, LIB_URL, narrative
from ..triage.catalog import GRACE3_ADVICE, RED_FLAGS, TARGETED_EXAM

CANON = "https://github.com/prof-chatchai/OVD-CDM"

RULE_CONDITIONS = {
    "RF_FOCAL_NEURO": "any of diplopia, dysarthria, dysphagia, limb weakness/numbness, facial weakness, limb ataxia, focal deficit = true",
    "RF_SEVERE_HEADACHE": "severe_sudden_headache = true",
    "RF_CARDIO": "syncope or chest_pain_palpitations or ecg_abnormal = true",
    "RF_VITALS": "SBP < 90 or SBP >= 220 or HR < 40 or HR > 130 or SpO2 < 92",
    "RF_GAIT_SEVERE": "gait_grade = 3",
    "RF_HINTS_CENTRAL": "syndrome = S_AVS and (head impulse normal with nystagmus, or direction-changing/vertical nystagmus, or skew present, or new hearing loss on finger rub)",
    "RF_AVS_INCOMPLETE_EXAM": "syndrome = S_AVS and any HINTS-plus component not done",
    "RF_AVS_NO_NYSTAGMUS_GAIT": "syndrome = S_AVS and nystagmus absent and gait_grade >= 2 (or not done)",
    "RF_TIA_CONCERN": "syndrome = S_EVS and vascular risk (age >= 60 with risk factor, or AF, or prior stroke/TIA)",
    "RF_ATYPICAL_POSITIONAL": "syndrome = T_EVS and Dix-Hallpike or supine roll = positive_atypical",
    "RF_DISSECTION_CONCERN": "syndrome = T_AVS and recent head trauma and neck pain",
    "RF_AVS_HOME": "mode = patient and syndrome in (S_AVS, T_AVS)",
    "ML_CENTRAL_NOT_EXCLUDED": "selective gate: p_dangerous >= tau; escalation level per ADR-004 (never lowers)",
}


def triage_plandefinition(status: str = "draft") -> dict:
    actions = []
    for code, (en, th) in RED_FLAGS.items():
        actions.append({
            "id": code, "title": en, "description": th,
            "code": [{"coding": [{"system": f"{CANON}/CodeSystem/ovd-reason", "code": code}]}],
            "condition": [{"kind": "applicability", "expression": (
                {"language": "text/plain", "expression": RULE_CONDITIONS.get(code, en)} if code in HOST_EVALUATED else
                {"language": "text/cql-identifier", "expression": code, "description": RULE_CONDITIONS.get(code, en)})}],
            "priority": "stat",
            "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/action-type", "code": "create"}]},
            "dynamicValue": [{"path": "prediction.qualitativeRisk",
                              "expression": {"language": "text/plain", "expression": "URGENT"}}],
        })
    for syn, exams in TARGETED_EXAM.items():
        actions.append({
            "id": f"TARGETED_EXAM_{syn}", "title": f"Targeted exam for {syn}",
            "description": "; ".join(exams),
            "documentation": [{"type": "documentation", "display": a} for a in GRACE3_ADVICE[syn]],
            "condition": [{"kind": "applicability",
                           "expression": {"language": "text/cql-expression", "expression": f"\"Syndrome\" = '{syn}'"}}],
            "priority": "routine",
        })
    return {
        "resourceType": "PlanDefinition", "id": "triage-titrate",
        "url": f"{CANON}/PlanDefinition/triage-titrate", "version": __version__,
        "name": "TriageTiTrATE", "title": "Triage-TiTrATE rule set for adult acute dizziness (DRAFT)",
        "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/plan-definition-type", "code": "eca-rule"}]},
        "status": status, "experimental": True,
        "description": "Red flags -> TiTrATE syndrome -> GRACE-3 targeted exam -> disposition. Decision support only; pending clinical sign-off.",
        "relatedArtifact": [
            {"type": "citation", "display": "Edlow JA et al. GRACE-3. Acad Emerg Med 2023", "url": "https://doi.org/10.1111/acem.14728"},
            {"type": "citation", "display": "Newman-Toker DE, Edlow JA. TiTrATE. Neurol Clin 2015", "url": "https://doi.org/10.1016/j.ncl.2015.04.011"},
        ],
        "library": [LIB_URL],
        "action": actions,
        "text": narrative("Triage-TiTrATE rule set (DRAFT): " + str(len(actions)) + " actions — red flags, TiTrATE syndromes and GRACE-3 targeted exams."),
    }
