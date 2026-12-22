"""Atemporal plausibility layer: cross-field contradictions a JSON Schema cannot express.

Findings are advisory (they do not change validity or conformance level). DRAFT: rules pending independent clinical review.
"""
from __future__ import annotations

from ..domain import ICD10_BY_LABEL

NO_TEST = (None, "not_done")
SHORT = ("lt_1min", "1min_to_1h")
BENIGN = {"BPPV", "VESTIBULAR_NEURITIS", "MENIERE", "VESTIBULAR_MIGRAINE", "ORTHOSTATIC_CARDIO", "FUNCTIONAL_PPPD"}

RULES = {
    "P1": "continuous course with episodes of one hour or less",
    "P2": "episode longer than 24 h with symptoms for less than one day",
    "P3": "continuous course with more than one episode counted",
    "P4": "spontaneous onset together with a positional, orthostatic or exposure trigger",
    "P5": "diastolic pressure not below systolic pressure",
    "P6": "DHI total differs from the sum of its subscales",
    "P7": "label confirmed by imaging but no imaging performed or recorded",
    "P8": "label confirmed by follow-up but no follow-up time",
    "P9": "ICD-10 category does not match the diagnostic label",
    "P10": "posterior DWI lesion with a benign label",
}


def plausibility(rec: dict) -> list[str]:
    """Return the ids of violated rules; a rule is skipped when a value it needs is missing."""
    t, g, v = rec.get("timing") or {}, rec.get("triggers") or {}, rec.get("vitals") or {}
    p, o, im = rec.get("proms") or {}, rec.get("outcome") or {}, rec.get("imaging") or {}
    out = []
    cont = t.get("pattern") == "continuous"
    if cont and t.get("episode_duration") in SHORT:
        out.append("P1")
    if t.get("episode_duration") == "gt_24h" and t.get("symptom_days") is not None and t["symptom_days"] < 1:
        out.append("P2")
    if cont and (t.get("episodes_count") or 0) > 1:
        out.append("P3")
    if g.get("spontaneous") and any(g.get(k) for k in ("positional_lying_rolling", "standing_up", "post_exposure")):
        out.append("P4")
    if v.get("sbp") is not None and v.get("dbp") is not None and v["dbp"] >= v["sbp"]:
        out.append("P5")
    dhi = [p.get(k) for k in ("dhi_total", "dhi_physical", "dhi_emotional", "dhi_functional")]
    if None not in dhi and dhi[0] != sum(dhi[1:]):
        out.append("P6")
    if o.get("confirmation") == "imaging" and all(im.get(k) in NO_TEST for k in ("ct_head", "mri_dwi", "cta_mra")):
        out.append("P7")
    if o.get("confirmation") == "follow_up" and not o.get("follow_up_days"):
        out.append("P8")
    lab, icd = o.get("final_diagnosis"), o.get("icd10")
    if lab and icd and icd[:3] != ICD10_BY_LABEL[lab][:3]:
        out.append("P9")
    if im.get("mri_dwi") == "positive_posterior" and lab in BENIGN:
        out.append("P10")
    return out
