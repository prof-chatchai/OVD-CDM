# OVD-CDM: Open Vertigo Dataset Common Data Model (v0.1)

An open common data model for adult dizziness that keeps **timing, triggers and the targeted bedside examination** as separate, testable fields, with a conformance-tested reference implementation.

This repository holds the artefacts and scripts behind the manuscript *"OVD-CDM: an open common data model for adult dizziness that records timing, triggers and targeted bedside examination, with a conformance-tested reference implementation"* (in preparation for the Journal of Biomedical Informatics).

> **All records here are synthetic.** No patient data are included. The checks establish technical conformance only; the clinical completeness of the variable set has not been validated.

## Contents

| Path | What it is |
|---|---|
| `03_standard/schema/ovd_case.schema.json` | JSON Schema (2020-12) for one case record, 88 variables |
| `03_standard/data_dictionary.csv` | Data dictionary generated from the schema |
| `03_standard/spec.md`, `datasheet.md` | Specification and datasheet |
| `03_standard/fhir/` | HL7 FHIR R4 CodeSystems, StructureDefinitions, CQL library (`cql/`) and its ELM (`elm/`) |
| `03_standard/mappings/` | FHIR R4 mapping and instrument crosswalk |
| `03_standard/croissant.json` | Croissant metadata for the synthetic sample (`synthetic_sample_50.json`) |
| `04_platform/ffrdi/` | Python subset: domain model, schema validation, seeded synthetic generator, FHIR export, data-quality report |
| `04_platform/scripts/` | Scripts that regenerate every check reported in the paper |
| `04_platform/results/` | Outputs of those scripts as reported in the paper |
| `04_platform/tests/` | pytest suite |

## Reproduce the checks

Python 3.11+.

```bash
cd 04_platform
pip install -e .[test]
pytest -q                               # 10 tests
python scripts/check_records.py         # 1500 synthetic records (seed 2026): 0 schema-invalid; L2 1273, L1 227
python scripts/gen_data_dictionary.py   # 88 variables
python scripts/gen_croissant.py         # Croissant metadata
python scripts/stress_tests.py          # E1 fault injection (6 structural types: 9000/9000 rejected; semantic: 0/1500)
python scripts/representation_tests.py  # plausibility layer, E1b block swaps, E2 30-seed three arms, E2b round trip (~2 min)
python scripts/fhir_baseline.py         # E1c faults in plain FHIR R4 (needs JAVA + FHIR_VALIDATOR_JAR; ~9 min)
                                        # E2 not_done recoded as normal: 24 of 1294 records lose urgency (Wilson 95% CI 1.2-2.7%)
                                        # E2 sensitivity: non-performance rate 0.10 / 0.25 / 0.40 -> 13 / 24 / 33 lowered (1 stroke at 0.40)
```

The CQL and FHIR checks need Java 17+ and two official tools, which are not redistributed here:

- CQL-to-ELM translator, `cql-to-elm-cli` 5.8.0 (cqframework), jars in a folder given by `CQL_LIB`
- HL7 FHIR Validator `validator_cli.jar` (version 7.0.8 used in the paper), given by `FHIR_VALIDATOR_JAR`

```bash
export JAVA=/path/to/java CQL_LIB="/path/to/cql/lib/*" FHIR_VALIDATOR_JAR=/path/to/validator_cli.jar
python scripts/cql_compile.py    # TriageTiTrATE.cql: no errors or warnings, 27 defines
python scripts/fhir_validate.py  # 0 errors, 5 warnings over 2 bundles + PlanDefinition + Library
```

The two example bundles in `04_platform/results/fhir_validation/inputs/` include a triage assessment produced by the wider FF-RDI platform, which is not part of this release; they are shipped as fixed inputs and validated as they are.

## Licence

- Code (`04_platform/`): MIT, see `LICENSE`.
- Data model, schema, data dictionary, FHIR/CQL artefacts, documentation and synthetic sample (`03_standard/`): CC BY 4.0, see `LICENSE-CC-BY-4.0.md`.

## Funding

Fundamental Fund of Naresuan University, fiscal year 2027 (B.E. 2570), NRIIS project 4865430.

## Citation

See `CITATION.cff`. An archived release with a DOI will be added on acceptance.
