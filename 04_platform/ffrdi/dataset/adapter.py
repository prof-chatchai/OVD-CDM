"""HIS/EHR extract adapter (FR-03, FR-04): mapping-driven CSV -> OVD-CDM, never direct DB coupling.

A site supplies a mapping {ovd.dotted.path: {"column": "<site column>", "map": {site_value: ovd_value}, "type": "bool|int|float|str"}}.
This keeps site-specific schemas (e.g. the MOPH 43-file standard, once its field spec is obtained)
in configuration, not code. Output records are de-identified and validated.
"""
from __future__ import annotations

import csv
from pathlib import Path

from .deid import deidentify
from .schema import validate

TRUE = {"1", "y", "yes", "true", "t", "ใช่", "มี"}
FALSE = {"0", "n", "no", "false", "f", "ไม่ใช่", "ไม่มี"}


def _cast(v: str, typ: str):
    v = (v or "").strip()
    if v == "":
        return None
    if typ == "bool":
        return True if v.lower() in TRUE else False if v.lower() in FALSE else None
    if typ == "int":
        return int(float(v))
    if typ == "float":
        return float(v)
    return v


class CSVAdapter:
    def __init__(self, mapping: dict, salt: str, source: str = "ent_opd", id_column: str = "hn"):
        self.mapping, self.salt, self.source, self.id_column = mapping, salt, source, id_column

    def row_to_record(self, row: dict) -> dict:
        rec: dict = {"schema_version": "0.1.0", "hn": row.get(self.id_column, ""),
                     "provenance": {"source": self.source, "synthetic": False, "consent_basis": "ec_waiver", "deidentified": False},
                     "timing": {"pattern": "unknown"}, "triggers": {}, "associated": {}}
        for path, spec in self.mapping.items():
            val = _cast(row.get(spec["column"], ""), spec.get("type", "str"))
            if val is not None and "map" in spec:
                val = spec["map"].get(str(val), val)
            node = rec
            keys = path.split(".")
            for k in keys[:-1]:
                node = node.setdefault(k, {})
            node[keys[-1]] = val
        out, _ = deidentify(rec, self.salt, source_id_field="hn")
        return out

    def load(self, path: str | Path) -> tuple[list[dict], list[dict]]:
        good, bad = [], []
        with open(path, encoding="utf-8-sig", newline="") as fh:
            for i, row in enumerate(csv.DictReader(fh)):
                rec = self.row_to_record(row)
                errs = validate(rec)
                (bad if errs else good).append({"row": i, "errors": errs} if errs else rec)
        return good, bad
