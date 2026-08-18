import 'package:courtroom_app/main.dart';
import 'package:courtroom_app/models.dart';
import 'package:courtroom_app/services/agent_service.dart';
import 'package:courtroom_app/session_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeAgent implements AgentGateway {
  int stateCalls = 0;

  @override
  Future<Map<String, dynamic>> readiness() async => {
    'ready': true,
    'mode': 'live',
  };

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'state_v1') stateCalls++;
    return AgentResult(
      speaker: prompt == 'state_v1' ? 'state_counsel' : 'judge',
      text: '$prompt response',
    );
  }

  @override
  Future<List<FeedbackItem>> scorecard(
    String side,
    List<Turn> transcript,
  ) async => [
    FeedbackItem(
      quote: transcript.first.text,
      issue: 'Issue',
      explanation: 'Explanation',
      reference: 'SC-NAVEED-2021',
      improvement: 'Improve',
    ),
  ];
}

class PartialFailureAgent extends FakeAgent {
  var failJudgeOnce = true;

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'judge_v1' && round == 'response_rebuttal' && failJudgeOnce) {
      failJudgeOnce = false;
      throw AgentException('judge unavailable');
    }
    return super.respond(side, round, prompt, transcript);
  }
}

class StateOpeningFailureAgent extends FakeAgent {
  var failStateOnce = true;

  @override
  Future<AgentResult> respond(
    String side,
    String round,
    String prompt,
    List<Turn> transcript,
  ) async {
    if (prompt == 'state_v1' && failStateOnce) {
      failStateOnce = false;
      stateCalls++;
      throw AgentException('state unavailable');
    }
    return super.respond(side, round, prompt, transcript);
  }
}

class UnavailableAgent extends FakeAgent {
  int readinessCalls = 0;

  @override
  Future<Map<String, dynamic>> readiness() async {
    readinessCalls++;
    return {'ready': false, 'mode': 'live', 'detail': 'model missing'};
  }
}

void main() {
  testWidgets('case selection is explicitly appellate', (tester) async {
    await tester.pumpWidget(CourtroomApp(agent: FakeAgent()));
    expect(find.text('Ahmed Khan v. The State'), findsOneWidget);
    await tester.drag(find.byType(ListView), const Offset(0, -700));
    await tester.pumpAndSettle();
    expect(find.text('Counsel for the Appellant'), findsOneWidget);
    expect(find.textContaining('cross-examination'), findsOneWidget);
    expect(find.textContaining('not legal advice'), findsOneWidget);
  });

  test(
    'five appellate rounds finish and appellant receives State response only in round four',
    () async {
      final agent = FakeAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < rounds.length; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      expect(session.finished, isTrue);
      expect(agent.stateCalls, 1);
      expect(
        session.transcript.where((turn) => turn.speaker == 'student'),
        hasLength(5),
      );
      expect(session.scorecard, hasLength(1));
      final stateIndex = session.transcript.indexWhere(
        (turn) => turn.speaker == 'state_counsel',
      );
      final rebuttalIndex = session.transcript.indexWhere(
        (turn) => turn.text == 'Student submission 4',
      );
      expect(stateIndex, lessThan(rebuttalIndex));
    },
  );

  test(
    'State-side user completes all five rounds without AI State counsel',
    () async {
      final agent = FakeAgent();
      final session = SessionController(side: 'state', agent: agent);
      for (var round = 0; round < rounds.length; round++) {
        await session.submit('State submission ${round + 1}');
      }
      expect(session.finished, isTrue);
      expect(agent.stateCalls, 0);
      expect(session.scorecard, hasLength(1));
    },
  );

  test(
    'failed pre-rebuttal State opening is retryable before student input',
    () async {
      final agent = StateOpeningFailureAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < 3; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      expect(session.roundIndex, 3);
      expect(session.error, 'state unavailable');
      expect(agent.stateCalls, 1);
      await session.submit('Premature rebuttal');
      expect(
        session.transcript.where((turn) => turn.speaker == 'student'),
        hasLength(3),
      );
      await session.retryFailure();
      expect(session.error, isNull);
      expect(agent.stateCalls, 2);
      expect(
        session.transcript.where((turn) => turn.speaker == 'state_counsel'),
        hasLength(1),
      );
    },
  );

  test(
    'retry after partial round-four failure does not duplicate State response',
    () async {
      final agent = PartialFailureAgent();
      final session = SessionController(side: 'appellant', agent: agent);
      for (var round = 0; round < 3; round++) {
        await session.submit('Student submission ${round + 1}');
      }
      await session.submit('Rebuttal');
      expect(session.error, 'judge unavailable');
      expect(agent.stateCalls, 1);
      await session.retry();
      expect(agent.stateCalls, 1);
      expect(
        session.transcript.where((turn) => turn.speaker == 'state_counsel'),
        hasLength(1),
      );
      expect(session.roundIndex, 4);
    },
  );

  testWidgets('readiness failure is visible and retryable', (tester) async {
    final agent = UnavailableAgent();
    await tester.pumpWidget(
      MaterialApp(
        home: SessionScreen(side: 'appellant', agent: agent),
      ),
    );
    await tester.pumpAndSettle();
    expect(
      find.textContaining('LIVE MODEL UNAVAILABLE - model missing'),
      findsOneWidget,
    );
    await tester.tap(find.widgetWithText(TextButton, 'Retry'));
    await tester.pumpAndSettle();
    expect(agent.readinessCalls, 2);
  });
}
