"""Generate 03_standard/data_dictionary.csv from the JSON Schema (single source of truth)."""
from __future__ import annotations

import csv
import json
from pathlib import Path

STD = Path(__file__).resolve().parents[2] / "03_standard"
schema = json.loads((STD / "schema" / "ovd_case.schema.json").read_text(encoding="utf-8"))
defs = schema["$defs"]
fhir = {r["ovd_block"]: r for r in csv.DictReader(open(STD / "mappings" / "fhir_r4_mapping.csv", encoding="utf-8"))}


def resolve(spec: dict) -> dict:
    if "$ref" in spec:
        return {**defs[spec["$ref"].split("/")[-1]], **{k: v for k, v in spec.items() if k != "$ref"}}
    return spec


def typ(spec: dict) -> tuple[str, str]:
    spec = resolve(spec)
    if "enum" in spec:
        return "code", "|".join("null" if v is None else str(v) for v in spec["enum"])
    if "const" in spec:
        return "const", str(spec["const"])
    t = spec.get("type")
    t = "|".join(t) if isinstance(t, list) else str(t)
    rng = ""
    if "minimum" in spec or "maximum" in spec:
        rng = f"{spec.get('minimum', '')}..{spec.get('maximum', '')}"
    return t, rng


rows = []
for block, bspec in schema["properties"].items():
    req_top = block in schema["required"]
    if bspec.get("type") == "object" and "properties" in bspec:
        for field, fspec in bspec["properties"].items():
            t, allowed = typ(fspec)
            rows.append({"variable": f"{block}.{field}", "block": block, "type": t, "allowed_values_or_range": allowed,
                         "required": "yes" if field in bspec.get("required", []) else "no",
                         "block_required": "yes" if req_top else "no",
                         "definition": resolve(fspec).get("description", ""),
                         "fhir_target": fhir.get(block, {}).get("fhir_resource", "")})
    else:
        t, allowed = typ(bspec)
        rows.append({"variable": block, "block": "(root)", "type": t, "allowed_values_or_range": allowed,
                     "required": "yes" if req_top else "no", "block_required": "", "definition": bspec.get("description", ""),
                     "fhir_target": ""})

with open(STD / "data_dictionary.csv", "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(f"{len(rows)} variables -> {STD / 'data_dictionary.csv'}")
