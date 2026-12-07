"""Seeded synthetic OVD-CDM case generator — SOFTWARE TESTING ONLY.

Every case carries provenance.synthetic = True. The per-label probabilities below are
hand-set to be clinically *plausible* (TiTrATE syndrome per label) so the pipeline can be
exercised end-to-end. They are NOT epidemiological estimates, and metrics computed on
these cases are software checks, never clinical accuracy (NFR-09).
Concept lineage: SynDX (B1, under review) — re-implemented here; no SynDX numbers reused.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..domain import ICD10_BY_LABEL, LABELS

EPISODE_DURATION = {
    "BPPV": {"lt_1min": 0.85, "1min_to_1h": 0.15},
    "MENIERE": {"1h_to_24h": 0.8, "1min_to_1h": 0.2},
    "VESTIBULAR_MIGRAINE": {"lt_1min": 0.05, "1min_to_1h": 0.4, "1h_to_24h": 0.45, "gt_24h": 0.1},
    "ORTHOSTATIC_CARDIO": {"lt_1min": 0.6, "1min_to_1h": 0.4},
    "POSTERIOR_STROKE_TIA": {"1min_to_1h": 0.8, "1h_to_24h": 0.2},
    "CENTRAL_OTHER": {"lt_1min": 0.6, "1min_to_1h": 0.4},
}
RF_NOISE = 0.005  # recording noise for red-flag symptoms (rare false positives)
DEFAULT_PREVALENCE = {
    "BPPV": 0.25, "VESTIBULAR_NEURITIS": 0.12, "MENIERE": 0.08, "VESTIBULAR_MIGRAINE": 0.14,
    "POSTERIOR_STROKE_TIA": 0.10, "CENTRAL_OTHER": 0.05, "ORTHOSTATIC_CARDIO": 0.14, "FUNCTIONAL_PPPD": 0.12,
}
AGE = {  # (mean, sd)
    "BPPV": (58, 13), "VESTIBULAR_NEURITIS": (48, 14), "MENIERE": (50, 12), "VESTIBULAR_MIGRAINE": (42, 12),
    "POSTERIOR_STROKE_TIA": (66, 11), "CENTRAL_OTHER": (52, 15), "ORTHOSTATIC_CARDIO": (68, 12), "FUNCTIONAL_PPPD": (45, 13),
}


def assert_split_integrity(cases: list[dict], split: str) -> None:
    """Invariant 4: synthetic records may never enter a real_world evaluation split."""
    if split == "real_world" and any(c["provenance"]["synthetic"] for c in cases):
        raise ValueError("synthetic case found in a real_world split")


class SyntheticCaseGenerator:
    def __init__(self, seed: int = 42, prevalence: dict | None = None, exam_missing_rate: float = 0.25,
                 symptom_noise: float = 0.05, source: str = "ed", field_missing_rate: float = 0.12):
        self.rng = np.random.default_rng(seed)
        self.seed = seed
        self.prev = prevalence or DEFAULT_PREVALENCE
        self.exam_missing_rate = exam_missing_rate
        self.noise = symptom_noise
        self.source = source
        self.field_missing_rate = field_missing_rate
        self._n = 0

    def _drop(self, block: dict, keep: tuple = ()) -> dict:
        """'Not recorded' (null) augmentation so models see realistic partial records (UI / EHR gaps)."""
        return {k: (None if k not in keep and self.rng.random() < self.field_missing_rate else v) for k, v in block.items()}

    # ---- helpers -------------------------------------------------------
    def _b(self, p: float, noise: float | None = None) -> bool:
        """Bernoulli with symmetric recording noise (red-flag fields pass a much smaller noise)."""
        v = self.rng.random() < p
        return (not v) if self.rng.random() < (self.noise if noise is None else noise) else bool(v)

    def _pick(self, options: dict):
        keys = list(options)
        probs = np.array([options[k] for k in keys], dtype=float)
        return keys[self.rng.choice(len(keys), p=probs / probs.sum())]

    def _exam(self, value):
        """Apply 'not performed' missingness to a bedside-exam value."""
        if self.source == "patient_app":
            return None
        return "not_done" if self.rng.random() < self.exam_missing_rate else value

    # ---- main ----------------------------------------------------------
    def generate(self, n: int) -> list[dict]:
        labels = list(self.prev)
        probs = np.array([self.prev[k] for k in labels])
        drawn = self.rng.choice(labels, size=n, p=probs / probs.sum())
        return [self._case(str(lab)) for lab in drawn]

    def _case(self, lab: str) -> dict:
        """Compose one case from per-block methods. The call order below is the RNG draw order: do not reorder
        (a golden-master hash guards byte-identical output across refactors)."""
        assert lab in LABELS
        self._n += 1
        d = _Draw(lab=lab)
        self._demographics(d)
        history = self._history(d)
        self._timing(d)
        triggers = self._triggers(d)
        associated, descriptors = self._symptoms(d)
        vitals = self._vitals(d)
        bedside = self._bedside(d)
        dhi, tests, mri = self._tests_imaging(d)
        return {
            "schema_version": "0.1.0",
            "case_id": f"SYN-{self.seed}-{self._n:06d}",
            "provenance": {"source": "synthetic", "site_code": None, "recorder_role": "generator", "synthetic": True,
                           "consent_basis": "not_applicable_synthetic", "deidentified": True, "generator_seed": self.seed},
            "demographics": {"age_years": d.age, "sex": d.sex},
            "history": self._drop(history),
            "timing": self._timing_block(d),
            "triggers": triggers,
            "descriptors": self._drop(descriptors),
            "associated": self._drop(associated),
            "vitals": vitals,
            "bedside_exam": bedside,
            "ancillary_tests": tests,
            "imaging": {"ct_head": "normal" if self.rng.random() < 0.4 else "not_done", "mri_dwi": mri, "cta_mra": "not_done"},
            "proms": {"dhi_total": dhi, "dhi_physical": None, "dhi_emotional": None, "dhi_functional": None},
            "outcome": {"final_diagnosis": lab, "icd10": ICD10_BY_LABEL[lab], "confirmation": "synthetic_ground_truth",
                        "adjudicated_by": "generator", "follow_up_days": None,
                        "stroke_within_30d": bool(d.stroke and not d.tia_like)},
        }

    # ---- per-block draws (each keeps its original draw order) ----------
    def _demographics(self, d: "_Draw") -> None:
        mu, sd = AGE[d.lab]
        d.age = int(np.clip(self.rng.normal(mu, sd), 18, 90))
        female_p = {"VESTIBULAR_MIGRAINE": 0.72, "FUNCTIONAL_PPPD": 0.65, "BPPV": 0.62, "MENIERE": 0.55}.get(d.lab, 0.48)
        d.sex = "female" if self.rng.random() < female_p else "male"
        d.old = 1 / (1 + np.exp(-(d.age - 55) / 10))
        d.stroke = d.lab == "POSTERIOR_STROKE_TIA"

    def _history(self, d: "_Draw") -> dict:
        b, lab, old, stroke = self._b, d.lab, d.old, d.stroke
        return {
            "hypertension": b(min(0.95, 0.6 * old + (0.25 if stroke else 0))),
            "diabetes": b(min(0.9, 0.3 * old + (0.15 if stroke else 0))),
            "dyslipidemia": b(min(0.9, 0.4 * old + (0.15 if stroke else 0))),
            "atrial_fibrillation": b(0.22 if stroke else 0.04 * old),
            "prior_stroke_tia": b(0.18 if stroke else 0.03),
            "smoking": b(0.3 if stroke else 0.15),
            "migraine_history": b(0.85 if lab == "VESTIBULAR_MIGRAINE" else 0.12),
            "prior_similar_episodes": b({"BPPV": 0.5, "MENIERE": 0.8, "VESTIBULAR_MIGRAINE": 0.8,
                                          "ORTHOSTATIC_CARDIO": 0.6, "FUNCTIONAL_PPPD": 0.7}.get(lab, 0.1)),
            "recent_viral_illness": b(0.4 if lab == "VESTIBULAR_NEURITIS" else 0.08),
            "new_medication_or_toxin": b(0.3 if lab == "ORTHOSTATIC_CARDIO" else 0.05),
            "head_trauma_recent": b(0.08 if lab == "BPPV" else 0.02),
        }

    def _timing(self, d: "_Draw") -> None:
        """TiTrATE timing axis per label."""
        r, lab = self.rng, d.lab
        d.tia_like = d.stroke and r.random() < 0.35
        d.central_positional = lab == "CENTRAL_OTHER" and r.random() < 0.5
        if lab == "VESTIBULAR_NEURITIS" or (d.stroke and not d.tia_like) or (lab == "CENTRAL_OTHER" and not d.central_positional):
            d.pattern, d.dur = "continuous", self._pick({"gt_24h": 0.85, "1h_to_24h": 0.15})
            days = float(r.uniform(1, 6))
        elif lab == "FUNCTIONAL_PPPD":
            d.pattern, d.dur = "continuous", "gt_24h"
            days = float(90 + r.exponential(150))
        else:
            d.pattern = "episodic"
            d.dur = self._pick(EPISODE_DURATION[lab])
            days = float(r.exponential({"BPPV": 10, "MENIERE": 120, "VESTIBULAR_MIGRAINE": 200}.get(lab, 14)) + 0.5)
        d.days = round(min(days, 3650.0), 1)
        d.dangerous = lab in ("POSTERIOR_STROKE_TIA", "CENTRAL_OTHER")
        d.neuro = 0.3 if (d.dangerous and d.pattern == "continuous") else 0.08 if d.dangerous else 0.01

    def _timing_block(self, d: "_Draw") -> dict:
        r = self.rng
        return {"onset": "sudden" if (d.pattern == "continuous" and d.lab != "FUNCTIONAL_PPPD") or r.random() < 0.5 else "gradual",
                "pattern": d.pattern, "episode_duration": d.dur, "symptom_days": d.days,
                "episodes_count": None if d.pattern == "continuous" else int(r.integers(1, 40))}

    def _triggers(self, d: "_Draw") -> dict:
        b, lab = self._b, d.lab
        positional = lab == "BPPV" or d.central_positional
        t = {
            "positional_lying_rolling": b(0.95 if positional else 0.12 if lab == "VESTIBULAR_MIGRAINE" else 0.05),
            "standing_up": b(0.9 if lab == "ORTHOSTATIC_CARDIO" else 0.3 if lab == "FUNCTIONAL_PPPD" else 0.1),
            "head_movement": b(0.6 if lab == "VESTIBULAR_NEURITIS" else 0.4 if positional else 0.2),
            "post_exposure": b(0.3 if lab == "ORTHOSTATIC_CARDIO" else 0.03),
            "loud_sound_or_pressure": b(0.03),
            "spontaneous": None,
        }
        t["spontaneous"] = not (t["positional_lying_rolling"] or t["standing_up"] or t["post_exposure"])
        return t

    def _symptoms(self, d: "_Draw") -> tuple[dict, dict]:
        b, lab, dangerous, neuro, stroke = self._b, d.lab, d.dangerous, d.neuro, d.stroke
        associated = {
            "nausea_vomiting": b({"VESTIBULAR_NEURITIS": 0.85, "BPPV": 0.5, "MENIERE": 0.7, "POSTERIOR_STROKE_TIA": 0.7}.get(lab, 0.3)),
            "hearing_loss": b({"MENIERE": 0.85, "POSTERIOR_STROKE_TIA": 0.12, "VESTIBULAR_NEURITIS": 0.08}.get(lab, 0.04)),
            "tinnitus": b({"MENIERE": 0.85}.get(lab, 0.1)),
            "aural_fullness": b({"MENIERE": 0.8}.get(lab, 0.05)),
            "headache": b({"VESTIBULAR_MIGRAINE": 0.65, "CENTRAL_OTHER": 0.4, "POSTERIOR_STROKE_TIA": 0.25}.get(lab, 0.1)),
            "photophobia_phonophobia": b(0.6 if lab == "VESTIBULAR_MIGRAINE" else 0.05),
            "severe_sudden_headache": b(0.1 if dangerous else 0.005, RF_NOISE),
            "neck_pain": b(0.12 if stroke else 0.04),
            "diplopia": b(neuro * 0.6, RF_NOISE),
            "dysarthria": b(neuro * 0.6, RF_NOISE),
            "dysphagia": b(neuro * 0.3, RF_NOISE),
            "limb_weakness_numbness": b(neuro * 0.6, RF_NOISE),
            "facial_weakness": b(neuro * 0.3, RF_NOISE),
            "ataxia_limb": b(neuro * 0.7, RF_NOISE),
            "syncope": b(0.15 if lab == "ORTHOSTATIC_CARDIO" else 0.01, RF_NOISE),
            "chest_pain_palpitations": b(0.15 if lab == "ORTHOSTATIC_CARDIO" else 0.02, RF_NOISE),
            "anxiety_avoidance": b(0.75 if lab == "FUNCTIONAL_PPPD" else 0.15),
        }
        descriptors = {
            "spinning": b({"BPPV": 0.85, "VESTIBULAR_NEURITIS": 0.85, "MENIERE": 0.85, "VESTIBULAR_MIGRAINE": 0.6}.get(lab, 0.35)),
            "lightheaded_presyncope": b(0.85 if lab == "ORTHOSTATIC_CARDIO" else 0.15),
            "unsteadiness": b(0.8 if lab in ("FUNCTIONAL_PPPD", "POSTERIOR_STROKE_TIA", "CENTRAL_OTHER") else 0.3),
            "nonspecific": b(0.15),
        }
        return associated, descriptors

    def _vitals(self, d: "_Draw") -> dict:
        r = self.rng
        sbp = float(np.clip(r.normal(150 if d.stroke else 132, 18), 85, 230))
        return {
            "sbp": round(sbp), "dbp": round(float(np.clip(sbp * 0.6 + r.normal(0, 6), 45, 130))),
            "hr": round(float(np.clip(r.normal(80, 12), 45, 140))), "spo2": round(float(np.clip(r.normal(97.5, 1.2), 90, 100))),
            "temp_c": round(float(r.normal(36.9, 0.3)), 1),
            "orthostatic_sbp_drop": round(float(r.normal(25, 9) if d.lab == "ORTHOSTATIC_CARDIO" else r.normal(4, 6))),
        }

    def _hints(self, d: "_Draw") -> tuple:
        """Targeted HINTS-plus findings + gait grade, by clinical profile: (nystagmus, head impulse, skew, gait, finger rub)."""
        r, lab, pick = self.rng, d.lab, self._pick
        if d.pattern == "continuous" and lab == "VESTIBULAR_NEURITIS":
            nyst = pick({"unidirectional_horizontal": 0.88, "absent": 0.08, "direction_changing": 0.04})
            hit = pick({"abnormal_unilateral": 0.87, "normal": 0.13})
            skew = pick({"absent": 0.97, "present": 0.03})
            gait = int(pick({0: 0.1, 1: 0.45, 2: 0.4, 3: 0.05}))
            return nyst, hit, skew, gait, ("no" if r.random() > 0.05 else "yes")
        if d.pattern == "continuous" and d.dangerous:
            nyst = pick({"unidirectional_horizontal": 0.42, "direction_changing": 0.28, "vertical_or_torsional": 0.12, "absent": 0.18})
            hit = pick({"normal": 0.8, "abnormal_unilateral": 0.2})
            skew = pick({"present": 0.3, "absent": 0.7})
            gait = int(pick({0: 0.03, 1: 0.17, 2: 0.4, 3: 0.4}))
            return nyst, hit, skew, gait, ("yes" if r.random() < 0.12 else "no")
        if lab == "FUNCTIONAL_PPPD":
            return "absent", "normal", "absent", int(pick({0: 0.4, 1: 0.5, 2: 0.1})), "no"
        nyst = pick({"absent": 0.92, "unidirectional_horizontal": 0.08})
        rub = "yes" if lab == "MENIERE" and r.random() < 0.4 else "no"
        return nyst, "normal", "absent", int(pick({0: 0.6, 1: 0.35, 2: 0.05})), rub

    def _positional(self, d: "_Draw") -> tuple[str, str]:
        pick = self._pick
        if d.lab == "BPPV":
            dix = pick({"positive_typical": 0.78, "negative": 0.22})
            return dix, pick({"positive_typical": 0.15, "negative": 0.85})
        if d.central_positional:
            dix = pick({"positive_atypical": 0.6, "negative": 0.25, "positive_typical": 0.15})
            return dix, pick({"positive_atypical": 0.3, "negative": 0.7})
        return pick({"negative": 0.95, "positive_typical": 0.05}), "negative"

    def _bedside(self, d: "_Draw") -> dict:
        nyst, hit, skew, gait, rub = self._hints(d)
        dix, roll = self._positional(d)
        focal = self._b(d.neuro * 1.1, RF_NOISE)
        app = self.source == "patient_app"
        return {
            "spontaneous_nystagmus": self._exam(nyst), "head_impulse": self._exam(hit), "skew": self._exam(skew),
            "finger_rub_new_loss": self._exam(rub), "gait_grade": None if app else gait,
            "dix_hallpike": self._exam(dix), "supine_roll": self._exam(roll),
            "focal_neuro_deficit": None if app else focal,
            "romberg": self._exam("abnormal" if gait >= 2 else "normal"),
        }

    def _tests_imaging(self, d: "_Draw") -> tuple[int, dict, str]:
        r, b, lab = self.rng, self._b, d.lab
        dhi_mean = {"FUNCTIONAL_PPPD": 58, "VESTIBULAR_NEURITIS": 52, "MENIERE": 48, "VESTIBULAR_MIGRAINE": 44}.get(lab, 36)
        dhi = int(np.clip(round(r.normal(dhi_mean, 14) / 2) * 2, 0, 100))
        tests = {
            "vhit_gain_affected": round(float(np.clip(r.normal(0.5 if lab == "VESTIBULAR_NEURITIS" else 0.95, 0.12), 0.1, 1.3)), 2)
            if r.random() > 0.7 else None,
            "caloric_canal_paresis_pct": None,
            "audiometry_low_freq_snhl": (b(0.75) if lab == "MENIERE" else b(0.05)) if r.random() > 0.6 else None,
            "vemp_abnormal": None,
            "ecg_abnormal": b(0.2 if lab == "ORTHOSTATIC_CARDIO" else 0.04),
            "glucose_mg_dl": round(float(np.clip(r.normal(115, 25), 60, 400))),
        }
        mri = ("positive_posterior" if (d.stroke and not d.tia_like and r.random() < 0.8) else "negative") \
            if (d.dangerous and r.random() < 0.7) else "not_done"
        return dhi, tests, mri


@dataclass
class _Draw:
    """Intermediate state shared by the per-block draw methods of one synthetic case."""
    lab: str
    age: int = 0
    sex: str = ""
    old: float = 0.0
    stroke: bool = False
    tia_like: bool = False
    central_positional: bool = False
    pattern: str = ""
    dur: str = ""
    days: float = 0.0
    dangerous: bool = False
    neuro: float = 0.0
