"""Reason-code catalog (EN + TH). DRAFT — clinical sign-off required (HITL1).

GRACE-3 = Edlow JA et al. Acad Emerg Med 2023;30:442-486 (verify citation before publication).
"""

RED_FLAGS = {
    "RF_FOCAL_NEURO": ("Focal neurological symptom or sign (diplopia, dysarthria, dysphagia, limb/facial weakness, limb ataxia)",
                       "มีอาการ/อาการแสดงทางระบบประสาทเฉพาะที่ (เห็นภาพซ้อน พูดไม่ชัด กลืนลำบาก แขนขา/หน้าอ่อนแรง เดินเซแขนขาไม่ประสาน)"),
    "RF_SEVERE_HEADACHE": ("Sudden severe headache", "ปวดศีรษะรุนแรงเฉียบพลัน"),
    "RF_CARDIO": ("Syncope, chest pain/palpitations or abnormal ECG", "หมดสติ เจ็บหน้าอก/ใจสั่น หรือคลื่นไฟฟ้าหัวใจผิดปกติ"),
    "RF_VITALS": ("Unstable vital signs", "สัญญาณชีพไม่คงที่"),
    "RF_GAIT_SEVERE": ("Cannot walk or stand unaided (gait grade 3)", "ยืนหรือเดินเองไม่ได้ (gait grade 3)"),
    "RF_HINTS_CENTRAL": ("Central HINTS-plus pattern (normal head impulse, direction-changing/vertical nystagmus, skew, or new hearing loss)",
                         "ผลตรวจ HINTS-plus เข้าได้กับสาเหตุจากสมอง"),
    "RF_ATYPICAL_POSITIONAL": ("Atypical positional nystagmus — central positional vertigo must be excluded",
                               "ตากระตุกจากการเปลี่ยนท่าแบบไม่ตรงลักษณะ BPPV ต้องแยกโรคสมอง"),
    "RF_TIA_CONCERN": ("Spontaneous episodic vertigo with vascular risk — possible posterior-circulation TIA",
                       "เวียนศีรษะเป็นพัก ๆ ร่วมกับมีปัจจัยเสี่ยงหลอดเลือด อาจเป็นสมองขาดเลือดชั่วคราว"),
    "RF_DISSECTION_CONCERN": ("Acute vertigo after head/neck trauma with neck pain — vertebral dissection concern",
                              "เวียนศีรษะหลังกระทบกระเทือนศีรษะ/คอร่วมกับปวดคอ สงสัยหลอดเลือดแดงฉีกขาด"),
    "RF_AVS_HOME": ("Continuous acute vertigo cannot be safely assessed at home", "เวียนศีรษะต่อเนื่องเฉียบพลัน ไม่ควรประเมินเองที่บ้าน"),
    "RF_AVS_INCOMPLETE_EXAM": ("Acute vestibular syndrome without a complete targeted exam — central cause not excluded",
                               "กลุ่มอาการเวียนศีรษะเฉียบพลันที่ยังตรวจเฉพาะจุดไม่ครบ ยังแยกสาเหตุจากสมองไม่ได้"),
    "RF_AVS_NO_NYSTAGMUS_GAIT": ("Acute vertigo without nystagmus and moderate-severe gait instability",
                                 "เวียนศีรษะเฉียบพลันไม่มีตากระตุกแต่เดินเซปานกลางถึงรุนแรง"),
    "ML_CENTRAL_NOT_EXCLUDED": ("Model cannot exclude a dangerous central cause at the certified false-negative bound",
                                "แบบจำลองยังไม่สามารถตัดสาเหตุอันตรายจากสมองได้ตามเกณฑ์ความปลอดภัย"),
}

TARGETED_EXAM = {
    "S_AVS": ["HINTS: head impulse, nystagmus type, test of skew (trained clinician)", "Finger rub hearing test",
              "Gait grade 0-3 (if no nystagmus)", "Focal neurological exam"],
    "T_AVS": ["Exposure/trauma history and toxicology as indicated", "Neck pain / dissection screen", "Focal neurological exam"],
    "T_EVS": ["Dix-Hallpike test", "Supine roll test", "Orthostatic vital signs"],
    "S_EVS": ["Symptoms/signs of cerebral ischaemia", "Vascular risk factors", "ECG / rhythm", "Audiometry if ear symptoms"],
    "CHRONIC": ["Full vestibular work-up in specialist clinic", "DHI", "Screen for PPPD / anxiety"],
    "UNDETERMINED": ["Clarify timing and triggers (TiTrATE history)"],
}

# GRACE-3 recommendation themes, paraphrased (numbers refer to the guideline's 15 recommendations).
GRACE3_ADVICE = {
    "S_AVS": ["Use HINTS when trained, in patients with nystagmus (rec 2); add finger rub (rec 3)",
              "Without nystagmus, use severity of gait unsteadiness (rec 4)",
              "Do not use CT to exclude stroke (rec 5); MRI as confirmatory test if central/equivocal HINTS (rec 6-7)",
              "If vestibular neuritis: consider short-course steroids (rec 14)"],
    "S_EVS": ["Search for symptoms/signs of cerebral ischaemia (rec 8)", "Do not use CT (rec 9)",
              "CTA or MRA if concern for TIA (rec 10)"],
    "T_EVS": ["Dix-Hallpike to diagnose posterior-canal BPPV (rec 11)", "Do not use CT; no routine MRI unless atypical (rec 12-13)",
              "Treat posterior-canal BPPV with the Epley manoeuvre (rec 15)"],
    "T_AVS": ["Assess exposure (drug/toxin) or trauma; imaging guided by trauma/dissection concern"],
    "CHRONIC": ["Outside GRACE-3 scope (acute < 2 weeks); refer to specialist vestibular clinic"],
    "UNDETERMINED": ["Re-take TiTrATE history: timing (onset, duration, episodic vs continuous) and triggers"],
}

DISPOSITION_TEXT = {
    "URGENT": ("Go to hospital now (within 2 hours) or call 1669", "ไปโรงพยาบาลทันที (ภายใน 2 ชั่วโมง) หรือโทร 1669"),
    "NON_URGENT": ("Book an appointment with a specialist (ENT/neurology) — not an emergency",
                   "นัดพบแพทย์เฉพาะทาง (หู คอ จมูก / ประสาทวิทยา) ไม่ใช่ภาวะฉุกเฉิน"),
    "OBSERVE": ("Self-care and observe; seek care if symptoms change or any warning sign appears",
                "ดูแลตนเองและสังเกตอาการ หากอาการเปลี่ยนหรือมีอาการเตือนให้รีบพบแพทย์"),
}
