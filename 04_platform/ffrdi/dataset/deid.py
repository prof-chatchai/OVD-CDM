"""De-identification on ingest (FR-05, NFR-03, PDPA data minimisation).

Rules: keep only OVD-CDM fields (allow-list from the JSON Schema; anything else — HN, CID, names,
free text, exact dates — is dropped), cap age at 90, replace any source id with a salted SHA-256
pseudonym, and report what was removed. The salt stays at the hospital (never in the dataset).
"""
from __future__ import annotations

import hashlib

from .schema import load_schema


def pseudonym(source_id: str, salt: str) -> str:
    return "P-" + hashlib.sha256(f"{salt}:{source_id}".encode("utf-8")).hexdigest()[:20]


def deidentify(raw: dict, salt: str, source_id_field: str = "hn") -> tuple[dict, list[str]]:
    schema = load_schema()
    props = schema["properties"]
    out, dropped = {}, []
    for k, v in raw.items():
        if k not in props:
            dropped.append(k)
            continue
        sub = props[k].get("properties")
        if sub and isinstance(v, dict):
            keep = {kk: vv for kk, vv in v.items() if kk in sub}
            dropped += [f"{k}.{kk}" for kk in v if kk not in sub]
            out[k] = keep
        else:
            out[k] = v
    if source_id_field in raw:
        out["case_id"] = pseudonym(str(raw[source_id_field]), salt)
    demo = out.get("demographics", {})
    if isinstance(demo.get("age_years"), (int, float)) and demo["age_years"] > 90:
        demo["age_years"] = 90
    out.setdefault("provenance", {})["deidentified"] = True
    return out, sorted(dropped)
