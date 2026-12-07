"""Triage-TiTrATE rule engine.

Order: Triage (red flags) -> Timing + Triggers (syndrome) -> Targeted exam (GRACE-3) -> disposition.
Safety invariant (NFR-01, concept from DRAS-5): `escalate()` can only raise a level.
DRAFT clinical logic — requires sign-off by the clinical lead (HITL1).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from ..domain import Case, Level, Mode, Syndrome
from .catalog import GRACE3_ADVICE, RED_FLAGS, TARGETED_EXAM

NEURO_PATHS = ("associated.diplopia", "associated.dysarthria", "associated.dysphagia", "associated.limb_weakness_numbness",
               "associated.facial_weakness", "associated.ataxia_limb", "bedside_exam.focal_neuro_deficit")


@dataclass
class TriageResult:
    syndrome: Syndrome
    level: Level
    red_flags: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    targeted_exam: list[str] = field(default_factory=list)
    missing_exam: list[str] = field(default_factory=list)
    grace3_advice: list[str] = field(default_factory=list)

    def escalate(self, level: Level, code: str | None = None) -> None:
        """Monotone: never lowers the level."""
        if code and code not in self.red_flags:
            self.red_flags.append(code)
        self.level = max(self.level, level)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["syndrome"] = self.syndrome.value
        d["level"] = self.level.name
        d["red_flag_text"] = {c: {"en": RED_FLAGS[c][0], "th": RED_FLAGS[c][1]} for c in self.red_flags}
        return d


class TriageTiTrATEEngine:
    version = "triage-titrate-0.1.0-draft"

    @staticmethod
    def ml_escalation_level(syndrome: Syndrome, case: Case | None = None) -> Level:
        """ADR-004: level applied when the selective gate cannot exclude a dangerous central cause.
        URGENT where the dangerous mimic is time-critical (stroke in S_AVS, TIA in S_EVS, undetermined)
        or the patient has vascular risk (TIA mimicking triggered episodes — exacerbation mistaken for trigger);
        otherwise NON_URGENT (no discharge without specialist review). Always applied via escalate()."""
        if syndrome in (Syndrome.S_AVS, Syndrome.S_EVS, Syndrome.UNDETERMINED):
            return Level.URGENT
        if case is not None and case.vascular_risk:
            return Level.URGENT
        return Level.NON_URGENT

    # ---- Timing + Triggers ---------------------------------------------
    @staticmethod
    def classify_syndrome(case: Case) -> Syndrome:
        pattern = case.get("timing.pattern")
        days = case.get("timing.symptom_days")
        if days is not None and days > 90:
            return Syndrome.CHRONIC
        triggered_acute = case.any_flag("triggers.post_exposure", "history.head_trauma_recent", "history.new_medication_or_toxin")
        if pattern == "continuous":
            return Syndrome.T_AVS if triggered_acute else Syndrome.S_AVS
        if pattern == "episodic":
            if case.any_flag("triggers.positional_lying_rolling", "triggers.standing_up", "triggers.head_movement",
                             "triggers.loud_sound_or_pressure"):
                return Syndrome.T_EVS
            if case.flag("triggers.spontaneous") or case.get("triggers.spontaneous") is None:
                return Syndrome.S_EVS
        return Syndrome.UNDETERMINED

    # ---- Triage: dangerous features first ------------------------------
    @staticmethod
    def _general_red_flags(case: Case) -> list[str]:
        flags = []
        if case.any_flag(*NEURO_PATHS):
            flags.append("RF_FOCAL_NEURO")
        if case.flag("associated.severe_sudden_headache"):
            flags.append("RF_SEVERE_HEADACHE")
        if case.any_flag("associated.syncope", "associated.chest_pain_palpitations", "ancillary_tests.ecg_abnormal"):
            flags.append("RF_CARDIO")
        sbp, hr, spo2 = case.get("vitals.sbp"), case.get("vitals.hr"), case.get("vitals.spo2")
        if (sbp is not None and (sbp < 90 or sbp >= 220)) or (hr is not None and (hr < 40 or hr > 130)) or (spo2 is not None and spo2 < 92):
            flags.append("RF_VITALS")
        if case.get("bedside_exam.gait_grade") == 3:
            flags.append("RF_GAIT_SEVERE")
        return flags

    @staticmethod
    def _hints_plus(case: Case) -> tuple[str, list[str]]:
        """Return ('central'|'peripheral'|'incomplete'|'no_nystagmus', missing components)."""
        ex = lambda k: case.get(f"bedside_exam.{k}")  # noqa: E731
        nyst = ex("spontaneous_nystagmus")
        if nyst in (None, "not_done"):
            return "incomplete", ["spontaneous_nystagmus"]
        if nyst in ("direction_changing", "vertical_or_torsional") or ex("skew") == "present" or ex("finger_rub_new_loss") == "yes":
            return "central", []
        if nyst == "absent":
            return "no_nystagmus", ([] if ex("gait_grade") is not None else ["gait_grade"])
        missing = [k for k in ("head_impulse", "skew", "finger_rub_new_loss") if ex(k) in (None, "not_done")]
        if ex("head_impulse") == "normal":
            return "central", missing
        if missing:
            return "incomplete", missing
        return "peripheral", []

    def assess(self, case: Case, mode: Mode = Mode.CLINICIAN) -> TriageResult:
        """Triage first (general red flags), then the syndrome-specific strategy (refactored v0.3: one method per syndrome)."""
        syn = self.classify_syndrome(case)
        res = TriageResult(syndrome=syn, level=Level.OBSERVE, targeted_exam=TARGETED_EXAM[syn.value],
                           grace3_advice=GRACE3_ADVICE[syn.value])
        for code in self._general_red_flags(case):
            res.escalate(Level.URGENT, code)
        strategy = {Syndrome.S_AVS: self._avs, Syndrome.T_AVS: self._avs, Syndrome.S_EVS: self._s_evs,
                    Syndrome.T_EVS: self._t_evs}.get(syn, self._other)
        strategy(case, mode, res)
        return res

    def _avs(self, case: Case, mode: Mode, res: TriageResult) -> None:
        if res.syndrome == Syndrome.T_AVS and case.flag("history.head_trauma_recent") and case.flag("associated.neck_pain"):
            res.escalate(Level.URGENT, "RF_DISSECTION_CONCERN")
        if mode == Mode.PATIENT:
            res.escalate(Level.URGENT, "RF_AVS_HOME")
            return
        if res.syndrome == Syndrome.T_AVS:
            res.escalate(Level.NON_URGENT)
            return
        status, missing = self._hints_plus(case)
        res.missing_exam = missing
        res.reasons.append(f"HINTS-plus: {status}")
        if status == "central":
            res.escalate(Level.URGENT, "RF_HINTS_CENTRAL")
        elif status == "incomplete":
            res.escalate(Level.URGENT, "RF_AVS_INCOMPLETE_EXAM")
        elif status == "no_nystagmus":
            gait = case.get("bedside_exam.gait_grade")
            res.escalate(Level.URGENT, "RF_AVS_NO_NYSTAGMUS_GAIT") if gait is None or gait >= 2 else res.escalate(Level.NON_URGENT)
        else:  # complete peripheral pattern (gait 3 already caught as a general red flag)
            res.escalate(Level.NON_URGENT)
            res.reasons.append("Peripheral HINTS-plus pattern: likely vestibular neuritis")

    @staticmethod
    def _s_evs(case: Case, mode: Mode, res: TriageResult) -> None:
        res.escalate(Level.URGENT, "RF_TIA_CONCERN") if case.vascular_risk else res.escalate(Level.NON_URGENT)

    @staticmethod
    def _t_evs(case: Case, mode: Mode, res: TriageResult) -> None:
        positional = (case.get("bedside_exam.dix_hallpike"), case.get("bedside_exam.supine_roll"))
        if "positive_atypical" in positional:
            res.escalate(Level.URGENT, "RF_ATYPICAL_POSITIONAL")
        elif mode == Mode.CLINICIAN and "positive_typical" in positional:
            res.reasons.append("Typical positional nystagmus: BPPV — treat with repositioning manoeuvre")
        elif mode == Mode.CLINICIAN:
            res.missing_exam = [k for k in ("dix_hallpike", "supine_roll") if case.get(f"bedside_exam.{k}") in (None, "not_done")]
            res.escalate(Level.NON_URGENT)
        elif case.flag("history.prior_similar_episodes") and not case.flag("triggers.standing_up"):
            res.reasons.append("Recurrent brief positional episodes, no warning signs")
        else:
            res.escalate(Level.NON_URGENT)

    @staticmethod
    def _other(case: Case, mode: Mode, res: TriageResult) -> None:  # CHRONIC / UNDETERMINED
        res.escalate(Level.NON_URGENT)
