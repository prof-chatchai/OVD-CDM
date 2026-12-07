/*
  TriageTiTrATE — computable Triage-TiTrATE rules (DRAFT, pending clinical sign-off HITL1).
  Data model: FHIR R4 Bundle from ffrdi.interop.fhir: one Observation "ovd-encounter-findings"
  whose components carry OVD-CDM fields coded in CodeSystem ovd (published in 03_standard/fhir/).
  Terminology: local ovd codes. SNOMED CT / LOINC binding (HITL2) will be added via ConceptMap
  without changing this logic. Mirrors ffrdi/triage/engine.py (Python remains the reference implementation;
  tests/test_cql_parity.py checks that both encode the same rule set).
  STATUS: compiles cleanly (0 errors, 0 warnings) with cqframework cql-to-elm-cli 5.8.0 (--signatures All);
          ELM in ../elm/TriageTiTrATE.json. Re-check with 04_platform/scripts/cql_compile.py. Clinical content still DRAFT.
*/
library TriageTiTrATE version '0.1.0'

using FHIR version '4.0.1'

include FHIRHelpers version '4.0.1' called FHIRHelpers

codesystem "OVD": 'https://github.com/prof-chatchai/OVD-CDM/CodeSystem/ovd'

code "Findings": 'ovd-encounter-findings' from "OVD"

context Patient

define "Findings Observation":
  First([Observation: "Findings"] O where O.status = 'final')

/* ---------- component accessors ---------- */
define function "Comp"(key String):
  First("Findings Observation".component C
        where exists (C.code.coding K where K.system = 'https://github.com/prof-chatchai/OVD-CDM/CodeSystem/ovd' and K.code = key))

define function "Flag"(key String):
  Coalesce(("Comp"(key).value as FHIR.boolean).value, false)

define function "CodeVal"(key String):
  First(("Comp"(key).value as FHIR.CodeableConcept).coding).code.value

define function "Num"(key String):
  ("Comp"(key).value as FHIR.Quantity).value.value

/* ---------- Timing + Triggers -> TiTrATE syndrome ---------- */
define "Pattern": "CodeVal"('timing.pattern')
define "Symptom Days": "Num"('timing.symptom_days')
define "Triggered Acute": "Flag"('triggers.post_exposure')
define "Episodic Trigger":
  "Flag"('triggers.positional_lying_rolling') or "Flag"('triggers.standing_up')
    or "Flag"('triggers.head_movement') or "Flag"('triggers.loud_sound_or_pressure')

define "Syndrome":
  case
    when "Symptom Days" > 90 then 'CHRONIC'
    when "Pattern" = 'continuous' and "Triggered Acute" then 'T_AVS'
    when "Pattern" = 'continuous' then 'S_AVS'
    when "Pattern" = 'episodic' and "Episodic Trigger" then 'T_EVS'
    when "Pattern" = 'episodic' then 'S_EVS'
    else 'UNDETERMINED'
  end

/* ---------- Triage: general red flags ---------- */
define "RF_FOCAL_NEURO":
  "Flag"('associated.diplopia') or "Flag"('associated.dysarthria') or "Flag"('associated.dysphagia')
    or "Flag"('associated.limb_weakness_numbness') or "Flag"('associated.facial_weakness')
    or "Flag"('associated.ataxia_limb') or "Flag"('bedside_exam.focal_neuro_deficit')

define "RF_SEVERE_HEADACHE": "Flag"('associated.severe_sudden_headache')

define "RF_CARDIO": "Flag"('associated.syncope') or "Flag"('associated.chest_pain_palpitations')

define "RF_GAIT_SEVERE": "Num"('bedside_exam.gait_grade') = 3

/* ---------- Targeted exam (GRACE-3) ---------- */
define "Nystagmus": "CodeVal"('bedside_exam.spontaneous_nystagmus')
define "Head Impulse": "CodeVal"('bedside_exam.head_impulse')
define "Skew": "CodeVal"('bedside_exam.skew')
define "Finger Rub": "CodeVal"('bedside_exam.finger_rub_new_loss')

define "HINTS Plus Central":
  "Nystagmus" in { 'direction_changing', 'vertical_or_torsional' }
    or "Skew" = 'present' or "Finger Rub" = 'yes'
    or ("Nystagmus" = 'unidirectional_horizontal' and "Head Impulse" = 'normal')

define "HINTS Plus Incomplete":
  "Nystagmus" is null or "Nystagmus" = 'not_done'
    or ("Nystagmus" = 'unidirectional_horizontal'
        and ("Head Impulse" is null or "Head Impulse" = 'not_done' or "Skew" is null or "Skew" = 'not_done'
             or "Finger Rub" is null or "Finger Rub" = 'not_done'))

define "RF_HINTS_CENTRAL": "Syndrome" = 'S_AVS' and "HINTS Plus Central"

define "RF_AVS_INCOMPLETE_EXAM": "Syndrome" = 'S_AVS' and not "HINTS Plus Central" and "HINTS Plus Incomplete"

define "RF_AVS_NO_NYSTAGMUS_GAIT":
  "Syndrome" = 'S_AVS' and "Nystagmus" = 'absent'
    and ("Num"('bedside_exam.gait_grade') is null or "Num"('bedside_exam.gait_grade') >= 2)

define "RF_ATYPICAL_POSITIONAL":
  "Syndrome" = 'T_EVS'
    and ("CodeVal"('bedside_exam.dix_hallpike') = 'positive_atypical' or "CodeVal"('bedside_exam.supine_roll') = 'positive_atypical')

/* Vascular risk needs Patient age + problem list; evaluated by the host (Python engine) in v0.1. */

define "Any Red Flag":
  "RF_FOCAL_NEURO" or "RF_SEVERE_HEADACHE" or "RF_CARDIO" or "RF_GAIT_SEVERE"
    or "RF_HINTS_CENTRAL" or "RF_AVS_INCOMPLETE_EXAM" or "RF_AVS_NO_NYSTAGMUS_GAIT" or "RF_ATYPICAL_POSITIONAL"

define "Disposition (clinician, rules)":
  if "Any Red Flag" then 'URGENT'
  else if "Syndrome" = 'T_EVS'
    and ("CodeVal"('bedside_exam.dix_hallpike') = 'positive_typical' or "CodeVal"('bedside_exam.supine_roll') = 'positive_typical')
    then 'OBSERVE'
  else 'NON_URGENT'
