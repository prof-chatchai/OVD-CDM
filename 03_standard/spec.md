# OVD-CDM v0.1.0 — Open Vertigo Dataset Common Data Model

**Status:** DRAFT for clinical + terminology review (HITL1, HITL2). Not yet published.
**Proposed licence:** spec + schema CC BY 4.0; code Apache-2.0; real data under DUA only (HITL4).
**Machine-readable:** [schema/ovd_case.schema.json](schema/ovd_case.schema.json) (JSON Schema 2020-12) · dictionary [data_dictionary.csv](data_dictionary.csv) (generated from the schema by `04_platform/scripts/gen_data_dictionary.py`, so never edit it by hand).

## 1. Purpose
A Thai-and-international open standard for recording one adult dizziness/vertigo encounter so that
(a) hospitals can share de-identified cases, (b) AI models can be trained and benchmarked on the same variables, and (c) the Triage-TiTrATE logic runs on any compliant record.

## 2. Design principles
1. **TiTrATE-native:** timing (`timing.*`) and triggers (`triggers.*`) are mandatory blocks; descriptors (`descriptors.*`: spinning, lightheaded…) are optional and secondary.
2. **Targeted exam explicit:** HINTS components, finger rub, gait grade 0–3, Dix-Hallpike, supine roll are separate fields, each with `not_done`. This lets "test not performed" be told apart from "normal".
3. **Three-valued truth:** `true` / `false` / `null` (not recorded). Models get missing-indicators; nothing is silently imputed as "absent".
4. **Label quality is data:** `outcome.confirmation` and `outcome.adjudicated_by` are part of the record, so a study can restrict to imaging-confirmed or panel-adjudicated labels.
5. **Synthetic by construction:** `provenance.synthetic` is required. The reference code refuses to place synthetic cases in a `real_world` evaluation split.
6. **Privacy by design:** there are no fields for name, HN, CID, address, exact dates or free text. Age is capped at 90, and time is relative (`symptom_days`).
7. **Interoperable:** every block maps to HL7 FHIR R4 (see [mappings/fhir_r4_mapping.csv](mappings/fhir_r4_mapping.csv)); labels map to ICD-10 (Thai ICD-10-TM compatible at 3–4 char level) and Bárány ICVD definitions.

## 3. Blocks

| Block | Required | Content | FHIR R4 |
|---|---|---|---|
| `provenance` | ✔ | source, site, recorder role, synthetic flag, consent basis | Provenance, Encounter.serviceType |
| `demographics` | ✔ | age (18–90), sex | Patient (no identifiers) |
| `history` |  | vascular risk factors, migraine, prior episodes, viral illness, toxin, trauma | Condition (problem-list), Observation (social-history) |
| `timing` | ✔ | onset, episodic/continuous, episode duration class, days, episode count | Observation (component) |
| `triggers` | ✔* | positional, standing, head movement, post-exposure, sound/pressure, spontaneous | Observation (component) |
| `descriptors` |  | spinning / presyncope / unsteady / non-specific | Observation |
| `associated` | ✔* | otologic, neurologic red-flag, cardiac, autonomic, psychological symptoms | Observation (symptom) |
| `vitals` |  | BP, HR, SpO2, temperature, orthostatic drop | Observation (vital-signs) |
| `bedside_exam` |  | HINTS, finger rub, gait grade, Dix-Hallpike, roll test, focal deficit, Romberg | Observation (exam) |
| `ancillary_tests` |  | vHIT gain, caloric paresis, audiometry, VEMP, ECG, glucose | Observation / DiagnosticReport |
| `imaging` |  | CT, MRI-DWI, CTA/MRA results | ImagingStudy + DiagnosticReport |
| `proms` |  | Dizziness Handicap Inventory total + subscales | QuestionnaireResponse |
| `outcome` |  | final diagnosis label, ICD-10, confirmation, adjudicator, follow-up, 30-day stroke | Condition (encounter-diagnosis) |

`✔*` = block required, all fields nullable.

## 4. Diagnosis label set (v0.1, 8 classes)

| Label | Meaning | ICD-10 (verify vs ICD-10-TM) | Dangerous-central? |
|---|---|---|---|
| BPPV | Benign paroxysmal positional vertigo | H81.1 | no |
| VESTIBULAR_NEURITIS | Vestibular neuritis / labyrinthitis | H81.2 (labyrinthitis H83.0) | no |
| MENIERE | Ménière's disease | H81.0 | no |
| VESTIBULAR_MIGRAINE | Vestibular migraine (Bárány/ICHD criteria) | G43.8 — no specific ICD-10 code, verify | no |
| POSTERIOR_STROKE_TIA | Posterior-circulation ischaemic stroke or TIA | I63.x / G45.0 | **yes** |
| CENTRAL_OTHER | Other central cause (central positional, demyelination, posterior-fossa mass, haemorrhage) | H81.4 / per cause | **yes** |
| ORTHOSTATIC_CARDIO | Orthostatic hypotension / cardiovascular presyncope | I95.1 / per cause | no (cardiac red flags handled by triage) |
| FUNCTIONAL_PPPD | Persistent postural-perceptual dizziness / functional | F45.8 (ICD-11 AB32.0) — verify | no |

The binary safety target `dangerous_central = label ∈ {POSTERIOR_STROKE_TIA, CENTRAL_OTHER}` is what the selective gate controls (false-negative rate bound).

## 5. Crosswalk to existing instruments (Activity 1.1)
[mappings/instrument_crosswalk.csv](mappings/instrument_crosswalk.csv) maps OVD-CDM fields to the variable *concepts* of ONE, DizzyReg, DHI and VSS as described in the proposal. Exact source variable names must be filled in from each instrument's own codebook (access-dependent). They are not guessed here.

## 6. Versioning & governance
SemVer: a breaking change bumps MAJOR, an added optional field bumps MINOR, a description fix bumps PATCH. Every released dataset ships `MANIFEST.json` (schema version, record count, SHA-256, synthetic share). The change board is the PI, the clinical lead (ENT), the neurophysiology validator and the data steward.

## 7. Conformance levels
- **L1 Triage-ready:** required blocks valid → the Triage-TiTrATE syndrome + disposition can run.
- **L2 CDSS-ready:** L1 + `bedside_exam` with HINTS fields for AVS cases, or positional tests for t-EVS.
- **L3 Research-grade:** L2 + `outcome.final_diagnosis` with `confirmation ∈ {imaging, follow_up, consensus}`.

`ffrdi.dataset.schema.conformance_level(case)` computes this.
