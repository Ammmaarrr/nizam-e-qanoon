import 'package:flutter/foundation.dart';
import '../models/models.dart';
import '../data/cases.dart';
import '../services/agent_service.dart';
import '../services/voice_service.dart';

enum StepKind { speaker, input, witnessStep, roundMarker, verdict }

class ScriptStep {
  final StepKind kind;
  final Speaker? who;
  final String? phase;
  final String? key;
  final int? round;
  final bool canObject;
  const ScriptStep({
    required this.kind, this.who, this.phase, this.key, this.round, this.canObject = false,
  });
}

// ============================================================
//  Trial script (5 rounds)
// ============================================================

const List<ScriptStep> kScript = [
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'opening', key: 'openingIntro'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'opening'),
  ScriptStep(kind: StepKind.input, round: 1),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'opening'),
  ScriptStep(kind: StepKind.roundMarker, round: 2),
  ScriptStep(kind: StepKind.input, round: 2),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'substantive'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'substantive'),
  ScriptStep(kind: StepKind.roundMarker, round: 3),
  ScriptStep(kind: StepKind.input, round: 3),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'probing'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'probing'),
  ScriptStep(kind: StepKind.roundMarker, round: 4),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'witnessCall', key: 'witnessCall'),
  ScriptStep(kind: StepKind.witnessStep, round: 4),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'cross'),
  ScriptStep(kind: StepKind.input, round: 4, canObject: true),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'cross', canObject: true),
  ScriptStep(kind: StepKind.roundMarker, round: 5),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'closing', key: 'closing'),
  ScriptStep(kind: StepKind.input, round: 5),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'closing'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'deliberate', key: 'deliberate'),
  ScriptStep(kind: StepKind.verdict),
];

// ============================================================
//  Appeal script (3 rounds — no witness)
// ============================================================

const List<ScriptStep> kScriptAppeal = [
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'appeal_opening', key: 'appealOpening'),
  ScriptStep(kind: StepKind.input, round: 1),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'appeal_respond'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'appeal_probe'),
  ScriptStep(kind: StepKind.roundMarker, round: 2),
  ScriptStep(kind: StepKind.input, round: 2),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'appeal_counter'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'appeal_probe'),
  ScriptStep(kind: StepKind.roundMarker, round: 3),
  ScriptStep(kind: StepKind.input, round: 3),
  ScriptStep(kind: StepKind.speaker, who: Speaker.opponent, phase: 'appeal_closing'),
  ScriptStep(kind: StepKind.speaker, who: Speaker.judge, phase: 'appeal_deliberate', key: 'appealDeliberate'),
  ScriptStep(kind: StepKind.verdict),
];

enum CourtMode { boot, thinking, play, input, witnessInput, roundCard, objection, zaraObjection, verdictPending }

class TrialEngine extends ChangeNotifier {
  final String side;
  final AppMode appMode;
  final JudgePersonality judgePersonality;
  final AgentService agent;
  final VoiceService voice;

  TrialEngine({
    required this.side,
    required this.agent,
    required this.voice,
    this.appMode = AppMode.trial,
    this.judgePersonality = JudgePersonality.neutral,
  });

  List<ScriptStep> get _script => appMode == AppMode.appeal ? kScriptAppeal : kScript;

  // ---- observable state ----
  int ptr = 0;
  int round = 1;
  CourtMode mode = CourtMode.boot;
  DialogueLine? currentLine;
  String? thinkingMessage;
  Speaker? thinkingWho;
  RoundDef? roundCardDef;
  String? scoreToast;
  bool witnessActive = false;
  int witnessQuestions = 0;
  int witnessConcessions = 0;
  bool shaking = false;
  bool objectionFlash = false;

  // ---- multi-witness state ----
  String _currentWitnessId = 'pw4_forensic'; // default to forensic expert
  final Set<String> _calledWitnesses = {};
  String get currentWitnessId => _currentWitnessId;
  WitnessProfile? get currentWitness {
    try {
      return kCase1.witnesses.firstWhere((w) => w.id == _currentWitnessId);
    } catch (_) {
      return kCase1.witnesses.isNotEmpty ? kCase1.witnesses.first : null;
    }
  }

  // ---- temperament (-2 impatient → 0 neutral → +2 impressed) ----
  int _temperatureRaw = 0;
  TemperamentLevel get temperament {
    if (_temperatureRaw <= -1) return TemperamentLevel.impatient;
    if (_temperatureRaw >= 1) return TemperamentLevel.impressed;
    return TemperamentLevel.neutral;
  }

  // ---- Zara's active objection ----
  ObjectionResult? pendingObjection;

  // ---- internal ----
  final List<String> _transcript = [];
  final List<String> _userArgs = [];
  final List<String> _witnessHistory = []; // full unbounded history
  String _lastZara = '';
  String? _lastScore;
  bool _repeated = false;

  String get sideLabel => side == 'defense' ? 'Defence' : 'Prosecution';
  List<RoundDef> get rounds => appMode == AppMode.appeal ? kAppealRounds : kRounds;
  RoundDef get currentRound => rounds[round - 1];
  String get _recentTranscript => _transcript.length > 10
      ? _transcript.sublist(_transcript.length - 10).join('\n')
      : _transcript.join('\n');
  String get fullTranscript => _transcript.join('\n');
  String get witnessHistoryText => _witnessHistory.join('\n');

  // ============================================================
  //  Start
  // ============================================================

  Future<void> start() async {
    ptr = 0;
    round = 1;
    _temperatureRaw = 0;
    _transcript.clear();
    _userArgs.clear();
    _witnessHistory.clear();
    _calledWitnesses.clear();
    _currentWitnessId = kCase1.witnesses.isNotEmpty ? kCase1.witnesses.first.id : 'pw4_forensic';
    pendingObjection = null;
    await _runStep();
  }

  /// Switch to a different witness and reset examination history.
  void callWitness(String witnessId) {
    if (witnessId == _currentWitnessId && _calledWitnesses.contains(witnessId)) return;
    _currentWitnessId = witnessId;
    _calledWitnesses.add(witnessId);
    _witnessHistory.clear();
    witnessQuestions = 0;
    witnessConcessions = 0;
    notifyListeners();
  }

  // ============================================================
  //  Step runner
  // ============================================================

  Future<void> _runStep() async {
    if (ptr >= _script.length) return;
    final step = _script[ptr];

    if (step.kind == StepKind.roundMarker) {
      if (step.round != null) round = step.round!;
      ptr++;
      notifyListeners();
      await _runStep();
      return;
    }

    if (step.kind == StepKind.verdict) {
      mode = CourtMode.verdictPending;
      thinkingMessage = appMode == AppMode.appeal
          ? 'The Court is considering the appeal…'
          : 'The Court is composing the order…';
      thinkingWho = Speaker.judge;
      notifyListeners();
      return;
    }

    if (step.kind == StepKind.input) {
      if (step.round != null) round = step.round!;
      mode = CourtMode.input;
      notifyListeners();
      return;
    }

    if (step.kind == StepKind.witnessStep) {
      witnessActive = true;
      witnessQuestions = 0;
      witnessConcessions = 0;
      _witnessHistory.clear();
      final w = currentWitness ?? kCase1.witnesses.first;
      _currentWitnessId = w.id;
      _calledWitnesses.add(w.id);
      mode = CourtMode.thinking;
      thinkingWho = Speaker.witness;
      thinkingMessage = '${w.name} takes the stand and is sworn…';
      notifyListeners();

      await Future.delayed(const Duration(milliseconds: 1100));
      final reply = await agent.witness(
        side: side, question: 'Introduce yourself to the Court.',
        history: '', witnessId: w.id, intro: true,
      );
      final text = reply.text.isNotEmpty
          ? reply.text
          : 'I am ${w.name}, ${w.designation}. I am ready to answer counsel\'s questions.';
      _pushTranscript('WITNESS (${w.name})', text);
      _witnessHistory.add('WITNESS (${w.name}): $text');

      currentLine = DialogueLine(who: Speaker.witness, expr: reply.expr, text: text, textUr: reply.textUr);
      mode = CourtMode.play;
      _speakLine(text, 'witness');
      notifyListeners();
      return;
    }

    // speaker step
    if (step.kind == StepKind.speaker) {
      final who = step.who!;
      mode = CourtMode.thinking;
      thinkingWho = who;
      thinkingMessage = who == Speaker.judge
          ? 'The Court is considering the submission…'
          : 'Opposing counsel is consulting her brief…';
      notifyListeners();

      await Future.delayed(Duration(milliseconds: who == Speaker.judge ? 950 : 1150));

      AgentReply reply;
      final userArg = _userArgs.isNotEmpty ? _userArgs.last : '';

      if (who == Speaker.opponent) {
        reply = await agent.opponent(
          side: side, round: round, phase: step.phase ?? 'substantive',
          userArg: userArg, transcript: _recentTranscript, appealMode: appMode == AppMode.appeal,
        );
        if (reply.score != null && reply.score!.isNotEmpty) {
          _lastScore = reply.score;
          _flashScore(reply.score!);
        }
        _lastZara = reply.text;
      } else {
        reply = await agent.judge(
          side: side, round: round, phase: step.phase ?? 'substantive',
          userArg: userArg, zaraText: _lastZara, transcript: _recentTranscript,
          repeated: _repeated, temperament: _temperatureRaw, appealMode: appMode == AppMode.appeal,
          judgePersonality: judgePersonality.backendKey,
        );
        _updateTemperament(reply.expr, _lastScore);
        _repeated = false;
      }

      final label = who == Speaker.judge ? 'JUDGE' : 'OPPOSING COUNSEL';
      _pushTranscript(label, reply.text);

      currentLine = DialogueLine(
        who: who, expr: reply.expr, text: reply.text,
        textUr: reply.textUr, citations: reply.citations,
      );
      mode = CourtMode.play;
      _speakLine(reply.text, who == Speaker.judge ? 'judge' : 'opponent');
      notifyListeners();
    }
  }

  // ============================================================
  //  User actions
  // ============================================================

  void advance() {
    if (mode != CourtMode.play) return;

    if (witnessActive && currentLine?.who == Speaker.witness) {
      mode = CourtMode.witnessInput;
      notifyListeners();
      return;
    }

    ptr++;
    if (ptr < _script.length) {
      final next = _script[ptr];
      if (next.kind == StepKind.roundMarker && next.round != null && next.round! > 1) {
        round = next.round!;
        roundCardDef = rounds[round - 1];
        mode = CourtMode.roundCard;
        notifyListeners();
        Future.delayed(const Duration(milliseconds: 1700), () {
          roundCardDef = null;
          currentLine = null;
          ptr++;
          notifyListeners();
          _runStep();
        });
        return;
      }
    }

    currentLine = null;
    notifyListeners();
    _runStep();
  }

  /// Submit argument — checks for Zara's objection first.
  Future<void> submitArgument(String text, {bool forceObject = false}) async {
    if (text.trim().isEmpty && !forceObject) return;
    final txt = text.trim().isEmpty ? 'My Lord, I object.' : text.trim();
    final objecting = forceObject || RegExp(r'object', caseSensitive: false).hasMatch(txt);

    // repetition check
    final curWords = txt.toLowerCase().split(RegExp(r'\s+')).where((w) => w.length > 3).toSet();
    _repeated = _userArgs.any((prev) {
      final prevWords = prev.toLowerCase().split(RegExp(r'\s+')).where((w) => w.length > 3).toList();
      if (prevWords.isEmpty) return false;
      final hits = prevWords.where((w) => curWords.contains(w)).length;
      return hits / prevWords.length > 0.55;
    });

    // Check if Zara objects (async, but don't block the UI — fire and check)
    if (!objecting && txt.length > 15) {
      _checkZaraObjection(txt, _script[ptr].phase ?? 'substantive');
    }

    _userArgs.add(txt);
    _pushTranscript('YOU ($sideLabel)', txt);

    if (objecting) {
      mode = CourtMode.objection;
      objectionFlash = true;
      shaking = true;
      notifyListeners();
      await Future.delayed(const Duration(milliseconds: 1500));
      objectionFlash = false;
      shaking = false;
    }

    currentLine = DialogueLine(who: Speaker.player, text: txt);
    mode = CourtMode.play;
    notifyListeners();
  }

  Future<void> _checkZaraObjection(String userArg, String phase) async {
    try {
      final result = await agent.objection(
        side: side, userArg: userArg, phase: phase, transcript: _recentTranscript,
      );
      if (result.objects && result.text.isNotEmpty) {
        pendingObjection = result;
        _pushTranscript('OPPOSING COUNSEL (OBJECTION)', result.text);
        if (result.judgeText.isNotEmpty) {
          _pushTranscript('JUDGE (RULING)', result.judgeText);
          // Objection sustained → reduce temperament slightly; overruled → neutral
          if (result.judgeRuling == 'sustained') _temperatureRaw = (_temperatureRaw - 1).clamp(-2, 2);
        }
        mode = CourtMode.zaraObjection;
        notifyListeners();
      }
    } catch (_) {
      // objection check is best-effort
    }
  }

  void dismissObjection() {
    pendingObjection = null;
    if (mode == CourtMode.zaraObjection) {
      mode = CourtMode.play;
      notifyListeners();
    }
  }

  Future<void> askWitness(String question) async {
    final w = currentWitness;
    final wName = w?.name ?? kCase1.witnesses.first.name;
    _pushTranscript('COUNSEL (Q)', question);
    _witnessHistory.add('COUNSEL: $question');
    witnessQuestions++;

    // Check if Zara objects to this question
    _checkZaraObjection(question, 'cross');

    mode = CourtMode.thinking;
    thinkingWho = Speaker.witness;
    thinkingMessage = 'The witness considers the question…';
    notifyListeners();

    await Future.delayed(const Duration(milliseconds: 1050));

    final reply = await agent.witness(
      side: side, question: question,
      history: witnessHistoryText,
      witnessId: _currentWitnessId,
    );

    final text = reply.text.isNotEmpty
        ? reply.text
        : 'I can only testify to what I personally observed, counsel.';
    if (reply.conceded) witnessConcessions++;
    _pushTranscript('WITNESS ($wName)', text);
    _witnessHistory.add('WITNESS ($wName): $text');

    if (reply.conceded) {
      _flashScore('Concession');
      _temperatureRaw = (_temperatureRaw + 1).clamp(-2, 2);
    }
    if (reply.referencesPrior) _flashScore('Memory');

    currentLine = DialogueLine(who: Speaker.witness, expr: reply.expr, text: text, textUr: reply.textUr);
    mode = CourtMode.play;
    _speakLine(text, 'witness');
    notifyListeners();
  }

  void endWitnessExamination() {
    witnessActive = false;
    final wName = currentWitness?.name ?? kCase1.witnesses.first.name;
    final note = witnessConcessions > 0
        ? '($wName conceded $witnessConcessions point(s).)'
        : '($wName conceded nothing of substance.)';
    _pushTranscript('THE COURT', 'Examination of $wName concluded. $note');
    currentLine = null;
    ptr++;
    notifyListeners();
    _runStep();
  }

  Future<VerdictResult> getVerdict() async {
    return agent.verdict(
      side: side,
      transcript: fullTranscript,
      burdenOfProof: kCase1.burdenOfProof,
      appealMode: appMode == AppMode.appeal,
    );
  }

  Future<Scorecard> getScorecard() async {
    return agent.scorecard(side: side, transcript: fullTranscript);
  }

  Future<CoachReport> getCoachReport() async {
    return agent.coach(side: side, transcript: fullTranscript);
  }

  // ============================================================
  //  Temperament tracking
  // ============================================================

  void _updateTemperament(String judgeExpr, String? opponentScore) {
    switch (judgeExpr) {
      case 'pleased':
      case 'amused':
        _temperatureRaw = (_temperatureRaw + 1).clamp(-2, 2);
        break;
      case 'displeased':
        _temperatureRaw = (_temperatureRaw - 1).clamp(-2, 2);
        break;
      default:
        break;
    }
    if (_repeated) _temperatureRaw = (_temperatureRaw - 1).clamp(-2, 2);
    if (opponentScore == 'Strong') _temperatureRaw = (_temperatureRaw + 1).clamp(-2, 2);
    if (opponentScore == 'Weak') _temperatureRaw = (_temperatureRaw - 1).clamp(-2, 2);
  }

  // ============================================================
  //  Helpers
  // ============================================================

  void _pushTranscript(String label, String text) {
    _transcript.add('$label: $text');
  }

  void _flashScore(String score) {
    scoreToast = score;
    notifyListeners();
    Future.delayed(const Duration(milliseconds: 2600), () {
      scoreToast = null;
      notifyListeners();
    });
  }

  Future<void> _speakLine(String text, String voiceKey) async {
    try {
      await voice.speak(text, voiceKey);
    } catch (_) {}
  }
}
