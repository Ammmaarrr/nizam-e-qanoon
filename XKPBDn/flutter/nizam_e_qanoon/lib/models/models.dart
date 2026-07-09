/// Data models for the Virtual Courtroom.

class CaseSummary {
  final String id, icon, title, titleUr, kindUr, category, catKey, difficulty, desc, descUr;
  final bool playable;
  const CaseSummary({
    required this.id, required this.icon, required this.title, required this.titleUr,
    required this.kindUr, required this.category, required this.catKey,
    required this.difficulty, required this.desc, required this.descUr, required this.playable,
  });
}

class TimelineEvent {
  final String date, text;
  const TimelineEvent(this.date, this.text);
}

class Party {
  final String role, name, note;
  const Party(this.role, this.name, this.note);
}

class Statute {
  final String name, section, prov;
  const Statute(this.name, this.section, this.prov);
}

class Evidence {
  final String item, type, strength;
  const Evidence(this.item, this.type, this.strength);
}

class CourtHeader {
  final String court, jurisdiction, number;
  const CourtHeader(this.court, this.jurisdiction, this.number);
}

/// A witness with isolated knowledge and a personality — the data pipeline layer.
class WitnessProfile {
  final String id;           // must match WITNESS_REGISTRY key in server.py
  final String name;
  final String designation;
  final String nameUr;
  final String designationUr;
  final String forSide;      // prosecution | defense | court
  final WitnessPersonality personality;
  const WitnessProfile({
    required this.id, required this.name, required this.designation,
    required this.nameUr, required this.designationUr,
    required this.forSide, required this.personality,
  });
}

/// Detailed post-trial coaching report.
class CoachReport {
  final List<String> strengths;
  final List<String> weaknesses;
  final List<String> missedOpportunities;
  final String precedentAdvice;
  final String witnessTechnique;
  final String closingAdvice;
  final String overallGrade;
  final String nextSteps;
  const CoachReport({
    required this.strengths, required this.weaknesses,
    required this.missedOpportunities, required this.precedentAdvice,
    required this.witnessTechnique, required this.closingAdvice,
    required this.overallGrade, required this.nextSteps,
  });
}

/// A dynamically generated case (from /agent/generate_case).
class GeneratedCase {
  final String title, court, caseNumber, chargeSection, category, difficulty;
  final String factsSummary, prosecutionCase, defenceCase;
  final List<String> legalIssues, keyPrecedents;
  final String burdenOfProof;
  const GeneratedCase({
    required this.title, required this.court, required this.caseNumber,
    required this.chargeSection, required this.category, required this.difficulty,
    required this.factsSummary, required this.prosecutionCase, required this.defenceCase,
    required this.legalIssues, required this.keyPrecedents, required this.burdenOfProof,
  });

  factory GeneratedCase.fromJson(Map<String, dynamic> j) => GeneratedCase(
    title: j['title'] ?? 'Generated Case',
    court: j['court'] ?? 'Sessions Court',
    caseNumber: j['case_number'] ?? 'N/A',
    chargeSection: j['charge_section'] ?? 'N/A',
    category: j['category'] ?? 'criminal',
    difficulty: j['difficulty'] ?? 'intermediate',
    factsSummary: j['facts_summary'] ?? '',
    prosecutionCase: j['prosecution_case'] ?? '',
    defenceCase: j['defence_case'] ?? '',
    legalIssues: List<String>.from(j['legal_issues'] ?? []),
    keyPrecedents: List<String>.from(j['key_precedents'] ?? []),
    burdenOfProof: j['burden_of_proof'] ?? 'beyond reasonable doubt',
  );
}

/// A tendered exhibit (FIR, medical report, CDR, forensic report, etc.)
class Exhibit {
  final String id;     // EX-1, EX-2, …
  final String name;
  final String type;   // FIR | Medical | Documentary | Forensic
  final String dateLogged;
  final String content; // mock full text of the document
  final String contentUr;
  const Exhibit({
    required this.id, required this.name, required this.type,
    required this.dateLogged, required this.content, required this.contentUr,
  });
}

/// Grounds for an appeal (used in Appeal mode).
class AppealGround {
  final String id;
  final String title;
  final String description;
  const AppealGround({required this.id, required this.title, required this.description});
}

class CaseDetail {
  final String id;
  final CourtHeader courtHeader;
  final String factsSummary, factsSummaryUr;
  final List<TimelineEvent> timeline;
  final List<Party> parties;
  final List<Statute> law;
  final List<Evidence> evidence;
  final List<String> strategy;
  final List<String> keyPrecedents;
  final List<WitnessProfile> witnesses;
  final List<Exhibit> exhibits;
  final String burdenOfProof;
  final String burdenOfProofUr;
  final List<AppealGround> appealGrounds;
  const CaseDetail({
    required this.id, required this.courtHeader,
    required this.factsSummary, required this.factsSummaryUr,
    required this.timeline, required this.parties, required this.law,
    required this.evidence, required this.strategy, required this.keyPrecedents,
    required this.witnesses,
    this.exhibits = const [],
    this.burdenOfProof = 'beyond reasonable doubt',
    this.burdenOfProofUr = 'معقول شک سے بالاتر',
    this.appealGrounds = const [],
  });
}

class RoundDef {
  final int n;
  final String title, titleUr, phase;
  const RoundDef(this.n, this.title, this.titleUr, this.phase);
}

/// Who is speaking.
enum Speaker { judge, opponent, witness, player }

/// App mode: full trial or appellate hearing.
enum AppMode { trial, appeal }

/// Judge temperament — updated live based on argument quality.
enum TemperamentLevel { impatient, neutral, impressed }

/// Judge personality preset — chosen before the trial begins.
enum JudgePersonality {
  strict,         // formalist, demands citations
  neutral,        // balanced and fair
  aggressive,     // bench-interrogator, challenges both sides
  constitutional, // constitutional specialist
  commercial,     // commercial law specialist
}

extension JudgePersonalityX on JudgePersonality {
  String get label => switch (this) {
    JudgePersonality.strict        => 'Strict Formalist',
    JudgePersonality.neutral       => 'Neutral / Balanced',
    JudgePersonality.aggressive    => 'Bench Interrogator',
    JudgePersonality.constitutional => 'Constitutional Specialist',
    JudgePersonality.commercial    => 'Commercial Specialist',
  };
  String get description => switch (this) {
    JudgePersonality.strict        => 'Demands precise citations, interrupts vague counsel',
    JudgePersonality.neutral       => 'Patient and fair — intervenes only when necessary',
    JudgePersonality.aggressive    => 'Challenges both sides with pointed bench questions',
    JudgePersonality.constitutional => 'Probes fundamental rights; cites constitutional precedents',
    JudgePersonality.commercial    => 'Focuses on commercial reasonableness and finality',
  };
  String get backendKey => name; // matches JUDGE_PERSONALITIES keys in server.py
}

/// Witness personality trait — affects how the witness responds.
enum WitnessPersonality { cooperative, firm, defensive, nervous, hostile, confused, forgetful }

extension WitnessPersonalityX on WitnessPersonality {
  String get label => switch (this) {
    WitnessPersonality.cooperative => 'Cooperative',
    WitnessPersonality.firm        => 'Firm',
    WitnessPersonality.defensive   => 'Defensive',
    WitnessPersonality.nervous     => 'Nervous',
    WitnessPersonality.hostile     => 'Hostile',
    WitnessPersonality.confused    => 'Confused',
    WitnessPersonality.forgetful   => 'Forgetful',
  };
  String get emoji => switch (this) {
    WitnessPersonality.cooperative => '😊',
    WitnessPersonality.firm        => '💼',
    WitnessPersonality.defensive   => '🛡️',
    WitnessPersonality.nervous     => '😰',
    WitnessPersonality.hostile     => '😤',
    WitnessPersonality.confused    => '😕',
    WitnessPersonality.forgetful   => '🤔',
  };
}

/// A single dialogue line.
class DialogueLine {
  final Speaker who;
  final String expr;
  final String text;
  final String? textUr;
  final List<Citation> citations;
  const DialogueLine({
    required this.who, this.expr = 'neutral',
    required this.text, this.textUr, this.citations = const [],
  });
}

class Citation {
  final String ref, note;
  const Citation(this.ref, this.note);
}

/// Result of Zara's objection check.
class ObjectionResult {
  final bool objects;
  final String type;       // hearsay | leading | irrelevant | speculation | badgering | none
  final String text;
  final String textUr;
  final String judgeRuling; // sustained | overruled | none
  final String judgeText;
  const ObjectionResult({
    required this.objects, required this.type,
    required this.text, required this.textUr,
    required this.judgeRuling, required this.judgeText,
  });
}

class VerdictResult {
  final String outcome; // conviction | acquittal | allowed | dismissed
  final String text;
  final String? textUr;
  const VerdictResult({required this.outcome, required this.text, this.textUr});
}

class ScoreItem {
  final int score;
  final String note;
  const ScoreItem(this.score, this.note);
}

class Scorecard {
  final ScoreItem legal, precedent, persuasion, procedure;
  final int total;
  final String grade, overall, zara;
  const Scorecard({
    required this.legal, required this.precedent,
    required this.persuasion, required this.procedure,
    required this.total, required this.grade,
    required this.overall, required this.zara,
  });
}

extension CoachReportJson on CoachReport {
  static CoachReport fromJson(Map<String, dynamic> j) => CoachReport(
    strengths: List<String>.from(j['strengths'] ?? []),
    weaknesses: List<String>.from(j['weaknesses'] ?? []),
    missedOpportunities: List<String>.from(j['missed_opportunities'] ?? []),
    precedentAdvice: j['precedent_advice'] ?? '',
    witnessTechnique: j['witness_technique'] ?? '',
    closingAdvice: j['closing_advice'] ?? '',
    overallGrade: j['overall_grade'] ?? 'B',
    nextSteps: j['next_steps'] ?? '',
  );
}
