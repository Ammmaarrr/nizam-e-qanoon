import '../models/models.dart';

const List<CaseSummary> kCases = [
  CaseSummary(
    id: 'c1', icon: '⚖️',
    title: 'State vs. Ahmed Khan', titleUr: 'ریاست بمقابلہ احمد خان',
    kindUr: 'جنائی مقدمہ', category: 'Criminal', catKey: 'criminal',
    difficulty: 'Advanced',
    desc: 'Murder charge under PPC Section 302. Circumstantial evidence, no eyewitness.',
    descUr: 'دفعہ ۳۰۲ کے تحت قتل کا الزام۔ بالواسطہ شواہد، کوئی عینی گواہ نہیں۔',
    playable: true,
  ),
  CaseSummary(
    id: 'c2', icon: '🕊️',
    title: 'Fatima Bibi vs. Rashid Ali', titleUr: 'فاطمہ بی بی بمقابلہ راشد علی',
    kindUr: 'خاندانی مقدمہ', category: 'Family', catKey: 'family',
    difficulty: 'Beginner',
    desc: 'Wife seeks Khula under DMMA 1939 citing cruelty and non-maintenance.',
    descUr: 'بیوی ظلم اور عدم کفالت کی بنا پر خلع کی طالب ہے۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c3', icon: '🏠',
    title: 'Aslam vs. Property Dealer', titleUr: 'اسلم بمقابلہ پراپرٹی ڈیلر',
    kindUr: 'دیوانی مقدمہ', category: 'Civil', catKey: 'civil',
    difficulty: 'Intermediate',
    desc: 'Tenant illegally evicted. Seeks possession under Specific Relief Act.',
    descUr: 'کرایہ دار کو غیر قانونی طور پر بے دخل کیا گیا۔ قبضے کا دعویٰ۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c4', icon: '📜',
    title: 'Habeas Corpus Petition', titleUr: 'درخواست برائے حبسِ بیجا',
    kindUr: 'آئینی مقدمہ', category: 'Constitutional', catKey: 'constitution',
    difficulty: 'Advanced',
    desc: 'Citizen detained 5 days without FIR. Family challenges under Article 199.',
    descUr: 'شہری ۵ دن بغیر ایف آئی آر کے زیرِ حراست۔ دفعہ ۱۹۹ کے تحت چیلنج۔',
    playable: false,
  ),
  CaseSummary(
    id: 'c5', icon: '🛠️',
    title: 'Worker vs. Factory', titleUr: 'مزدور بمقابلہ فیکٹری',
    kindUr: 'محنت کش مقدمہ', category: 'Labour', catKey: 'labour',
    difficulty: 'Intermediate',
    desc: 'Wrongful termination after 12 years. No notice, no hearing.',
    descUr: 'بارہ سال بعد ناجائز برطرفی۔ نہ نوٹس، نہ سماعت۔',
    playable: false,
  ),
];

// ============================================================
//  Case 1 — State vs. Ahmed Khan (full content)
// ============================================================

const CaseDetail kCase1 = CaseDetail(
  id: 'c1',
  courtHeader: CourtHeader(
    'IN THE HIGH COURT OF LAHORE',
    'CRIMINAL APPELLATE JURISDICTION',
    'Criminal Appeal No. 247/2026',
  ),
  burdenOfProof: 'beyond reasonable doubt',
  burdenOfProofUr: 'معقول شک سے بالاتر',
  factsSummary:
      'On the night of 14 March 2025, Mr. Akbar Hussain was found dead at his residence in Model Town, Lahore, from a single fatal blow. The accused, Ahmed Khan — a neighbour locked in a long-running property dispute with the deceased — was arrested 36 hours later. There were no eyewitnesses. The prosecution\'s case rests entirely on circumstantial evidence: motive, mobile-location records, and forensic traces.',
  factsSummaryUr:
      '۱۴ مارچ ۲۰۲۵ کی رات، اکبر حسین اپنی رہائش گاہ ماڈل ٹاؤن، لاہور میں ایک مہلک ضرب سے مردہ پائے گئے۔ ملزم احمد خان کو ۳۶ گھنٹے بعد گرفتار کیا گیا۔ کوئی عینی گواہ نہیں تھا۔',
  timeline: [
    TimelineEvent('2016', 'Property boundary dispute begins between the accused and the deceased.'),
    TimelineEvent('14 Mar 2025, ~10 PM', 'Estimated window of death per the post-mortem report (EX-2).'),
    TimelineEvent('15 Mar 2025', 'FIR No. 47/2025 registered — a delay of approximately 36 hours (EX-1).'),
    TimelineEvent('16 Mar 2025', 'Accused arrested; mobile CDR records seized (EX-3).'),
    TimelineEvent('20 Mar 2025', 'PFSA forensic report submitted — sample logged 18hrs post-collection (EX-4).'),
  ],
  parties: [
    Party('The Accused', 'Ahmed Khan', 'Neighbour of the deceased; defendant.'),
    Party('The Deceased', 'Akbar Hussain', 'Victim, found dead at his residence.'),
    Party('Prosecution', 'The State', 'Represented by Barrister Zara Jehangir.'),
    Party('Presiding', 'Justice Khalil-ur-Rahman Malik', 'On the Bench.'),
  ],
  law: [
    Statute('Pakistan Penal Code 1860', 'S. 302',
        'Punishment of qatl-i-amd (intentional murder) — death or imprisonment for life as ta\'zir.'),
    Statute('Qanun-e-Shahadat Order 1984', 'Art. 8',
        'Conduct of an accused, previous or subsequent, relevant to the fact in issue.'),
    Statute('Code of Criminal Procedure 1898', 'S. 161',
        'Examination of witnesses by police; recording of statements during investigation.'),
    Statute('Code of Criminal Procedure 1898', 'S. 154',
        'Information in cognizable cases — basis of the First Information Report (FIR).'),
    Statute('Punjab Forensic Science Agency Act 2007', '—',
        'Governs the chain of custody and admissibility of forensic evidence.'),
  ],
  evidence: [
    Evidence('EX-3: Mobile CDR placing accused\'s device within 2 km of the scene.', 'Documentary', 'Strong'),
    Evidence('EX-4: PFSA forensic report — trace evidence linking accused to the scene.', 'Physical', 'Strong'),
    Evidence('Testimony of PW-3, who saw the accused in the vicinity.', 'Testimonial', 'Moderate'),
    Evidence('Documented 9-year property dispute establishing motive.', 'Documentary', 'Moderate'),
    Evidence('Accused\'s three contradictory statements under S. 161 CrPC.', 'Testimonial', 'Moderate'),
    Evidence('EX-1: 36-hour delay in FIR registration (defence point).', 'Documentary', 'Weak'),
  ],
  strategy: [
    'Focus on the lack of any direct eyewitness testimony — the entire case is circumstantial. (Ref: Ghulam Qadir v. State, PLD 2008 SC 66)',
    'Press the Naveed Asghar principle: circumstantial evidence must form a single, unbroken chain pointing only to the accused. (PLD 2021 SC 600)',
    'Attack the chain of custody of EX-4 (forensic sample) under PFSA Act 2007 — not the science, the 18-hour logging gap.',
    'Exploit the 36-hour FIR delay (EX-1), but be ready for the rebuttal that delay alone does not discredit the prosecution.',
    'Tender EX-4 and challenge Dr. Raza on the custody gap during cross-examination.',
  ],
  keyPrecedents: [
    'Ghulam Qadir v. State, PLD 2008 SC 66',
    'Naveed Asghar v. State, PLD 2021 SC 600',
    'Tariq Mehmood v. State, PLD 2017 Lahore 412',
    'Muhammad Akram v. State, 2019 SCMR 2014',
    'Muhammad Akhtar v. State, 2021 SCMR 1834',
  ],
  exhibits: [
    Exhibit(
      id: 'EX-1',
      name: 'FIR No. 47/2025',
      type: 'FIR',
      dateLogged: '15 March 2025',
      content:
          'FIRST INFORMATION REPORT\nFIR No. 47/2025\nPolice Station: Model Town, Lahore\nDate: 15 March 2025, 08:30 AM\n\nComplainant: Tariq Hussain (brother of deceased)\nAccused: Ahmed Khan, s/o Bashir Khan, resident of 12-B Model Town\n\nStatement of complainant: On the night of 14 March 2025, my brother Akbar Hussain was found dead at his residence. The accused Ahmed Khan has a longstanding property dispute with my brother. I suspect him of committing this crime.\n\nNote: FIR registered approximately 36 hours after estimated time of death.',
      contentUr: 'ایف آئی آر نمبر ۴۷/۲۰۲۵ — تھانہ ماڈل ٹاؤن لاہور — ۱۵ مارچ ۲۰۲۵ — موت کے تقریباً ۳۶ گھنٹے بعد درج کی گئی۔',
    ),
    Exhibit(
      id: 'EX-2',
      name: 'Post-Mortem Report',
      type: 'Medical',
      dateLogged: '15 March 2025',
      content:
          'POST-MORTEM EXAMINATION REPORT\nDHS Lahore — Case No. PM/2025/0847\nDeceased: Akbar Hussain, male, approx. 55 years\nDate of examination: 15 March 2025, 10:00 AM\n\nCause of death: Single blunt-force trauma to the posterior cranium. Haemorrhagic contusion consistent with a blunt object (approximately 8cm diameter).\n\nEstimated time of death: Between 9:00 PM and 11:00 PM on 14 March 2025.\n\nFindings: No defensive wounds. No sign of struggle. Death was rapid. Toxicology: negative.',
      contentUr: 'پوسٹ مارٹم رپورٹ — اکبر حسین — وفات کا وقت: ۱۴ مارچ ۲۰۲۵، رات ۹ سے ۱۱ بجے — وجہ: سر کے پچھلے حصے پر بھاری چیز کی ضرب۔',
    ),
    Exhibit(
      id: 'EX-3',
      name: 'CDR Records — Ahmed Khan',
      type: 'Documentary',
      dateLogged: '16 March 2025',
      content:
          'CALL DETAIL RECORDS — EXTRACTED BY PTA\nSubscriber: Ahmed Khan — CNIC: 35202-XXXXXXX-X\nPeriod: 14 March 2025, 08:00 PM – 11:30 PM\n\nTime       Cell Tower         Location (approx.)\n20:12      MT-07              Model Town, Lahore (~1.8 km from scene)\n20:45      MT-07              Model Town, Lahore (~1.8 km from scene)\n21:03      MT-05              Model Town, Lahore (~0.9 km from scene)\n21:17      MT-05              Model Town, Lahore (~1.1 km from scene)\n22:04      MT-09              Gulberg, Lahore (~4.2 km from scene)\n22:31      MT-09              Gulberg, Lahore\n\nNote: Device connected to towers within 2 km of scene between 9:00–10:00 PM.',
      contentUr: 'سی ڈی آر ریکارڈ — احمد خان — ۱۴ مارچ ۲۰۲۵ — رات ۹ سے ۱۰ بجے تک موبائل ٹاور جائے وقوعہ سے ۲ کلومیٹر کے اندر تھا۔',
    ),
    Exhibit(
      id: 'EX-4',
      name: 'PFSA Forensic Report',
      type: 'Forensic',
      dateLogged: '20 March 2025',
      content:
          'PUNJAB FORENSIC SCIENCE AGENCY\nForensic Biology Report No. FB/2025/1204\nCase: State vs. Ahmed Khan\nAnalyst: Dr. Sohail Raza\n\nSAMPLE: Fibre samples collected from scene — 15 March 2025, 02:00 AM\nLOGGED INTO PFSA CUSTODY: 15 March 2025, 08:10 PM  [★ 18-hour gap]\n\nFINDINGS: Trace fibres recovered from the scene are consistent with fibres from a shirt seized from the accused. Probability of random match: <0.1%.\n\nConclusion: Forensic evidence supports presence of accused at scene.\n\nNote: Sample integrity maintained throughout analysis. Chain-of-custody form attached (Form PFSA/CC-7).',
      contentUr: 'پی ایف ایس اے فرانزک رپورٹ — نمبر FB/2025/1204 — نمونہ جمع: ۱۵ مارچ ۲۰۲۵ رات ۲ بجے — PFSA میں داخل: شام ۸:۱۰ بجے (۱۸ گھنٹے کا فرق) — نتیجہ: ریشے ملزم کی قمیض سے مطابقت رکھتے ہیں۔',
    ),
  ],
  appealGrounds: [
    AppealGround(
      id: 'ag1',
      title: 'Unsafe conviction on circumstantial evidence',
      description: 'The trial court convicted on purely circumstantial evidence without applying the Naveed Asghar standard (PLD 2021 SC 600) — that each link in the chain must be proved beyond reasonable doubt and the chain must point exclusively to the accused.',
    ),
    AppealGround(
      id: 'ag2',
      title: 'Inadmissible forensic evidence (EX-4)',
      description: 'EX-4 (PFSA report) is inadmissible due to an 18-hour break in the chain of custody, violating PFSA Act 2007. The trial court erred in law by admitting it without requiring the prosecution to account for the gap.',
    ),
    AppealGround(
      id: 'ag3',
      title: 'Failure to consider FIR delay',
      description: 'The 36-hour delay in FIR registration (EX-1) raises a presumption of deliberate implication. The trial court failed to give adequate weight to this delay in assessing prosecution credibility.',
    ),
    AppealGround(
      id: 'ag4',
      title: 'No independent corroboration of CDR evidence',
      description: 'CDR records (EX-3) place the phone in the vicinity — not the accused. The trial court conflated phone location with physical presence without independent corroboration, which is a material error of law.',
    ),
  ],
  witnesses: [
    WitnessProfile(
      id: 'pw1_doctor',
      name: 'Dr. Tariq Mehmood',
      designation: 'Forensic Pathologist, Services Hospital',
      nameUr: 'ڈاکٹر طارق محمود',
      designationUr: 'فرانزک پیتھالوجسٹ، سروسز ہسپتال',
      forSide: 'prosecution',
      personality: WitnessPersonality.cooperative,
    ),
    WitnessProfile(
      id: 'pw2_io',
      name: 'ASI Ahmed Bashir',
      designation: 'Investigating Officer, Model Town Police',
      nameUr: 'اے ایس آئی احمد بشیر',
      designationUr: 'تفتیشی افسر، ماڈل ٹاؤن پولیس',
      forSide: 'prosecution',
      personality: WitnessPersonality.defensive,
    ),
    WitnessProfile(
      id: 'pw3_eyewitness',
      name: 'Sana Mir',
      designation: 'Eyewitness — Resident, Model Town',
      nameUr: 'ثنا میر',
      designationUr: 'عینی گواہ — مکین، ماڈل ٹاؤن',
      forSide: 'prosecution',
      personality: WitnessPersonality.nervous,
    ),
    WitnessProfile(
      id: 'pw4_forensic',
      name: 'Dr. Sohail Raza',
      designation: 'Sr. Scientific Officer, PFSA',
      nameUr: 'ڈاکٹر سہیل رضا',
      designationUr: 'سینئر سائنسی افسر، پی ایف ایس اے',
      forSide: 'prosecution',
      personality: WitnessPersonality.firm,
    ),
  ],
);

// ============================================================
//  Round definitions
// ============================================================

const List<RoundDef> kRounds = [
  RoundDef(1, 'Opening Statements', 'ابتدائی بیانات', 'opening'),
  RoundDef(2, 'Substantive Arguments', 'بنیادی دلائل', 'substantive'),
  RoundDef(3, 'Arguments & Judicial Probing', 'دلائل و عدالتی استفسار', 'probing'),
  RoundDef(4, 'Witness Examination', 'گواہ کی جانچ', 'cross'),
  RoundDef(5, 'Closing Statements', 'اختتامی بیانات', 'closing'),
];

const List<RoundDef> kAppealRounds = [
  RoundDef(1, 'Grounds of Appeal', 'اپیل کی بنیادیں', 'appeal_opening'),
  RoundDef(2, 'Error of Law', 'قانونی غلطی', 'appeal_probe'),
  RoundDef(3, 'Closing Submissions', 'اختتامی دلائل', 'appeal_closing'),
];

// ============================================================
//  Quick-tap chips
// ============================================================

const List<String> kChips = [
  'My Lord, the defence submits…',
  'The prosecution\'s case is built on sand…',
  'I humbly submit that the burden of proof…',
  'I refer the Court to Ghulam Qadir v. State…',
  'My Lord, with respect, the chain of evidence is broken.',
  'The forensic chain of custody is fatally flawed.',
];

const List<String> kWitnessChips = [
  'Dr. Raza, when exactly was the sample logged into PFSA custody?',
  'Isn\'t it correct the sample sat un-logged for several hours?',
  'Can you rule out contamination during that gap?',
  'Who had access to the sample before it reached your lab?',
  'You previously stated — do you stand by that answer?',
  'No further questions, My Lord.',
];

const List<String> kAppealChips = [
  'My Lord, I rely on Ground 1 — the conviction is unsafe.',
  'The trial court erred in admitting EX-4 without accounting for the custody gap.',
  'Under Naveed Asghar, each link in the chain must be proved — this was not done.',
  'The CDR evidence establishes phone location, not physical presence of the accused.',
  'The 36-hour FIR delay raises a presumption the court failed to address.',
];
