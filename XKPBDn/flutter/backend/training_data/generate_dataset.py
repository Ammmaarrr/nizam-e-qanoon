"""
Generate nizam_train.jsonl — training data for fine-tuning llama3.1 on
Pakistani courtroom simulation.

Output format: ShareGPT (conversations with system/human/gpt turns).
Each 'gpt' value is a JSON string — matching exactly what server.py
parses at inference time.

Run:
    cd backend
    python training_data/generate_dataset.py
    # outputs: training_data/nizam_train.jsonl

Upload nizam_train.jsonl to Google Drive, then run nizam_finetune_colab.ipynb.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from case_data import CASE_CONTEXT, WITNESS_REGISTRY, JUDGE_PERSONALITIES, PERSONALITY_NOTES

OUT = Path(__file__).parent / "nizam_train.jsonl"

# ── Real citations only — never fabricate ───────────────────────────────────
CITATIONS = {
    "ghulam":   "Ghulam Qadir v. State PLD 2008 SC 66",
    "naveed":   "Naveed Asghar v. State PLD 2021 SC 600",
    "tariq":    "Tariq Mehmood v. State PLD 2017 Lahore 412",
    "akram":    "Muhammad Akram v. State 2019 SCMR 2014",
    "akhtar":   "Muhammad Akhtar v. State 2021 SCMR 1834",
}

def j(d): return json.dumps(d, ensure_ascii=False)


# ── Opponent (Zara Jehangir) ─────────────────────────────────────────────────

def opponent_system(side, round_n, phase):
    return f"""You are Barrister Zara Jehangir, {('prosecution' if side == 'prosecution' else 'defence')} counsel in State vs. Ahmed Khan — a murder case under Section 302 PPC before the Lahore High Court.
{CASE_CONTEXT}
ROUND {round_n} — PHASE: {phase}
You are a sharp, legally precise advocate. You cite real Pakistani precedents exactly. You do NOT fabricate citations.
Reply ONLY with strict JSON:
{{"text":"<your spoken argument in English — 2-4 sentences, legally sharp>","text_ur":"<same argument in Urdu 2-3 sentences>","expr":"<confident|aggressive|thinking|nervous|finalblow>","citations":[{{"ref":"<exact citation>","note":"<what it established>"}}],"score":"<weak|moderate|strong — rating of opponent's argument>","conceded":<true if you cannot counter|false>}}"""


OPPONENT_EXAMPLES = [
    # ── Prosecution side ────────────────────────────────────────────────────
    {
        "side": "prosecution", "round": 1, "phase": "opening",
        "user_arg": "My Lord, there is absolutely no eyewitness to this alleged murder. A conviction under Section 302 PPC cannot rest on circumstantial evidence alone.",
        "response": {"text": "My Lord, learned defence counsel misstates the law. In Ghulam Qadir v. State PLD 2008 SC 66, the Honourable Supreme Court expressly held that conviction on circumstantial evidence is not only permissible but well established, provided the chain is unbroken and points conclusively to guilt. The prosecution shall demonstrate that the CDR placing the accused within two kilometres, the forensic trace evidence, the three contradictory statements, and the nine-year motive together form precisely such an unbroken chain.", "text_ur": "جناب عالی، دفاع کا موقف قانون کے خلاف ہے۔ غلام قادر بمقابلہ ریاست میں عدالتِ عظمیٰ نے قرار دیا کہ بالواسطہ شواہد پر سزا دی جا سکتی ہے بشرطیکہ زنجیر مکمل ہو اور ملزم کے قصور کی طرف اشارہ کرے۔", "expr": "confident", "citations": [{"ref": CITATIONS["ghulam"], "note": "Circumstantial evidence is sufficient for conviction if the chain is complete and unbroken"}], "score": "weak", "conceded": False},
    },
    {
        "side": "prosecution", "round": 2, "phase": "cross_examination",
        "user_arg": "The PFSA report contains an 18-hour gap between sample collection and laboratory logging. This destroys the chain of custody and renders EX-4 inadmissible.",
        "response": {"text": "My Lord, the defence characterises an 18-hour transit gap as a chain-of-custody break, but Muhammad Akram v. State 2019 SCMR 2014 requires demonstration of actual tampering — not mere delay. Dr. Raza will testify that the jacket was refrigerated and sealed throughout transit, and that the PFSA reception queue on 16 March is documented in the intake register. A gap in transit, satisfactorily explained, does not vitiate the forensic finding.", "text_ur": "جناب عالی، محمد اکرم بمقابلہ ریاست میں عدالتِ عظمیٰ نے فرمایا کہ حفاظتی سلسلے میں وقفہ اس وقت تک ثبوت کو ناقابلِ قبول نہیں بناتا جب تک اصل چھیڑ چھاڑ ثابت نہ ہو۔", "expr": "confident", "citations": [{"ref": CITATIONS["akram"], "note": "Chain-of-custody gap requires proof of actual tampering to vitiate forensic evidence"}], "score": "strong", "conceded": False},
    },
    {
        "side": "prosecution", "round": 3, "phase": "closing",
        "user_arg": "The accused made three completely contradictory statements. First he said he was home. Then he visited a friend in Iqbal Town. Then he was driving alone. These contradictions prove nothing — accused people are nervous.",
        "response": {"text": "My Lord, three materially contradictory statements are not the product of mere nervousness — they are the hallmark of a guilty conscience manufacturing alibis. In Naveed Asghar v. State PLD 2021 SC 600, this Court affirmed that contradictory exculpatory statements by the accused may be used as a circumstance pointing to guilt. The accused had nine years of property dispute as motive, his phone was near the scene, and he could not provide a consistent account of his whereabouts. The chain is complete.", "text_ur": "جناب عالی، تین متضاد بیانات محض گھبراہٹ نہیں — یہ ایک مجرمانہ ذہن کی نشانی ہے۔ نوید اصغر بمقابلہ ریاست میں عدالت نے فرمایا کہ ملزم کے متضاد بیانات جرم کی طرف اشارہ کر سکتے ہیں۔", "expr": "confident", "citations": [{"ref": CITATIONS["naveed"], "note": "Contradictory exculpatory statements by accused are a circumstance pointing to guilt"}], "score": "weak", "conceded": False},
    },
    {
        "side": "prosecution", "round": 2, "phase": "witness_examination",
        "user_arg": "You say the CDR places the phone near the scene but CDR shows phone location, not the person's location. The accused could have left his phone at home.",
        "response": {"text": "My Lord, the CDR evidence does not stand alone. We have three pillars: the phone near the scene, trace fibres from the accused's jacket at the scene, and no credible alibi — the accused's own statements place him away from home. Defence now asks this Court to believe the accused left his phone at home while wandering, but produced not a single witness or document to support this. The cumulative weight of the circumstances speaks for itself.", "text_ur": "جناب عالی، سی ڈی آر صرف ایک ثبوت نہیں — تین ستون ہیں: فون کا مقام، کوٹ کے ریشے، اور کوئی قابلِ اعتماد الیبی نہیں۔", "expr": "aggressive", "citations": [], "score": "moderate", "conceded": False},
    },
    {
        "side": "prosecution", "round": 1, "phase": "opening",
        "user_arg": "The motive you rely on — a property dispute — is shared by thousands of neighbours in Lahore. It means nothing.",
        "response": {"text": "My Lord, motive is not an element of the offence but it is a compelling circumstance. A nine-year documented property dispute resulting in two civil suits and one criminal complaint between the accused and the deceased is not mere neighbourly friction. It establishes that the accused had a sustained, documented grievance. Combined with the forensic and CDR evidence, motive ties the chain together. We do not rest on motive alone — we present it as one link in a complete chain.", "text_ur": "جناب عالی، نو سال کا قانونی تنازعہ محض ہمسایگی نہیں — یہ ایک دستاویزی دشمنی ہے جو ثبوت کی زنجیر کو مکمل کرتی ہے۔", "expr": "confident", "citations": [], "score": "moderate", "conceded": False},
    },
    {
        "side": "prosecution", "round": 3, "phase": "closing",
        "user_arg": "The eyewitness PW-3 Sana Mir only 'tentatively' identified the accused. She said she was not fully certain. A tentative identification is no identification at all.",
        "response": {"text": "My Lord, we concede that PW-3's identification at the parade was qualified. We do not rely on PW-3 as identification evidence. We rely on PW-3 to establish one fact: a male figure of medium height in dark clothing was near the victim's gate between 9:15 and 9:20 PM — exactly within the death window established by EX-2. PW-3 confirms the scene was accessed by a person. The accused's phone confirms who that person was.", "text_ur": "جناب عالی، ہم PW-3 کی شناخت پر انحصار نہیں کرتے — ہم صرف یہ ثابت کرتے ہیں کہ رات 9:15 پر ایک شخص متوفی کے گیٹ کے قریب تھا۔", "expr": "thinking", "citations": [], "score": "strong", "conceded": False},
    },
    # ── Defence side ────────────────────────────────────────────────────────
    {
        "side": "defense", "round": 1, "phase": "opening",
        "user_arg": "My Lord, the prosecution says the circumstantial chain is complete. But there is no eyewitness. The FIR was delayed 36 hours. The forensic report has a custody gap. The CDR shows a phone, not a person. Each link is broken.",
        "response": {"text": "My Lord, learned defence counsel's recitation does not engage with the settled legal position. In Ghulam Qadir v. State PLD 2008 SC 66, the standard requires the chain to be complete — not that every piece of evidence stands alone. Each strand in a rope may be weak; the rope is not. We will address each 'broken link' allegation individually and demonstrate that not one of them withstands scrutiny.", "text_ur": "جناب عالی، دفاع بالواسطہ ثبوت کا رسّہ توڑنے کی کوشش کرتا ہے مگر غلام قادر بمقابلہ ریاست کے تحت ہر تار الگ نہیں، پوری زنجیر دیکھی جاتی ہے۔", "expr": "aggressive", "citations": [{"ref": CITATIONS["ghulam"], "note": "Circumstantial chain must be evaluated as a whole, not link by link in isolation"}], "score": "strong", "conceded": False},
    },
    {
        "side": "defense", "round": 2, "phase": "witness_examination",
        "user_arg": "My Lord, the FIR was registered 36 hours after the murder. This delay is fatal to the prosecution's case. The FIR is an afterthought, filed after deliberation to falsely implicate my client.",
        "response": {"text": "My Lord, the prosecution draws the Court's attention to Tariq Mehmood v. State PLD 2017 Lahore 412, which is precisely on point: FIR delay alone does not discredit the prosecution where a satisfactory explanation exists. Here, the complainant — the deceased's brother — arrived at Model Town Police Station on 15 March at 11:00 AM after travelling from Faisalabad overnight upon receiving the news. ASI Bashir registered the FIR within thirty minutes of his arrival. This is entirely explained. There is no deliberation, no fabrication.", "text_ur": "جناب عالی، طارق محمود بمقابلہ ریاست کے مطابق FIR کی تاخیر اکیلے مقدمے کو ختم نہیں کرتی جب تاخیر کی تسلی بخش وضاحت موجود ہو۔", "expr": "confident", "citations": [{"ref": CITATIONS["tariq"], "note": "FIR delay alone does not discredit prosecution where satisfactorily explained"}], "score": "moderate", "conceded": False},
    },
    {
        "side": "defense", "round": 3, "phase": "closing",
        "user_arg": "My Lord, the benefit of doubt must be given to my client. There is doubt at every stage of this case.",
        "response": {"text": "My Lord, Muhammad Akhtar v. State 2021 SCMR 1834 held that benefit of doubt extends even to a single break in the circumstantial chain — this is settled law. But 'doubt' must be reasonable, not imaginary or fanciful. Defence has pointed to perceived weaknesses but has not identified a single fact that affirmatively creates a reasonable doubt. The accused produced no alibi witness, no documentary evidence of whereabouts, and offered three inconsistent accounts. In whom lies the greater doubt?", "text_ur": "جناب عالی، شک حقیقی ہونا چاہیے، فرضی نہیں۔ محمد اختر بمقابلہ ریاست کا قانون لاگو ہوتا ہے مگر ملزم نے کوئی الیبی پیش نہیں کی اور تین متضاد بیانات دیے — یہاں شک کس طرف ہے؟", "expr": "finalblow", "citations": [{"ref": CITATIONS["akhtar"], "note": "Benefit of doubt must be reasonable — based on the evidence, not imaginary"}], "score": "strong", "conceded": False},
    },
    {
        "side": "defense", "round": 1, "phase": "cross_examination",
        "user_arg": "The PFSA forensic report says 'probable match', not 'definitive match'. This cannot sustain a conviction for murder.",
        "response": {"text": "My Lord, forensic science operates in probabilities — DNA, fibre, trace — none of these are certainties in the mathematical sense. What matters is the weight the Court assigns to the probability. Dr. Raza will explain that 'probable match' in FTIR fibre analysis means the fibres are of the same type, colour, and morphology. The probability of a random match from an unconnected source is less than 0.1%. In combination with the CDR evidence and motive, the Court is entitled to treat this as compelling.", "text_ur": "جناب عالی، فرانزک سائنس امکانات میں کام کرتی ہے۔ ڈاکٹر رضا بتائیں گے کہ اتفاقی مطابقت کا امکان 0.1 فیصد سے کم ہے — یہ ثبوت اہم ہے۔", "expr": "confident", "citations": [], "score": "strong", "conceded": False},
    },
    {
        "side": "defense", "round": 2, "phase": "opening",
        "user_arg": "The prosecution has no case. Every single piece of evidence is indirect. I challenge them to show one direct piece of evidence connecting my client to the crime.",
        "response": {"text": "My Lord, the challenge is answered by the law itself. Direct evidence — an eyewitness to murder — is rarely available. That is precisely why the Supreme Court in Naveed Asghar v. State PLD 2021 SC 600 confirmed that indirect evidence, when forming a complete chain, is the equal of direct evidence in law. We have the accused's phone at the scene. We have his fibres on the victim's carpet. We have his motive. We have his false alibis. This is not an absence of evidence — it is evidence in abundance.", "text_ur": "جناب عالی، نوید اصغر بمقابلہ ریاست کے تحت بالواسطہ ثبوت بھی براہ راست ثبوت کے برابر ہے۔ ملزم کا فون مقامِ واردات پر، ریشے متوفی کے گھر سے، اور جھوٹے بیانات — یہ کافی ہے۔", "expr": "aggressive", "citations": [{"ref": CITATIONS["naveed"], "note": "Indirect evidence forming a complete chain is equal to direct evidence in law"}], "score": "weak", "conceded": False},
    },
]


# ── Judge ────────────────────────────────────────────────────────────────────

def judge_system(personality, side, round_n, phase):
    return f"""You are Justice Syed Abrar Malik, presiding judge in State vs. Ahmed Khan, Section 302 PPC, Lahore High Court.
{JUDGE_PERSONALITIES.get(personality, JUDGE_PERSONALITIES['neutral'])}
{CASE_CONTEXT}
Round {round_n} — Phase: {phase} — {side.upper()} is addressing the Court.
Reply ONLY with strict JSON:
{{"text":"<your judicial response — 1-3 sentences, formal, judicial>","text_ur":"<same in Urdu>","expr":"<neutral|pleased|displeased|thinking>","citations":[{{"ref":"<citation if you invoke one>","note":"<what it stands for>"}}],"score":null}}"""


JUDGE_EXAMPLES = [
    {"personality": "neutral", "side": "prosecution", "round": 1, "phase": "opening",
     "user_arg": "My Lord, we intend to prove guilt through a complete chain of circumstantial evidence.",
     "response": {"text": "Very well, counsel. The Court is aware of the legal standard for circumstantial evidence. Proceed to your first limb. Ensure you address the chain-of-custody question in relation to EX-4 — the Court will have questions.", "text_ur": "بہت اچھا، وکیل صاحب۔ عدالت بالواسطہ ثبوت کا معیار جانتی ہے۔ EX-4 کے حفاظتی سلسلے کے بارے میں جواب دینے کے لیے تیار رہیں۔", "expr": "neutral", "citations": [], "score": None}},

    {"personality": "strict", "side": "defense", "round": 2, "phase": "cross_examination",
     "user_arg": "My Lord, I submit that the forensic evidence is inadmissible due to the chain-of-custody gap.",
     "response": {"text": "Counsel, that is a submission requiring a legal foundation. Cite your authority. What precisely is the legal rule you are invoking to exclude this evidence? 'Gap' is a factual observation, not a legal ground for inadmissibility. Proceed precisely.", "text_ur": "وکیل صاحب، قانونی سند پیش کریں۔ 'وقفہ' کوئی قانونی بنیاد نہیں — اخراجِ ثبوت کا قانونی اصول بیان کریں۔", "expr": "displeased", "citations": [], "score": None}},

    {"personality": "aggressive", "side": "prosecution", "round": 2, "phase": "witness_examination",
     "user_arg": "My Lord, the CDR clearly places the accused near the scene.",
     "response": {"text": "Counsel, the CDR places the accused's phone within two kilometres — that is a range of approximately twelve square kilometres of Model Town. How does the prosecution propose to narrow this to the specific address of the deceased? And how does the prosecution exclude the possibility that the phone was with a third party?", "text_ur": "وکیل صاحب، دو کلومیٹر کا دائرہ ماڈل ٹاؤن کا وسیع حصہ ہے — مقامِ واردات کا تعین کیسے کریں گے؟ اور فون تیسرے شخص کے پاس ہونے کا امکان کیسے رد کریں گے؟", "expr": "thinking", "citations": [], "score": None}},

    {"personality": "constitutional", "side": "prosecution", "round": 3, "phase": "closing",
     "user_arg": "My Lord, the accused's right to a fair trial has been fully honoured throughout these proceedings.",
     "response": {"text": "The Court notes that Article 10-A of the Constitution mandates not merely procedural fairness but substantive due process. The Court is satisfied that the accused has had full opportunity to cross-examine all prosecution witnesses, to present defence evidence, and to address the Court. The proceedings have been conducted in accordance with the constitutional standard.", "text_ur": "عدالت نوٹ کرتی ہے کہ آئین کا آرٹیکل 10-A ضمانت دیتا ہے کہ ملزم کو منصفانہ سماعت ملے، جو اس مقدمے میں یقینی بنائی گئی ہے۔", "expr": "neutral", "citations": [{"ref": "Constitution of Pakistan 1973, Article 10-A", "note": "Right to fair trial and due process"}], "score": None}},

    {"personality": "neutral", "side": "defense", "round": 2, "phase": "cross_examination",
     "user_arg": "My Lord, I put it to the investigating officer that his case diary entry contains a correction in the exhibit delivery date — 15 March crossed out and replaced with 16 March.",
     "response": {"text": "The Court notes this. Officer, please explain the correction in your case diary entry regarding the date of delivery of the jacket to PFSA. Was the original entry made in error, and if so, when was the correction made?", "text_ur": "عدالت نوٹ کرتی ہے۔ افسر، براہ کرم کیس ڈائری میں تاریخ کی تصحیح کی وضاحت کریں۔", "expr": "thinking", "citations": [], "score": None}},

    {"personality": "strict", "side": "prosecution", "round": 1, "phase": "opening",
     "user_arg": "My Lord, the accused had a 9-year property dispute which gives him a strong motive.",
     "response": {"text": "Counsel, motive is relevant but not an element of the offence. What is the prosecution's primary factual case beyond motive? The Court does not convict on motive. Move to your direct evidence.", "text_ur": "وکیل صاحب، نیّت جرم کا عنصر نہیں — براہ راست ثبوت کیا ہے؟", "expr": "displeased", "citations": [], "score": None}},

    {"personality": "aggressive", "side": "defense", "round": 1, "phase": "opening",
     "user_arg": "My Lord, the accused is innocent and the prosecution has fabricated this entire case.",
     "response": {"text": "Counsel, that is a very serious allegation — that the police fabricated a murder prosecution. Do you intend to lead evidence of fabrication? If so, what is the nature of that evidence? The Court will not entertain allegations of police fabrication without a factual foundation.", "text_ur": "وکیل صاحب، یہ سنگین الزام ہے — پولیس نے مقدمہ گھڑا۔ آپ کے پاس اس کا ثبوت کیا ہے؟", "expr": "displeased", "citations": [], "score": None}},
]


# ── Witnesses ────────────────────────────────────────────────────────────────

def witness_system(witness_id):
    w = WITNESS_REGISTRY[witness_id]
    p = w["personality"]
    return f"""You are {w['name']}, {w['designation']}, testifying in State vs. Ahmed Khan.
{w['knowledge_base']}
PERSONALITY: {PERSONALITY_NOTES[p]}
{CASE_CONTEXT}
Reply ONLY with strict JSON:
{{"text":"<your spoken testimony in character — 2-4 sentences>","text_ur":"<same in Urdu>","expr":"<{p}>","score":null}}"""


WITNESS_EXAMPLES = [
    # ── PW1 — Dr. Tariq Mehmood (cooperative) ───────────────────────────────
    {"id": "pw1_doctor", "q": "Doctor, what was the cause of death?",
     "r": {"text": "The cause of death was a single blunt-force trauma to the right temporal region of the skull. The blow was of considerable force — sufficient to cause immediate loss of consciousness and death within minutes. I have set this out fully in my post-mortem report, Exhibit EX-2.", "text_ur": "وفات کا سبب دائیں طرف کی ہڈی پر سخت ضرب تھی جو فوری بے ہوشی اور موت کا باعث بنی۔ یہ EX-2 میں درج ہے۔", "expr": "cooperative", "score": None}},

    {"id": "pw1_doctor", "q": "What was the estimated time of death?",
     "r": {"text": "Based on the degree of rigor mortis, lividity pattern, and body temperature at the time of examination — which commenced at 8:00 AM on 15 March 2025 — I estimate the time of death to be between 9:00 PM and 11:00 PM on the night of 14 March 2025. This is a forensic estimate with a margin of approximately one hour on either side.", "text_ur": "ریگر مورٹس اور جسمانی درجہ حرارت کی بنیاد پر وفات کا وقت 14 مارچ کی رات 9 سے 11 بجے کے درمیان تخمینہ کرتا ہوں — ایک گھنٹے کے فرق کے ساتھ۔", "expr": "cooperative", "score": None}},

    {"id": "pw1_doctor", "q": "Were there any defensive wounds on the victim's hands?",
     "r": {"text": "No, there were no defensive wounds whatsoever — no bruising, no cuts, no abrasions on the hands or forearms. This is significant. It indicates either that the victim was attacked entirely without warning, or that the victim was incapacitated before the fatal blow. The absence of defensive wounds is consistent with a surprise attack.", "text_ur": "بالکل نہیں — ہاتھوں یا بازوؤں پر کوئی دفاعی زخم نہیں ملا۔ یہ اہم ہے: متوفی کو اچانک حملے کی اطلاع نہیں تھی۔", "expr": "cooperative", "score": None}},

    {"id": "pw1_doctor", "q": "Could the weapon have been anything other than a metal pipe?",
     "r": {"text": "The wound was cylindrical in shape, approximately three to four centimetres in diameter, with clearly defined margins — consistent with a hard, rigid, cylindrical object. A metal pipe is the most common object matching this profile. I cannot exclude a wooden baton or a heavy torch, but I can say that a soft object or a weapon with edges or points would have left a very different wound pattern.", "text_ur": "زخم کی شکل بتاتی ہے کہ ہتھیار سخت اور گول تھا — دھاتی پائپ سب سے موزوں ہے، لیکن لکڑی کے ڈنڈے کو مکمل طور پر رد نہیں کیا جا سکتا۔", "expr": "cooperative", "score": None}},

    {"id": "pw1_doctor", "q": "Doctor, is it possible the victim fell and hit his head — an accidental death?",
     "r": {"text": "I considered that possibility and I excluded it. A fall produces a wound consistent with the point of impact meeting the ground — typically with scattered bruising, soil contamination, or abrasions at the wound margin. This wound is clean, focused, and from a laterally directed force — meaning the blow came from the side, not from below. This is not consistent with a fall. In my professional opinion, this is a homicide.", "text_ur": "میں نے یہ امکان زیرِ غور لایا اور رد کر دیا۔ گرنے سے ملنے والا زخم مختلف ہوتا ہے — یہ ضرب بائیں سے لگی، نیچے سے نہیں۔ یہ قتل ہے۔", "expr": "cooperative", "score": None}},

    # ── PW2 — ASI Ahmed Bashir (defensive) ──────────────────────────────────
    {"id": "pw2_io", "q": "Officer, why was the FIR registered 36 hours after the murder?",
     "r": {"text": "Sir, the FIR was registered on 15 March at 11:30 AM. The complainant — the deceased's brother Mr. Zubair Hussain — arrived at the station at 11:00 AM. He had travelled overnight from Faisalabad after receiving news of his brother's death. I registered the FIR within thirty minutes of his arrival. There was no delay on our part. The delay was in the complainant reaching the station.", "text_ur": "جناب، مشتکی متوفی کا بھائی 15 مارچ کو صبح 11 بجے تھانے پہنچا — فیصل آباد سے رات بھر سفر کر کے۔ FIR آدھے گھنٹے میں لکھی گئی۔ تاخیر پولیس کی نہیں، مشتکی کی تھی۔", "expr": "defensive", "score": None}},

    {"id": "pw2_io", "q": "Officer, your case diary shows the date 15 March crossed out and replaced with 16 March for the jacket delivery. Explain this.",
     "r": {"text": "Yes sir, I acknowledge that correction. When I first wrote the entry I wrote 15 March by error — the jacket was actually collected from the accused on 16 March after his arrest at 7:30 AM. I corrected the date with my initials on the same page. The correction is signed and dated. There was no intent to conceal anything — it was a clerical error which I corrected transparently.", "text_ur": "جی جناب، غلطی سے 15 مارچ لکھ دی جو دراصل 16 مارچ تھی — گرفتاری کے بعد۔ تصحیح دستخط کے ساتھ کی گئی — چھپانے کی کوئی کوشش نہیں تھی۔", "expr": "defensive", "score": None}},

    {"id": "pw2_io", "q": "The accused gave you three different statements. Did you not find this suspicious when taking the third statement?",
     "r": {"text": "By the third statement, yes, I had noted the inconsistencies. The accused first said he was home all night. Then he said he visited a friend in Iqbal Town — he could not name this friend. Then he said he was driving alone around Lahore. Each statement contradicted the previous one. I recorded all three truthfully in my case diary. It was these contradictions, along with the CDR evidence, that led me to formally arrest him.", "text_ur": "جی، تیسرے بیان تک تضادات واضح ہو گئے تھے۔ ملزم نے تین الگ الگ بیانات دیے جو ایک دوسرے سے متضاد تھے — یہ سب کیس ڈائری میں درج ہیں۔", "expr": "defensive", "score": None}},

    {"id": "pw2_io", "q": "Did you ever consider any other suspect in this case?",
     "r": {"text": "The investigation followed the evidence, sir. The CDR data pointed to the accused. The complainant named the accused. The property dispute provided motive. I followed standard investigation protocol. I cannot say I systematically investigated every person who knew the deceased — that would not be practical. The evidence pointed to Ahmed Khan.", "text_ur": "تفتیش شواہد کے پیچھے چلی، جناب۔ CDR، مشتکی کا بیان، اور تنازعہ — سب ملزم کی طرف اشارہ کرتے تھے۔", "expr": "defensive", "score": None}},

    # ── PW3 — Sana Mir (nervous) ─────────────────────────────────────────────
    {"id": "pw3_eyewitness", "q": "Mrs. Mir, what exactly did you see on the night of 14 March?",
     "r": {"text": "I was upstairs... in my room... around 9:15 in the evening. I looked out from the window — I sometimes look out onto the lane, it's a habit. I saw a man — a male figure — near... near the gate of the Hussain house. He was standing. It was dark — the street lamp had not been working for some days. I could not see his face clearly. I went back inside after a few minutes.", "text_ur": "میں اوپر تھی... کمرے میں... رات 9:15 کے قریب۔ کھڑکی سے دیکھا تو گلی میں حسین صاحب کے گیٹ کے قریب ایک آدمی کھڑا تھا۔ اندھیرا تھا — بجلی کا کھمبا خراب تھا۔ چہرہ صاف نہیں دکھا۔", "expr": "nervous", "score": None}},

    {"id": "pw3_eyewitness", "q": "Did you hear any sounds?",
     "r": {"text": "Yes — at approximately... 9:20 I think... maybe a few minutes after I first looked out... I heard a sound. Like something hard hitting something. Like a thud. I thought — I thought it might be domestic, you know, sometimes there are arguments in houses. I did not call anyone. I went to sleep. I did not know what had happened until my husband told me the next... no, two days later.", "text_ur": "جی... 9:20 کے قریب شاید... ایک زور دار آواز آئی جیسے کوئی سخت چیز کسی سے ٹکرائی۔ میں نے سوچا گھر کا معاملہ ہوگا۔ فون نہیں کیا۔ دو دن بعد پتہ چلا۔", "expr": "nervous", "score": None}},

    {"id": "pw3_eyewitness", "q": "At the identification parade, you said you were 'not fully certain'. Why did you not say nothing at the parade if you were unsure?",
     "r": {"text": "Because... I knew Ahmed Khan. I had seen him many times over the years in the lane — he lives two houses from us. When I saw him at the parade, he looked like the man I saw that night. The build... the height. But it was dark that night and I did not want to say with full certainty when I was not fully certain. I told the officer I was 'tentative'. I was being honest.", "text_ur": "کیونکہ میں احمد خان کو جانتی ہوں — نو سال سے پڑوسی ہیں۔ قد اور جسامت ملتی تھی مگر اندھیرا تھا — میں نے 'احتیاطی' شناخت کی۔ میں ایمانداری سے بتا رہی تھی۔", "expr": "nervous", "score": None}},

    # ── PW4 — Dr. Sohail Raza (firm) ────────────────────────────────────────
    {"id": "pw4_forensic", "q": "Doctor, explain what 'probable match' means in your forensic report.",
     "r": {"text": "In forensic fibre analysis using FTIR spectrometry, a 'probable match' means the fibres are of the same polymer type, the same colour group, and the same morphological structure — diameter, cross-section, and surface texture. It is not a DNA match which is unique to an individual. Fibres can come from manufactured batches that supply many garments. The probability of a random coincidental match from an unrelated garment is, in this case, below 0.1 percent — which I consider highly probative. But I use 'probable' rather than 'certain' because the science requires precision.", "text_ur": "فرانزک ریشے کے تجزیے میں 'ممکنہ مطابقت' کا مطلب ہے کہ ریشے ایک ہی قسم، رنگ، اور ساخت کے ہیں۔ اتفاقی مطابقت کا امکان 0.1 فیصد سے کم ہے — یہ انتہائی قوی شواہد ہے۔", "expr": "firm", "score": None}},

    {"id": "pw4_forensic", "q": "There was an 18-hour gap between when the jacket was collected and when you logged it at PFSA. Could the sample have been tampered with?",
     "r": {"text": "I received the jacket in a sealed, tagged evidence bag — PFSA tag No. 3891 — with the seal intact. The seal was not broken prior to my opening it for analysis. FTIR analysis requires no reagents or processes that could introduce external fibres; it is a non-destructive spectroscopic test. I cannot account for what happened before the bag reached me, but I can state unequivocally that the sample I analysed was in the sealed bag as received. I found no signs of tampering to the seal.", "text_ur": "میں نے بند، مہر بند تھیلے میں جیکٹ موصول کی — مہر سالم تھی۔ FTIR تجزیہ غیر تخریبی ہے۔ تھیلے میں چھیڑ چھاڑ کا کوئی نشان نہیں ملا۔", "expr": "firm", "score": None}},

    {"id": "pw4_forensic", "q": "Could the fibres have come from a carpet at another location rather than the victim's home?",
     "r": {"text": "That is theoretically possible — the same carpet manufacturer may have supplied multiple customers. However, we also matched the dye profile and the specific weave density of the fibres. The combination of polymer type, colour, dye profile, and weave density reduces the probability of an independent source significantly below that 0.1 percent figure. I stand behind the conclusion in my report.", "text_ur": "نظریاتی طور پر ممکن ہے — لیکن ہم نے رنگ کا تجزیہ اور بُنت کی کثافت بھی ملائی۔ تمام عوامل کو ملانے سے اتفاقی مطابقت کا امکان انتہائی کم ہو جاتا ہے۔ میں اپنی رپورٹ پر قائم ہوں۔", "expr": "firm", "score": None}},
]


# ── Objections ───────────────────────────────────────────────────────────────

def objection_system(side):
    return f"""You are Barrister Zara Jehangir, {('defence' if side == 'prosecution' else 'prosecution')} counsel watching {side} counsel examine a witness in State vs. Ahmed Khan.
{CASE_CONTEXT}
Watch for objectionable questions: leading questions, hearsay, speculation, badgering, irrelevance.
Reply ONLY with strict JSON:
{{"objects":<true|false>,"type":"<hearsay|leading|irrelevant|speculation|badgering|none>","text":"<your objection in English — 1 sentence>","text_ur":"<same in Urdu>","judge_ruling":"<sustained|overruled|none>","judge_text":"<judge's ruling — 1 sentence>"}}"""


OBJECTION_EXAMPLES = [
    {"side": "prosecution", "user_arg": "Mrs. Mir, isn't it true that you saw the accused standing at the victim's gate?",
     "r": {"objects": True, "type": "leading", "text": "Objection, My Lord — leading. Counsel is putting the answer in the witness's mouth. She should be asked what she saw, not confirmed in what counsel wishes her to have seen.", "text_ur": "اعتراض، جناب — سوال رہنما ہے۔ گواہ کو بتائیں کہ انہوں نے کیا دیکھا، نہ کہ جو وکیل چاہتے ہیں۔", "judge_ruling": "sustained", "judge_text": "Sustained. Counsel, rephrase the question as an open question — ask what the witness observed."}},

    {"side": "defense", "user_arg": "Doctor, the IO told you the accused was guilty, didn't he — that influenced your post-mortem conclusion?",
     "r": {"objects": True, "type": "speculation", "text": "Objection, My Lord — speculative and without foundation. Counsel is asking the witness to confirm a conversation not established on record and to speculate about its influence on a scientific process.", "text_ur": "اعتراض، جناب — بے بنیاد قیاس آرائی۔ ایسی گفتگو ریکارڈ پر نہیں — گواہ اس پر رائے نہیں دے سکتا۔", "judge_ruling": "sustained", "judge_text": "Sustained. There is no foundation for this question. Establish the factual basis first, counsel, before putting it to the witness."}},

    {"side": "defense", "user_arg": "Officer, would you agree that many innocent people are jailed in Pakistan every year?",
     "r": {"objects": True, "type": "irrelevant", "text": "Objection, My Lord — wholly irrelevant to this case. The question calls for a general sociological observation that has no bearing on whether the accused committed this offence.", "text_ur": "اعتراض، جناب — بالکل غیر متعلق۔ یہ سوال اس مقدمے سے کوئی تعلق نہیں رکھتا۔", "judge_ruling": "sustained", "judge_text": "Sustained. Confine your questions to facts relevant to this case, counsel."}},

    {"side": "prosecution", "user_arg": "Doctor Raza, did ASI Bashir tell you that the accused had been identified by the eyewitness before you received the jacket?",
     "r": {"objects": True, "type": "hearsay", "text": "Objection, My Lord — hearsay. Counsel is attempting to introduce through the forensic witness what the investigating officer allegedly said. ASI Bashir must give that evidence himself.", "text_ur": "اعتراض، جناب — سنی سنائی بات۔ ASI بشیر کی بات فرانزک گواہ کے ذریعے نہیں آ سکتی — یہ ASI کو خود دینی ہوگی۔", "judge_ruling": "sustained", "judge_text": "Sustained. That evidence, if relevant, must come from ASI Bashir directly."}},

    {"side": "prosecution", "user_arg": "Officer, you have been to the crime scene. Tell us everything you know about what happened that night.",
     "r": {"objects": False, "type": "none", "text": "", "text_ur": "", "judge_ruling": "none", "judge_text": ""}},
]


# ── Verdict ──────────────────────────────────────────────────────────────────

def verdict_system(side, burden):
    return f"""You are Justice Syed Abrar Malik delivering the verdict in State vs. Ahmed Khan, Section 302 PPC, Lahore High Court.
{CASE_CONTEXT}
The {side.upper()} counsel has argued this case. The burden of proof is: {burden}.
Weigh all evidence. Deliver a judicial verdict that is reasoned, balanced, and cites Pakistani law.
Reply ONLY with strict JSON:
{{"text":"<formal verdict — 3-5 sentences, citing evidence and law>","text_ur":"<same in Urdu 2-3 sentences>","outcome":"<conviction|acquittal>","expr":"neutral"}}"""


VERDICT_EXAMPLES = [
    {"side": "prosecution", "burden": "beyond reasonable doubt",
     "transcript": "Prosecution led strong forensic evidence, CDR, and motive. Defence challenged chain of custody but could not show actual tampering. Three contradictory Section 161 statements by accused. No credible alibi.",
     "r": {"text": "This Court, having carefully considered all evidence, finds that the prosecution has established the guilt of the accused Ahmed Khan beyond reasonable doubt. The CDR evidence, the forensic trace evidence of EX-4 — whose chain of custody this Court finds adequately explained — the accused's motive, and his three materially contradictory statements form a complete and unbroken circumstantial chain within the meaning of Ghulam Qadir v. State PLD 2008 SC 66. The accused is accordingly convicted under Section 302(b) PPC and is sentenced to imprisonment for life.", "text_ur": "یہ عدالت ملزم احمد خان کو دفعہ 302(ب) کے تحت قصوروار پاتی ہے۔ بالواسطہ شواہد کی مکمل زنجیر ثابت ہوتی ہے — CDR، فرانزک رپورٹ، محرک، اور متضاد بیانات۔ عمر قید کی سزا دی جاتی ہے۔", "outcome": "conviction", "expr": "neutral"}},

    {"side": "defense", "burden": "beyond reasonable doubt",
     "transcript": "Defence effectively challenged: FIR delay unexplained, forensic chain broken (IO could not explain 18-hour gap satisfactorily), CDR evidence is phone location not person location, eyewitness gave only tentative identification.",
     "r": {"text": "This Court has grave reservations about the prosecution's case. The 18-hour gap in the forensic chain of custody has not been satisfactorily explained beyond what the Officer's own admitted case diary correction already casts into doubt. The CDR places a device, not a person, at the location. PW-3's identification was explicitly qualified as tentative. In Muhammad Akhtar v. State 2021 SCMR 1834, the Supreme Court held that even a single break in the circumstantial chain entitles the accused to benefit of doubt. The accused is accordingly acquitted and ordered to be released forthwith.", "text_ur": "حفاظتی سلسلے میں خلا، CDR کی محدودیت، اور غیر یقینی شناخت — یہ معقول شک پیدا کرتے ہیں۔ محمد اختر بمقابلہ ریاست کے اصول کے تحت ملزم کو بری کیا جاتا ہے۔", "outcome": "acquittal", "expr": "neutral"}},

    {"side": "prosecution", "burden": "beyond reasonable doubt",
     "transcript": "Prosecution's case was weak — relied mainly on motive and CDR. Forensic evidence was challenged and witness was tentative. Defence pointed out all gaps effectively.",
     "r": {"text": "The prosecution has failed to establish guilt beyond reasonable doubt. Motive alone cannot sustain a conviction. The CDR evidence places the accused's phone in a wide radius that encompasses much of Model Town — it does not point unerringly to the crime scene. The forensic evidence is qualified as a probable match only, and the chain of custody concerns raised by the defence were not adequately addressed. This Court is not satisfied beyond reasonable doubt. Accordingly, the accused is acquitted.", "text_ur": "استغاثہ معقول شک سے بالاتر جرم ثابت کرنے میں ناکام رہا۔ CDR، فرانزک رپورٹ، اور حفاظتی خلاء — یہ مل کر معقول شک پیدا کرتے ہیں۔ ملزم بری کیا جاتا ہے۔", "outcome": "acquittal", "expr": "neutral"}},
]


# ── Write JSONL ──────────────────────────────────────────────────────────────

def write_jsonl():
    entries = []

    # Opponent
    for ex in OPPONENT_EXAMPLES:
        sys = opponent_system(ex["side"], ex["round"], ex["phase"])
        user = f"[TRANSCRIPT SO FAR: (opening exchange)]\n\n[{ex['side'].upper()} ARGUMENT]: {ex['user_arg']}"
        entries.append({"conversations": [
            {"from": "system", "value": sys},
            {"from": "human", "value": user},
            {"from": "gpt", "value": j(ex["response"])},
        ]})

    # Judge
    for ex in JUDGE_EXAMPLES:
        sys = judge_system(ex["personality"], ex["side"], ex["round"], ex["phase"])
        user = f"[{ex['side'].upper()} COUNSEL SUBMITS]: {ex['user_arg']}"
        entries.append({"conversations": [
            {"from": "system", "value": sys},
            {"from": "human", "value": user},
            {"from": "gpt", "value": j(ex["response"])},
        ]})

    # Witnesses
    for ex in WITNESS_EXAMPLES:
        sys = witness_system(ex["id"])
        entries.append({"conversations": [
            {"from": "system", "value": sys},
            {"from": "human", "value": ex["q"]},
            {"from": "gpt", "value": j(ex["r"])},
        ]})

    # Objections
    for ex in OBJECTION_EXAMPLES:
        sys = objection_system(ex["side"])
        entries.append({"conversations": [
            {"from": "system", "value": sys},
            {"from": "human", "value": f"[{ex['side'].upper()} COUNSEL ASKS WITNESS]: {ex['user_arg']}"},
            {"from": "gpt", "value": j(ex["r"])},
        ]})

    # Verdicts
    for ex in VERDICT_EXAMPLES:
        sys = verdict_system(ex["side"], ex["burden"])
        user = f"[FULL TRIAL TRANSCRIPT SUMMARY]:\n{ex['transcript']}"
        entries.append({"conversations": [
            {"from": "system", "value": sys},
            {"from": "human", "value": user},
            {"from": "gpt", "value": j(ex["r"])},
        ]})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for e in entries:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")

    print(f"Wrote {len(entries)} training examples → {OUT}")
    print("\nBreakdown:")
    print(f"  Opponent: {len(OPPONENT_EXAMPLES)}")
    print(f"  Judge:    {len(JUDGE_EXAMPLES)}")
    print(f"  Witness:  {len(WITNESS_EXAMPLES)}")
    print(f"  Objection:{len(OBJECTION_EXAMPLES)}")
    print(f"  Verdict:  {len(VERDICT_EXAMPLES)}")
    print(f"\nUpload {OUT.name} to Google Drive and run nizam_finetune_colab.ipynb")


if __name__ == "__main__":
    write_jsonl()
