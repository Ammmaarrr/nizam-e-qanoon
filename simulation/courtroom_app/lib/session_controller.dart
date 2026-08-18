import 'package:flutter/foundation.dart';

import 'models.dart';
import 'services/agent_service.dart';

class SessionController extends ChangeNotifier {
  SessionController({required this.side, required this.agent});

  final String side;
  final AgentGateway agent;
  final List<Turn> transcript = [];
  int roundIndex = 0;
  bool busy = false;
  bool finished = false;
  bool scoreLoading = false;
  String? error;
  String? banner;
  int? _pendingRound;
  bool _stateOpeningPending = false;
  List<FeedbackItem>? scorecard;

  Future<void> checkReadiness() async {
    try {
      final status = await agent.readiness();
      banner = status['mode'] == 'scripted' ? scriptedBanner : null;
      error = status['ready'] == true ? null : status['detail']?.toString();
    } on AgentException catch (failure) {
      error = failure.message;
    }
    notifyListeners();
  }

  Future<void> submit(String value) async {
    final text = value.trim();
    if (text.isEmpty || busy || finished || _stateOpeningPending) return;
    transcript.add(Turn('student', text));
    _pendingRound = roundIndex;
    notifyListeners();
    await retry();
  }

  Future<void> _appendStateOpening() async {
    final state = await agent.respond(
      side,
      rounds[3].id,
      'state_v1',
      List.unmodifiable(transcript),
    );
    transcript.add(Turn(state.speaker, state.text));
    banner = state.banner ?? banner;
    _stateOpeningPending = false;
  }

  Future<void> _retryStateOpening() async {
    if (!_stateOpeningPending || busy) return;
    busy = true;
    error = null;
    notifyListeners();
    try {
      await _appendStateOpening();
    } on AgentException catch (failure) {
      error = failure.message;
    } finally {
      busy = false;
      notifyListeners();
    }
  }

  Future<void> retry() async {
    if (_pendingRound == null || busy) return;
    final pending = _pendingRound!;
    busy = true;
    error = null;
    notifyListeners();
    try {
      final judge = await agent.respond(
        side,
        rounds[pending].id,
        'judge_v1',
        List.unmodifiable(transcript),
      );
      transcript.add(Turn(judge.speaker, judge.text));
      banner = judge.banner ?? banner;
      _pendingRound = null;
      if (pending == rounds.length - 1) {
        finished = true;
      } else {
        roundIndex = pending + 1;
        if (roundIndex == 3 && side == 'appellant') {
          _stateOpeningPending = true;
          await _appendStateOpening();
        }
      }
    } on AgentException catch (failure) {
      error = failure.message;
    } finally {
      busy = false;
      notifyListeners();
    }
    if (finished) await loadScorecard();
  }

  Future<void> loadScorecard() async {
    if (scoreLoading) return;
    scoreLoading = true;
    error = null;
    notifyListeners();
    try {
      scorecard = await agent.scorecard(side, List.unmodifiable(transcript));
    } on AgentException catch (failure) {
      error = failure.message;
    } finally {
      scoreLoading = false;
      notifyListeners();
    }
  }

  Future<void> retryFailure() => _stateOpeningPending
      ? _retryStateOpening()
      : _pendingRound != null
      ? retry()
      : finished
      ? loadScorecard()
      : checkReadiness();
}
