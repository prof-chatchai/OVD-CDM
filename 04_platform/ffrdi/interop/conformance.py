"""FHIR R4 conformance resources for OVD-CDM (generated from the JSON Schema + reason catalog):
2 extension StructureDefinitions and 2 CodeSystems, so the HL7 validator can check our local codes.
Written to 03_standard/fhir/ and passed to the validator with `-ig`."""
from __future__ import annotations

from .. import OVD_SCHEMA_VERSION
from ..dataset.schema import load_schema
from ..domain import LABELS, Level, Syndrome
from ..triage.catalog import RED_FLAGS

BASE = "https://github.com/prof-chatchai/OVD-CDM"
CS_OVD = f"{BASE}/CodeSystem/ovd"
CS_REASON = f"{BASE}/CodeSystem/ovd-reason"
EXT_AGE = f"{BASE}/StructureDefinition/age-at-encounter"
EXT_SYNTH = f"{BASE}/StructureDefinition/synthetic"


def _ext(url: str, name: str, ctx: str, vtype: str, desc: str) -> dict:
    sid = url.rsplit("/", 1)[-1]
    return {
        "resourceType": "StructureDefinition", "id": sid, "url": url, "version": OVD_SCHEMA_VERSION, "name": name,
        "status": "draft", "fhirVersion": "4.0.1", "kind": "complex-type", "abstract": False,
        "description": desc, "context": [{"type": "element", "expression": ctx}],
        "type": "Extension", "baseDefinition": "http://hl7.org/fhir/StructureDefinition/Extension", "derivation": "constraint",
        "differential": {"element": [
            {"id": "Extension", "path": "Extension", "short": name, "definition": desc, "min": 0, "max": "1"},
            {"id": "Extension.extension", "path": "Extension.extension", "max": "0"},
            {"id": "Extension.url", "path": "Extension.url", "fixedUri": url},
            {"id": f"Extension.value[x]", "path": "Extension.value[x]", "min": 1, "type": [{"code": vtype}]},
        ]},
    }


def _codes() -> list[str]:
    s = load_schema()
    codes = {"ovd-encounter-findings"} | set(LABELS) | {l.name for l in Level} | {x.value for x in Syndrome}
    defs = s["$defs"]
    for block, b in s["properties"].items():
        for field, spec in (b.get("properties") or {}).items():
            codes.add(f"{block}.{field}")
            spec = defs.get(spec.get("$ref", "").split("/")[-1], spec) if "$ref" in spec else spec
            codes |= {str(v) for v in spec.get("enum", []) if v is not None}
    return sorted(codes)


def _cs(url: str, name: str, concepts: list[dict], desc: str) -> dict:
    return {"resourceType": "CodeSystem", "id": url.rsplit("/", 1)[-1], "url": url, "version": OVD_SCHEMA_VERSION,
            "name": name, "status": "draft", "content": "complete", "caseSensitive": True, "description": desc,
            "count": len(concepts), "concept": concepts}


def conformance_resources() -> list[dict]:
    return [
        _ext(EXT_AGE, "AgeAtEncounter", "Patient", "integer", "Age in years at the encounter (no birth date stored; capped at 90)."),
        _ext(EXT_SYNTH, "SyntheticRecord", "Provenance", "boolean", "True if the record was produced by a generator, not a real patient."),
        _cs(CS_OVD, "OVDCDM", [{"code": c, "display": c.replace("_", " ").replace(".", " / ")} for c in _codes()],
            "OVD-CDM field names, enumerated values, labels, TiTrATE syndromes and dispositions (local codes pending SNOMED/LOINC binding)."),
        _cs(CS_REASON, "OVDReasonCodes", [{"code": k, "display": v[0][:250], "definition": v[0]} for k, v in RED_FLAGS.items()],
            "Triage-TiTrATE reason codes (red flags and ML escalation)."),
    ]


CQL_PATH = __import__("pathlib").Path(__file__).resolve().parents[3] / "03_standard" / "fhir" / "cql" / "TriageTiTrATE.cql"
ELM_PATH = CQL_PATH.parents[1] / "elm" / "TriageTiTrATE.json"
LIB_URL = f"{BASE}/Library/TriageTiTrATE"
# Reason codes the CQL cannot evaluate alone in v0.1 (need Patient age/problem list, vitals, ECG or ML output) -> host engine.
HOST_EVALUATED = {"RF_VITALS", "RF_TIA_CONCERN", "RF_DISSECTION_CONCERN", "RF_AVS_HOME", "ML_CENTRAL_NOT_EXCLUDED"}


def cql_library() -> dict:
    import base64
    src = CQL_PATH.read_text(encoding="utf-8")
    return {"resourceType": "Library", "id": "TriageTiTrATE", "url": LIB_URL, "version": "0.1.0", "name": "TriageTiTrATE",
            "status": "draft", "experimental": True,
            "type": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/library-type", "code": "logic-library"}]},
            "description": "Triage-TiTrATE rules in CQL (DRAFT clinical content), compiled to ELM with cql-to-elm 5.8.0.",
            "content": [{"contentType": "text/cql", "data": base64.b64encode(src.encode("utf-8")).decode("ascii")}]
            + ([{"contentType": "application/elm+json", "data": base64.b64encode(ELM_PATH.read_bytes()).decode("ascii")}]
               if ELM_PATH.exists() else []),
            "text": narrative("CQL logic library for the Triage-TiTrATE rule set (draft).")}


def narrative(text: str) -> dict:
    from html import escape
    return {"status": "generated", "div": f'<div xmlns="http://www.w3.org/1999/xhtml"><p>{escape(text)}</p></div>'}
