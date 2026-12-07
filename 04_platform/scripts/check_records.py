"""Generate the synthetic test set used in the paper (seed 2026, 1500 records) and check it against the schema.

Reports schema-invalid records, conformance levels (L1/L2/L3) and completeness of key fields.
Writes results/records_check.json. Usage: python scripts/check_records.py   (exit 1 if any record is invalid)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ffrdi.dataset import SyntheticCaseGenerator, validate  # noqa: E402
from ffrdi.evaluation.data_quality import quality_report  # noqa: E402


def main() -> int:
    test = SyntheticCaseGenerator(seed=2026).generate(1500)
    report = {"n": len(test), "seed": 2026,
              "schema_invalid_records": sum(1 for r in test if validate(r)),
              "data_quality": quality_report(test)}
    (ROOT / "results" / "records_check.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    dq = report["data_quality"]
    print(json.dumps({"n": report["n"], "schema_invalid_records": report["schema_invalid_records"],
                      "conformance_levels": dq.get("conformance_levels")}, indent=1))
    return 1 if report["schema_invalid_records"] else 0


if __name__ == "__main__":
    sys.exit(main())
