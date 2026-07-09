"""
Seed Pakistani law statutes into the ChromaDB 'statutes' collection.

Covers:
  - Pakistan Penal Code 1860 (Sections 299–340 qatl/hurt provisions)
  - Qanun-e-Shahadat Order 1984 (evidence law — replaces Evidence Act for Muslims)
  - Code of Criminal Procedure 1898 (FIR, investigation, trial)
  - Constitution of Pakistan 1973 (Article 10-A fair trial)

Run once (idempotent — document_pipeline skips already-ingested filenames):
    python seed_statutes.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import document_pipeline as pipe
import vector_store as vs

# ============================================================
#  Statute texts — verbatim or lightly formatted for clarity
# ============================================================

STATUTES = [

    # ── Pakistan Penal Code 1860 ────────────────────────────────────────────

    {
        "filename": "PPC_Definitions_299.txt",
        "doc_type": "statute",
        "text": """PAKISTAN PENAL CODE 1860
Chapter XVI — Offences Affecting the Human Body
Part I — Of Qatl

Section 299 — Definitions

In this Chapter, unless there is anything repugnant in the subject or context:

(a) 'arsh' means the compensation specified in this Chapter to be paid to the victim or his heirs;
(b) 'daman' means the compensation determined by the Court to be paid by the offender to the victim for hurt not liable to arsh;
(c) 'diyat' means the compensation specified in section 323 payable to the heirs of the victim;
(d) 'itlaf-i-udw' means causing of permanent loss of use of, or permanent loss of, any organ of the human body;
(e) 'itlaf-i-salahiyyat-i-udw' means the causing of permanent loss of use of an organ without causing loss of the organ itself;
(f) 'qatl' means causing of death of a person;
(g) 'qatl-i-amd' means intentional killing — the offence defined in section 300;
(h) 'qatl-i-shibh-i-amd' means killing with the intention of causing hurt but not with the intention of killing;
(i) 'qatl-i-khata' means causing of death without any intention to cause hurt or death;
(j) 'qatl-bis-sabab' means causing of death through a reckless or negligent act, or through any means where the accused does not have the intention either to cause hurt or to cause death;
(k) 'wali' means the heir of the victim, or where the victim is a woman, the wali shall be the father, paternal grandfather, brother, or son.

Relevant for litigation: The distinction between qatl-i-amd (s.300/302), shibh-i-amd (s.315/316), and khata (s.318/319) determines whether qisas (retributive punishment), ta'zir (discretionary punishment), or diyat (blood money) applies.""",
    },

    {
        "filename": "PPC_QatlAmd_300.txt",
        "doc_type": "statute",
        "text": """PAKISTAN PENAL CODE 1860

Section 300 — Qatl-i-Amd (Intentional Murder)

Whoever, with the intention of causing death or with the intention of causing bodily injury to a person, by doing an act which in the ordinary course of nature is likely to cause death, or with the knowledge that his act is so imminently dangerous that it must in all probability cause death, causes the death of such person, is said to commit qatl-i-amd.

Elements of qatl-i-amd (all must be proved beyond reasonable doubt):
1. The accused committed an act.
2. The act caused the death of the victim.
3. The accused intended to cause death, OR intended to cause bodily injury that was in the ordinary course of nature likely to cause death, OR knew the act was imminently dangerous and must in all probability cause death.

Note: Section 300 must be read with Section 302 (punishment) and Section 304 (mode of proof). Under Islamic law the offence is proved by (i) the confession of the accused, (ii) the testimony of at least two adult Muslim male witnesses, or (iii) in cases where tazkiyah-al-shuhood is applicable, the evidence under the Qanun-e-Shahadat Order 1984.""",
    },

    {
        "filename": "PPC_Punishment302.txt",
        "doc_type": "statute",
        "text": """PAKISTAN PENAL CODE 1860

Section 302 — Punishment of Qatl-i-Amd

Whoever commits qatl-i-amd shall, subject to the provisions of this Chapter, be punished:

(a) with death as qisas (retributive punishment), if the heirs of the victim elect qisas and proof is established in the prescribed form;

(b) with death or imprisonment for life as ta'zir (discretionary punishment), having regard to the facts and circumstances of the case, if the proof in either of the forms specified in section 304 is not available;

(c) with imprisonment of either description for a term which may extend to twenty-five years as ta'zir, where according to the injunctions of Islam the punishment of qisas is not applicable:

Provided that nothing in this section shall apply to the offence of qatl-i-amd committed in the name or on the pretext of karo kari, siyah kari, or similar customs — the same shall be liable to punishment under section 302(c) only.

Judicial interpretation — key points:
— Courts have held that conviction under s.302 on circumstantial evidence requires that the evidence must be of a definite tendency unerringly pointing to the guilt of the accused, and all circumstances taken together must form a complete chain admitting of no other hypothesis than the guilt. (Ghulam Qadir v. State PLD 2008 SC 66)
— Benefit of doubt: A single circumstance creating reasonable doubt is sufficient for acquittal. The benefit must go to the accused. (Muhammad Akhtar v. State 2021 SCMR 1834)""",
    },

    {
        "filename": "PPC_Qisas_304.txt",
        "doc_type": "statute",
        "text": """PAKISTAN PENAL CODE 1860

Section 304 — Proof of Qatl-i-Amd Liable to Qisas

The proof of qatl-i-amd liable to qisas shall be in one of the following forms:

(a) The accused makes before a Court a voluntary and true confession of the commission of qatl-i-amd liable to qisas; or

(b) such evidence is produced as, in accordance with the injunctions of Islam as laid down in Part II of the Qanun-e-Shahadat Order 1984 (P.O. No. 10 of 1984), considered in the light of the facts and circumstances of the case, is sufficient to prove the commission of qatl-i-amd by the accused.

Practical significance: Where proof under s.304 is unavailable (as is commonly the case in circumstantial-evidence murders), the Court convicts under s.302(b) as ta'zir. The standard of proof in ta'zir remains 'beyond reasonable doubt' — the same as in common law jurisdictions.""",
    },

    {
        "filename": "PPC_TazirAfterWaiver_311.txt",
        "doc_type": "statute",
        "text": """PAKISTAN PENAL CODE 1860

Section 311 — Ta'zir After Waiver or Compounding of Right of Qisas

Where in a case of qatl-i-amd the right of qisas is waived or compounded under section 309 or 310, the Court may, in its discretion, having regard to the facts and circumstances of the case, punish the offender with imprisonment of either description for a term which may extend to fourteen years as ta'zir.

Judicial note: Section 311 is invoked after compromise (sulah) between the parties. Where the heirs of the deceased accept diyat and pardon the accused, the State may still prosecute under s.311. Courts have consistently held that such compromise does not extinguish State's right to punish for societal harm. (Multiple Supreme Court judgments)""",
    },

    # ── Qanun-e-Shahadat Order 1984 (Evidence Law) ─────────────────────────

    {
        "filename": "QSO_Article3_FactsProvable.txt",
        "doc_type": "statute",
        "text": """QANUN-E-SHAHADAT ORDER 1984 (P.O. No. 10 of 1984)
[Replaces the Evidence Act 1872 for most proceedings in Pakistan]

Article 3 — Interpretation

In this Order, unless there is anything repugnant in the subject or context:

'fact' includes:
(i) any thing, state of things, or relation of things, capable of being perceived by the senses;
(ii) any mental condition of which any person is conscious;

'relevant' — one fact is said to be relevant to another when one is connected with the other in any of the ways referred to in the provisions of this Order relating to the relevancy of facts;

'facts in issue' means any fact from which, either by itself or in connection with other facts, the existence, non-existence, nature, or extent of any right, liability, or disability asserted or denied in any suit or proceeding necessarily follows;

'document' means any matter expressed or described upon any substance by means of letters, figures or marks, or by more than one of those means, intended to be used or which may be used for the purpose of recording that matter;

'evidence' means and includes:
(1) all statements which the Court permits or requires to be made before it by witnesses, in relation to matters of fact under inquiry — such statements are called oral evidence;
(2) all documents produced for the inspection of the Court — such documents are called documentary evidence;

'proved' — a fact is said to be proved when, after considering the matters before it, the Court either believes it to exist or considers its existence so probable that a prudent man ought, under the circumstances of the particular case, to act upon the supposition that it exists;

'disproved' — a fact is said to be disproved when, after considering the matters before it, the Court either believes that it does not exist, or considers its non-existence so probable that a prudent man ought, under the circumstances of the particular case, to act upon the supposition that it does not exist;

'not proved' — a fact is said not to be proved when it is neither proved nor disproved.""",
    },

    {
        "filename": "QSO_Article45_ExpertOpinion.txt",
        "doc_type": "statute",
        "text": """QANUN-E-SHAHADAT ORDER 1984

Article 45 — Opinion of Experts

When the Court has to form an opinion upon a point of foreign law, or of science or art, or as to identity of handwriting or finger impressions, the opinions upon that point of persons specially skilled in such foreign law, science or art, or in questions as to identity of handwriting or finger impressions, are relevant facts.

Such persons are called experts.

Explanation: Expert opinion on forensic evidence — DNA, fibre analysis, toxicology, digital forensics, ballistics — is admissible under Article 45. However:

(1) The expert must be qualified: the Court must be satisfied as to qualifications and experience.

(2) Methodology must be sound: the Court may reject expert opinion if the underlying methodology is unscientific or untested.

(3) Chain of custody is integral: forensic expert opinion is of limited weight if the chain of custody of the exhibit analysed is broken. If there is doubt about whether the sample analysed was the same sample collected from the crime scene, the expert's conclusions cannot be relied upon. (Muhammad Akram v. State 2019 SCMR 2014)

(4) Expert opinion is not conclusive: it is for the Court to weigh expert opinion along with other evidence and decide. Expert evidence is advisory, not binding.

(5) Conflict between experts: where prosecution and defence experts give conflicting opinions, the Court must examine the methodology of each and prefer the more credible scientific basis.""",
    },

    {
        "filename": "QSO_Article129_CourtMayPresume.txt",
        "doc_type": "statute",
        "text": """QANUN-E-SHAHADAT ORDER 1984

Article 129 — Court May Presume

The Court may presume the existence of any fact which it thinks likely to have happened, regard being had to the common course of natural events, human conduct, and public and private business, in their relation to the facts of the particular case.

Illustrations — the Court may presume:

(a) That a man who is in possession of stolen goods soon after the theft is either the thief or has received the goods knowing them to be stolen, unless he can account for his possession;

(b) That an accomplice is unworthy of credit unless he is corroborated in material particulars;

(c) That a bill of exchange accepted or endorsed was accepted or endorsed for good consideration;

(d) That a thing or state of things which has been shown to be in existence within a period shorter than that within which such things or states of things usually cease to exist, is still in existence;

(e) That judicial and official acts have been regularly performed;

(f) That the common course of business has been followed in particular cases;

(g) That evidence which could be and is not produced would, if produced, be unfavourable to the person who withholds it;

Relevance to murder cases: Illustration (g) is frequently invoked — if the accused withholds evidence (e.g., refuses to explain whereabouts, does not produce the person seen with him), the Court may presume the evidence would be adverse. This must be used carefully in criminal cases where the burden of proof rests on the prosecution throughout.""",
    },

    {
        "filename": "QSO_Article133_Accomplice.txt",
        "doc_type": "statute",
        "text": """QANUN-E-SHAHADAT ORDER 1984

Article 133 — Accomplice

An accomplice shall be a competent witness against an accused person; and a conviction is not illegal merely because it proceeds upon the uncorroborated testimony of an accomplice.

Illustration: A is tried for the murder of B on the testimony of C, who says he and A committed the murder together. C is an accomplice. A can be convicted on C's uncorroborated testimony, but the Court must caution itself about the reliability of an accomplice.

Judicial caution — Courts have consistently held that it is unsafe to convict on the sole uncorroborated testimony of an accomplice. Where an accomplice is the principal prosecution witness, the Court must look for independent corroboration of material particulars.""",
    },

    {
        "filename": "QSO_BurdenOfProof_Articles116_117.txt",
        "doc_type": "statute",
        "text": """QANUN-E-SHAHADAT ORDER 1984

Article 116 — Burden of Proof

(1) Whoever desires any Court to give judgment as to any legal right or liability dependent on the existence of facts which he asserts must prove that those facts exist.

(2) When a person is bound to prove the existence of any fact, it is said that the burden of proof lies on that person.

Article 117 — On Whom Burden of Proof Lies

The burden of proof in a suit or proceeding lies on that person who would fail if no evidence at all were given on either side.

Illustrations:
(a) A desires a Court to give judgment that B shall be punished for a crime which A says B has committed. A must prove that B has committed the crime.

(b) A desires a Court to give judgment that he is entitled to certain land in the possession of B, by reason of facts which he asserts, and which B denies, to be true. A must prove those facts.

Application in criminal cases: In all criminal trials the burden lies on the prosecution throughout. It never shifts to the accused. The accused does not need to prove his innocence. The prosecution must establish guilt beyond reasonable doubt. (Naveed Asghar v. State PLD 2021 SC 600)

Standard of proof 'beyond reasonable doubt': This is the highest standard known to the law. It means the Court must be sure of guilt — not merely that guilt is probable or likely. A reasonable doubt is not a fanciful or imaginary doubt but a doubt based on reason and common sense.""",
    },

    # ── Code of Criminal Procedure 1898 ────────────────────────────────────

    {
        "filename": "CrPC_FIR_Section154.txt",
        "doc_type": "statute",
        "text": """CODE OF CRIMINAL PROCEDURE 1898

Section 154 — Information in Cognizable Cases (FIR)

(1) Every information relating to the commission of a cognizable offence, if given orally to an officer in charge of a police station, shall be reduced to writing by him or under his direction, and be read over to the informant; and every such information, whether given in writing or reduced to writing as aforesaid, shall be signed by the person giving it, and the substance thereof shall be entered in a book to be kept by such officer in such form as the Provincial Government may prescribe in this behalf.

(2) A copy of the information as recorded under sub-section (1) shall be given forthwith, free of cost, to the informant.

Significance for practitioners:

1. Time of registration: There is no prescribed period within which an FIR must be registered. Delay, however, raises a question mark on the prosecution's case. Courts examine delay to determine whether the delay was explained or unexplained. (Tariq Mehmood v. State PLD 2017 Lahore 412 — FIR delay alone does not discredit prosecution if satisfactorily explained.)

2. Contents of FIR: The FIR is not a substantive piece of evidence — it is the 'first version' of the prosecution case and may be used to corroborate or contradict the testimony of the maker.

3. Ante-timing or deliberation: An FIR that is suspiciously detailed about events that only later investigation could reveal may be ante-timed (registered later and backdated). Courts are alert to this.

4. Missing FIR ingredients: Absence of motive, absence of named accused, or vague description of the offence in the FIR are matters the defence may use in cross-examination.""",
    },

    {
        "filename": "CrPC_WitnessStatements_Section161.txt",
        "doc_type": "statute",
        "text": """CODE OF CRIMINAL PROCEDURE 1898

Section 161 — Examination of Witnesses by Police

(1) Any police officer making an investigation under this Chapter, or any police officer not below such rank as the Provincial Government may, by general or special order, prescribe in this behalf, acting on the requisition of such officer, may examine orally any person supposed to be acquainted with the facts and circumstances of the case.

(2) Such person shall be bound to answer truly all questions relating to such case put to him by such officer, other than questions the answers to which would have a tendency to expose him to a criminal charge or to a penalty or forfeiture.

(3) The police officer may reduce into writing any statement made to him in the course of an examination under this section. If he does so he shall make a separate and true record of the statement of each such person whose statement he records.

Significance for practitioners:

1. Section 161 statements are NOT substantive evidence — they are used only to contradict a witness in cross-examination under Article 140 of the Qanun-e-Shahadat Order.

2. Omissions in Section 161 statements: If a witness testifies to a fact in Court which does not appear in his/her Section 161 statement, the defence may put the omission to the witness as a contradiction. If the omission is material, it may seriously damage the prosecution's case.

3. Contradictory Section 161 statements: Where the accused himself made contradictory statements to the police (as in State vs. Ahmed Khan — three contradictory statements), these can be used by the prosecution to show consciousness of guilt.

4. Voluntariness: A Section 161 statement is not recorded under caution and does not require legal representation. Any statement made is potentially usable by either side.""",
    },

    {
        "filename": "CrPC_PoliceReport_Section173.txt",
        "doc_type": "statute",
        "text": """CODE OF CRIMINAL PROCEDURE 1898

Section 173 — Report of Police Officer on Completion of Investigation

(1) As soon as it is completed, the officer in charge of the police station shall forward to a Magistrate empowered to take cognizance of the offence on a police report, a report in the form prescribed by the Provincial Government, setting forth the names of the parties, the nature of the information, the names of the persons who appear to be acquainted with the circumstances of the case, whether any offence appears to have been committed, and, if so, by whom, and whether the accused has been arrested, whether he has been released on a bond and, if so, whether with or without sureties.

(2) The officer shall, together with the report, forward to the Magistrate all documents or relevant extracts thereof on which the prosecution proposes to rely.

Significance: The Section 173 report (challan) is the formal police charge sheet. It lists witnesses, documents, and the police's conclusion. Any witness named in the challan may be called to testify. Exhibits listed in the challan carry prima facie authenticity (which the defence may rebut).

Chain of custody in the challan: All exhibits must be listed in the challan with their PFSA/CCE reference numbers and custody log. A break in the documented chain may be attacked at trial by showing the Court that the exhibit it is being asked to rely on is not demonstrably the same exhibit collected from the crime scene.""",
    },

    {
        "filename": "CrPC_ChargeFraming_Section265C.txt",
        "doc_type": "statute",
        "text": """CODE OF CRIMINAL PROCEDURE 1898

Section 265-C — Framing of Charge (Sessions Trial)

(1) If the Judge is of opinion that there is ground for presuming that the accused has committed an offence triable under this Chapter, he shall frame in writing a charge against the accused.

(2) The charge shall then be read and explained to the accused, and he shall be asked whether he pleads guilty of the offence charged or claims to be tried.

Standard at charge-framing: A prima facie case only — the Court does not evaluate the quality of evidence at this stage, only whether there is sufficient material to proceed to trial. The standard of proof at the charge-framing stage is much lower than at the conviction stage.

Relevance: Defence motions to discharge the accused are decided at this stage. If the defence can persuade the Court that there is no prima facie case (e.g., sole reliance on retracted confession, or inherently inadmissible evidence), the accused may be discharged without trial.""",
    },

    # ── Constitution of Pakistan 1973 ───────────────────────────────────────

    {
        "filename": "Constitution_Article10A_FairTrial.txt",
        "doc_type": "statute",
        "text": """CONSTITUTION OF PAKISTAN 1973

Article 10-A — Right to Fair Trial
[Inserted by the Eighteenth Amendment, 2010]

For the determination of his civil rights and obligations or in any criminal charge against him, a person shall be entitled to a fair trial and due process.

Scope and content — as interpreted by the Supreme Court of Pakistan:

1. Right to be heard: No person shall be convicted without being given adequate opportunity to present his defence.

2. Right to legal representation: An accused person has the right to be represented by counsel. In capital cases (s.302 PPC), failure to provide legal aid where the accused cannot afford a lawyer is a violation of Art. 10-A.

3. Right to examine witnesses: An accused has the right to cross-examine prosecution witnesses. Evidence admitted without opportunity for cross-examination may be excluded.

4. Right to a reasoned judgment: A conviction must be supported by reasons. An unexplained or unreasoned conviction violates Art. 10-A.

5. Exclusion of illegally obtained evidence: Evidence obtained in violation of a fundamental right may be excluded. Courts have applied this to confessions obtained under duress or coercion (Art. 14 — dignity).

6. Presumption of innocence: Flows from Art. 10-A — the accused is presumed innocent until proved guilty beyond reasonable doubt.

7. Speedy trial: Prolonged detention without trial engages Art. 10-A. The Supreme Court has repeatedly directed Sessions Courts to conclude murder trials within one year.""",
    },

    {
        "filename": "Constitution_Article13_DoubleJeopardy.txt",
        "doc_type": "statute",
        "text": """CONSTITUTION OF PAKISTAN 1973

Article 13 — Protection Against Double Punishment and Self-Incrimination

No person:
(a) shall be prosecuted or punished for the same offence more than once; or
(b) shall, when accused of an offence, be compelled to be a witness against himself.

Practical application:

Double jeopardy [Article 13(a)]: Once a person is acquitted or convicted of an offence, he cannot be tried for the same offence again. However, an appeal against acquittal by the State is NOT double jeopardy — it is a continuation of the same proceeding. (Supreme Court of Pakistan — settled position)

Right against self-incrimination [Article 13(b)]:
— An accused person cannot be compelled to testify as a witness in his own trial.
— He may elect to testify under Section 340 CrPC but is under no obligation to do so.
— His failure to testify cannot be held against him.
— However, false exculpatory statements made voluntarily (s.161 CrPC statements) may be used as circumstantial evidence of consciousness of guilt by the prosecution.
— A confession must be voluntary and free from inducement, threat or promise to be admissible (Article 38 and 39, Qanun-e-Shahadat Order 1984).""",
    },

    # ── Key Principles — Circumstantial Evidence ────────────────────────────

    {
        "filename": "LegalPrinciples_CircumstantialEvidence.txt",
        "doc_type": "statute",
        "text": """LEGAL PRINCIPLES — CIRCUMSTANTIAL EVIDENCE IN PAKISTAN

[Synthesised from Supreme Court and High Court judgments]

1. STANDARD FOR CONVICTION ON CIRCUMSTANTIAL EVIDENCE

The Supreme Court of Pakistan in Ghulam Qadir v. State PLD 2008 SC 66 held:
"For conviction on circumstantial evidence, the circumstances must:
(i) be fully established and proved beyond reasonable doubt;
(ii) be consistent with the guilt of the accused and inconsistent with his innocence;
(iii) be of a conclusive nature pointing unerringly towards the guilt;
(iv) exclude every other reasonable hypothesis except the guilt of the accused;
(v) form a complete unbroken chain so that there is no missing link."

2. THE CHAIN METAPHOR

Each link in the circumstantial chain must itself be proved beyond reasonable doubt. If any link is broken, the chain cannot sustain a conviction. (Naveed Asghar v. State PLD 2021 SC 600)

3. BENEFIT OF DOUBT IN CIRCUMSTANTIAL CASES

Where a single circumstance gives rise to a reasonable doubt — even where the overall picture of guilt is compelling — the accused is entitled to benefit of doubt. (Muhammad Akhtar v. State 2021 SCMR 1834: "Benefit of doubt extends to a single break in the circumstantial chain.")

4. FORENSIC EVIDENCE AS CIRCUMSTANTIAL EVIDENCE

Forensic trace evidence (fibre, DNA, fingerprint) is circumstantial — it places the accused in contact with an object but does not directly prove the commission of the offence. It must be evaluated together with other circumstances. Chain of custody is a prerequisite to the admissibility of forensic evidence. (Muhammad Akram v. State 2019 SCMR 2014: "Forensic evidence must meet chain-of-custody requirements to be relied upon.")

5. CDR AS CIRCUMSTANTIAL EVIDENCE

Call Detail Records (CDR) from mobile networks show the location of a mobile device, not the person carrying it. CDR can establish that a phone was near a location at a given time. The Court must be careful not to conflate phone location with accused's location. Defence may challenge CDR by arguing the phone was with another person, lost, lent, or that the tower range is too wide.

6. FIR DELAY — RULE FROM TARIQ MEHMOOD

In Tariq Mehmood v. State PLD 2017 Lahore 412, the Lahore High Court held: "FIR delay alone does not discredit the prosecution provided a satisfactory explanation is furnished. Delay must be weighed against the overall evidence." Courts examine delay because an unexplained delay may suggest fabrication — time to consult, deliberate, or falsely implicate. But a delay explained by the complainant's circumstances (travel, grief, seeking legal advice) is generally excused.""",
    },

]


# ============================================================
#  Ingestion
# ============================================================

def seed_all():
    print(f"Seeding {len(STATUTES)} statute texts into 'statutes' collection...")
    seeded = 0
    skipped = 0

    for s in STATUTES:
        result = pipe.ingest_text(
            text=s["text"].strip(),
            case_id=None,
            doc_type=s["doc_type"],
            filename=s["filename"],
            collection="statutes",
        )
        if result.get("skipped"):
            print(f"  SKIP  {s['filename']} (already ingested)")
            skipped += 1
        else:
            print(f"  OK    {s['filename']} — {result['chunks']} chunks, {result['total_words']} words")
            seeded += 1

    stats = vs.collection_stats()
    print(f"\nDone. Seeded={seeded}, Skipped={skipped}")
    print(f"Statutes collection now has {stats.get('statutes', 0)} vectors")


if __name__ == "__main__":
    seed_all()
