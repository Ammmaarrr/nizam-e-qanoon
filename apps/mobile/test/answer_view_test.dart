import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/domain/reading_mode.dart';
import 'package:nizam_app/presentation/answer_view.dart';

/// D-354..D-357: an answer names each provision's source in the sentence (the record's label, once per run of claims),
/// shows a cited judgment under its case card from records, its standing for the reader, what it cites, and each
/// source's Part and Chapter and status. Every string below that names a source comes from the server (INV-1).
Map<String, dynamic> _answer({Map<String, dynamic>? precedent, String status = 'in_force', String currency = 'current'}) => {
      'outcome': 'answer',
      'scope': {'as_of': '2026-12-14', 'territory': 'punjab', 'all_areas': false},
      'mode': {},
      'blocks': [
        {
          'kind': 'short_answer',
          'claims': [
            {'text': 'A Court of Session may acquit the accused at any stage.', 'citations': ['E1'], 'quotes': []}
          ]
        },
        {
          'kind': 'rule',
          'claims': [
            {
              'text': 'This provision lets the court acquit if there is no probability of conviction.',
              'citations': ['E1'],
              'quotes': [
                {'handle': 'E1', 'text': 'from acquitting an accused at any stage'}
              ]
            },
            {'text': 'The same rule holds after the charge is framed.', 'citations': ['E1'], 'quotes': []},
          ]
        },
        {
          'kind': 'interpretation',
          'claims': [
            {'text': 'In that case the accused applied for acquittal after one witness.', 'citations': ['E2'], 'quotes': []},
            {'text': 'The court held the power may be used before all the evidence is recorded.', 'citations': ['E2'], 'quotes': []},
          ]
        },
      ],
      'citations': {
        'E1': {
          'handle': 'E1',
          'kind': 'provision',
          'key': 'p265k',
          'label': 'Code of Criminal Procedure, 1898, s. 265K',
          'heading': 'Power of Court to acquit accused at any stage',
          'divisions': ['Part VI (PROCEEDINGS IN PROSECUTIONS)'],
          'law': {'status': status, 'currency': currency, 'as_of': '2026-12-14'},
        },
        'E2': {
          'handle': 'E2',
          'kind': 'judgment_paragraph',
          'key': 'para14',
          'judgment_id': 'j1',
          'label': 'Lahore High Court, Crl. A. No. 5 of 2021, decided 4 Mar 2021, para 14',
          'authority': 'binding',
          'earlier_text': true,
          'judgment': {
            'court': 'Lahore High Court',
            'case': 'Crl. A. No. 5 of 2021',
            'parties': 'A. v. The State',
            'citation': 'Lahore High Court, Crl. A. No. 5 of 2021, decided 4 Mar 2021',
            'bench': ['Mr. Justice X', 'Mr. Justice Y'],
            'outcome': 'partly_allowed',
            'reported_as': ['2021 LHC 100'],
            'cites_provisions': [
              {'citation': 'Code of Criminal Procedure, 1898, s. 265K'}
            ],
            'cites_cases': [
              {'as_printed': 'PLD 2016 SC 1'}
            ],
            'later_history': [],
          },
        },
      },
      'missing_facts': [],
      'conflicts': [],
      'precedent': precedent,
      'disclaimer': 'x',
    };

Future<void> _pump(WidgetTester t, Map<String, dynamic> a) => t.pumpWidget(
    MaterialApp(home: Scaffold(body: SingleChildScrollView(child: AnswerBody(a)))));

String _all(WidgetTester t) => t
    .widgetList<RichText>(find.byType(RichText))
    .map((r) => r.text.toPlainText())
    .join('\n');

void main() {
  testWidgets('the law is named in the sentence once per run, with its Part and its standing in the sources', (t) async {
    await _pump(t, _answer());
    final text = _all(t);
    expect('(Code of Criminal Procedure, 1898, s. 265K)'.allMatches(text).length, 1);
    expect(text, contains('Part VI (PROCEEDINGS IN PROSECUTIONS)'));
    expect(text, contains('In force on 2026-12-14 (as recorded)'));
  });

  testWidgets('a judgment is shown under its case, with the court\'s standing and what it cites', (t) async {
    await _pump(t, _answer());
    final text = _all(t);
    expect(text, contains('A. v. The State'));
    expect(text, contains('Bench: Mr. Justice X; Mr. Justice Y'));
    expect(text, contains('Outcome (as recorded): partly allowed'));
    expect(text, contains('Binding on the courts of the area asked about'));
    expect(text, contains('The court read an earlier text of this law'));
    expect(text, contains('The judgment cites: Code of Criminal Procedure, 1898, s. 265K'));
    expect(text, contains('Cases it cites: PLD 2016 SC 1'));
    expect(text, contains('Reported as 2021 LHC 100'));
  });

  testWidgets('a lapsed law says so in its source line', (t) async {
    await _pump(t, _answer(status: 'lapsed', currency: 'not_current'));
    expect(_all(t), contains('Recorded as lapsed, as at 2026-12-14: check its standing before relying on it'));
  });

  testWidgets('no judgment found is a plain note with what was searched, never an error', (t) async {
    await _pump(t, _answer(precedent: {
      'outcome': 'none',
      'note': 'No judgment in the library was found that applies this law to a situation like yours.',
      'coverage': ['LHC: 8063 judgments released'],
    }));
    expect(_all(t), contains('No judgment in the library was found'));
    expect(find.text('Courts and years searched'), findsOneWidget);
    expect(find.byIcon(Icons.error_outline), findsNothing);
  });

  test('authority and status lines', () {
    expect(authorityLine('not_binding'), contains('may still follow it'));
    expect(authorityLine('anything'), contains('not recorded'));
    expect(lawStatusLine(null), isNull);
    expect(lawStatusLine({'status': 'repealed', 'currency': 'not_current'}), startsWith('Recorded as repealed'));
  });

  test('a recorded relation names both cases; a verified conflict says the answer does not choose', () {
    final cits = (_answer()['citations'] as Map);
    expect(caseName(cits, 'j1'), 'A. v. The State');
    expect(caseName(cits, 'missing'), 'another judgment');
    expect(relationLine({'treatment': 'distinguished', 'verified': false, 'conflict': false}, 'B. v. C.', 'A. v. The State'),
        'B. v. C. distinguished A. v. The State (read by machine from its words, not yet verified).');
    expect(relationLine({'treatment': 'per_incuriam', 'verified': true, 'conflict': true}, 'B', 'A'),
        'B held per incuriam A (verified). Both are shown; this answer does not choose between them.');
  });

  testWidgets('a precedent abstention lists the nearest judgments apart, as leads', (t) async {
    await _pump(t, {
      'outcome': 'abstained', 'code': 'INSUFFICIENT_EVIDENCE', 'reason': 'Nothing held answers this.',
      'suggestions': [], 'nearest': [], 'route': 'precedent',
      'precedent': {
        'outcome': 'none',
        'note': 'No judgment in the library answers this clearly enough to rely on.',
        'coverage': ['Supreme Court, 2010-2026'],
        'nearest': [{'judgment_id': 'j9', 'paragraph_id': 'p9', 'citation': 'Supreme Court, C.A. 415 of 2018'}],
      },
    });
    expect(find.text('Nearest judgments (research leads, not authority):'), findsOneWidget);
    expect(find.text('Supreme Court, C.A. 415 of 2018'), findsOneWidget);
    expect(find.textContaining('Searched: Supreme Court, 2010-2026'), findsOneWidget);
  });

  testWidgets('D-386: a decline says what was searched and shows the nearest sections in the law\'s own words, apart',
      (t) async {
    var rephrased = 0;
    await t.pumpWidget(MaterialApp(
        home: Scaffold(
            body: SingleChildScrollView(
                child: AnswerBody({
      'outcome': 'abstained', 'code': 'INSUFFICIENT_EVIDENCE',
      'reason': 'The library holds no provision that answers this clearly enough.',
      'suggestions': ['Name the law or the place.'],
      'searched': {'as_of': '2026-12-16', 'territory': 'punjab', 'jurisdictions': ['punjab', 'fed'], 'laws': 5392},
      'nearest': [
        {'unit_id': 'u1', 'citation': 'Pakistan Penal Code, s. 302', 'heading': 'Punishment of qatl-i-amd',
         'snippet': 'Whoever commits qatl-e-amd shall, subject to the provisions of this Chapter be ' * 6},
        {'unit_id': 'u2', 'citation': 'Pakistan Penal Code, s. 300', 'heading': null, 'snippet': ''},
      ],
    }, onRephrase: () => rephrased++)))));
    expect(find.text('Searched 5,392 laws: Punjab law and federal law, as in force on 16 Dec 2026.'), findsOneWidget);
    expect(find.text('Sections that may be relevant'), findsOneWidget);
    expect(find.textContaining('could not confirm that these answer your question'), findsOneWidget);
    expect(find.text('Pakistan Penal Code, s. 302: Punishment of qatl-i-amd'), findsOneWidget);
    expect(find.text('Pakistan Penal Code, s. 300'), findsOneWidget);
    expect(find.textContaining('Whoever commits qatl-e-amd'), findsOneWidget);       // cut, never the whole 480 chars
    expect(find.text('Browse the law library'), findsOneWidget);
    expect(find.text('For advice on your own matter, consult an advocate.'), findsOneWidget);
    await t.tap(find.text('Ask in other words'));
    expect(rephrased, 1);
  });

  testWidgets('D-455: a decline in the chat offers the question to the judgment search; elsewhere, and out of scope, it does not',
      (t) async {
    Widget body(String code, {String? question, String? route}) => MaterialApp(
        home: Scaffold(
            body: SingleChildScrollView(
                child: AnswerBody({
          'outcome': 'abstained', 'code': code, 'reason': 'r', 'suggestions': [], 'nearest': [], 'route': route,
        }, question: question))));
    await t.pumpWidget(body('INSUFFICIENT_EVIDENCE', question: 'identification parade held late'));
    expect(find.text('Look for judgments on this'), findsOneWidget);
    await t.pumpWidget(body('INSUFFICIENT_EVIDENCE'));                    // the search page lists judgments already
    expect(find.text('Look for judgments on this'), findsNothing);
    await t.pumpWidget(body('OUT_OF_SCOPE', question: 'the law of France'));
    expect(find.text('Look for judgments on this'), findsNothing);
    await t.pumpWidget(body('INSUFFICIENT_EVIDENCE', question: 'q', route: 'precedent'));   // it has just searched them
    expect(find.text('Look for judgments on this'), findsNothing);
  });

  test('D-386: what was searched, for every scope; a snippet is cut at a word', () {
    expect(searchedLine({'as_of': '2026-12-16', 'territory': null, 'laws': 10809}),
        'Searched 10,809 laws: federal law and the law of every province and territory, as in force on 16 Dec 2026.');
    expect(searchedLine({'as_of': '2026-11-16', 'territory': 'ict', 'laws': 4026}),
        "Searched 4,026 laws: federal law, which is Islamabad's law, as in force on 16 Nov 2026.");
    expect(searchedLine({'as_of': '2026-12-16', 'territory': 'sindh', 'laws': null}),
        'Searched Sindh law and federal law, as in force on 16 Dec 2026.');
    final cut = nearestSnippet('word ' * 100);
    expect(cut.length <= 282, isTrue);
    expect(cut.endsWith(' …'), isTrue);
    expect(nearestSnippet('short text'), 'short text');
  });

  testWidgets('D-365: what is at stake is said above the answer, in plain words from the checks', (t) async {
    await _pump(t, {
      ..._answer(),
      'escalate': {'about': ['a time limit', 'eviction'], 'question': false, 'note': 'An advocate can say what applies.'}
    });
    final notice = find.text('This answer concerns a time limit and eviction. An advocate can say what applies.');
    expect(notice, findsOneWidget);
    expect(t.getTopLeft(notice).dy, lessThan(t.getTopLeft(find.textContaining('A Court of Session may acquit')).dy));
    await _pump(t, _answer());
    expect(find.textContaining('This answer concerns'), findsNothing);
    expect(escalationLine({'about': [], 'question': true, 'note': 'N.'}),
        'This question concerns liberty, safety, a home, a family or a time limit. N.');
  });

  testWidgets('D-367: an Urdu answer shows each checked Urdu claim right to left, a withheld one in English, '
      'and the same answer in English on request', (t) async {
    const ur0 = 'سیشن عدالت کسی بھی مرحلے پر ملزم کو بری کر سکتی ہے۔';
    final a = _answer();
    final blocks = [for (final b in a['blocks'] as List) Map<String, dynamic>.from(b as Map)];
    blocks[0]['claims'] = [
      {...((blocks[0]['claims'] as List)[0] as Map), 'ur': ur0}
    ];
    blocks[1]['claims'] = [for (final c in blocks[1]['claims'] as List) {...(c as Map), 'ur': null}];
    await _pump(t, {
      ...a,
      'blocks': blocks,
      'missing_facts': [
        {'id': 'F1', 'question': 'Has the charge been framed?', 'question_ur': 'کیا فرد جرم عائد ہو چکی ہے؟'}
      ],
      'urdu': {'shown': 2, 'withheld': 2, 'note': 'The Urdu explains the answer. Some statements are in English only.'},
    });
    expect(find.text('The Urdu explains the answer. Some statements are in English only.'), findsOneWidget);
    final urdu = t.widgetList<RichText>(find.byType(RichText)).firstWhere((r) => r.text.toPlainText().contains(ur0));
    expect(urdu.textDirection, TextDirection.rtl);
    // the record's label and marker stay one isolated English run inside the Urdu paragraph (docs/08 §6.2)
    expect(urdu.text.toPlainText(), contains('\u2068(Code of Criminal Procedure, 1898, s. 265K)\u2069'));
    expect(urdu.text.toPlainText(), contains('\u2068[1]\u2069'));
    final english = t.widgetList<RichText>(find.byType(RichText))
        .firstWhere((r) => r.text.toPlainText().contains('This provision lets the court acquit'));
    expect(english.textDirection, TextDirection.ltr);
    expect(find.text('• کیا فرد جرم عائد ہو چکی ہے؟'), findsOneWidget);
    expect(find.textContaining('A Court of Session may acquit'), findsNothing);
    await t.ensureVisible(find.text('The same answer in English'));
    await t.pumpAndSettle();
    await t.tap(find.text('The same answer in English'));
    await t.pumpAndSettle();
    expect(find.textContaining('A Court of Session may acquit'), findsOneWidget);
  });
  // D-423: the reply, written for the reader and checked again on the server
  Map<String, dynamic> withReply({Map? question}) => _answer()
    ..['reply'] = {
      'version': 'nizam.reply/1',
      'answer_type': 'direct',
      'composed': false,
      'short': [
        {'text': 'The court can acquit you at any stage.', 'citations': ['E1'], 'by': 'reply'}
      ],
      'sections': [
        {
          'heading': 'When the court can do this',
          'lines': [
            {'text': 'Only if there is no chance you will be convicted.', 'citations': ['E1'], 'by': 'reply'}
          ]
        }
      ],
      'next_steps': [
        {'text': 'The law lets you ask the court for this.', 'citations': ['E1'], 'by': 'reply'}
      ],
      'changes_if': [],
      'limits': [
        {'text': 'Provided that the Court shall record its reasons.', 'citations': ['E1'], 'by': 'record'}
      ],
      'not_found': ['The laws found do not say how long the court may take.'],
      'question': question,
    };

  testWidgets('a reply shows the short answer first, the law in plain words, and the judgments under their cases',
      (t) async {
    await _pump(t, withReply());
    final text = _all(t);
    expect(text.indexOf('The court can acquit you'), lessThan(text.indexOf('Only if there is no chance')));
    expect(find.text('When the court can do this'), findsOneWidget);
    expect(find.text('What the law allows next'), findsOneWidget);
    expect(find.text('Conditions the law sets'), findsOneWidget);
    expect(text, contains('“Provided that the Court shall record its reasons.” [1]'));
    expect(find.text('Not found in the laws searched'), findsOneWidget);
    expect(text, isNot(contains('This provision lets the court acquit')));     // the claims are the record's, not shown twice
    expect(text, contains('The court held the power may be used'));            // the judgment's claims stay with its case
    expect(text, contains('A. v. The State'));
    // D-424: the law is named in the line, once, and every mention opens it
    expect(text, contains('The court can acquit you at any stage. Code of Criminal Procedure, 1898, s. 265K [1]'));
    expect(text, contains('Only if there is no chance you will be convicted. [1]'));
    expect(find.text('Legal information, not legal advice. Check the sources; for your own matter, consult an advocate.'),
        findsOneWidget);
  });

  testWidgets('a reply shows the whole list the law prints, what the law covers and the other law (D-424)', (t) async {
    final a = withReply();
    (a['citations'] as Map)['E7'] = {
      'handle': 'E7', 'kind': 'provision', 'key': 'p7', 'label': 'Rent Act, 1963, s. 17', 'law_title': 'Rent Act, 1963',
      'pinpoint': 's. 17', 'heading': 'Eviction of tenant',
    };
    (a['citations'] as Map)['E8'] = {
      'handle': 'E8', 'kind': 'provision', 'key': 'p8', 'label': 'Rent Act, 1963, s. 1', 'law_title': 'Rent Act, 1963',
      'pinpoint': 's. 1', 'heading': 'Extent',
    };
    (a['reply'] as Map).addAll(<String, Object?>{
      'lists': [
        {
          'citation': 'E1',
          'opener': 'The Controller shall make an order if he is satisfied that—',
          'items': [
            for (var i = 1; i <= 14; i++) {'depth': i == 2 ? 1 : 0, 'label': '$i', 'text': 'ground number $i;'}
          ],
          'tail': ['Provided that he may give time.'],
        }
      ],
      'applies': [
        {'text': 'It extends to the whole of the Punjab except cantonments.', 'citations': ['E1'], 'by': 'record'}
      ],
      'procedure': [
        {'text': 'The Controller shall issue a notice.', 'citations': ['E1'], 'by': 'record'}
      ],
      'times': [
        {'text': 'a written reply within fifteen days of the notice', 'citations': ['E1'], 'by': 'record'}
      ],
      'other_laws': [
        {
          'citation': 'E7',
          'applies': [
            {'text': 'It extends to all the cantonments in Pakistan.', 'citations': ['E8']}
          ]
        }
      ],
    });
    await _pump(t, a);
    expect(find.text('The full list in the law'), findsOneWidget);
    expect(_all(t), contains('ground number 12;'));
    expect(_all(t), isNot(contains('ground number 13;')));
    await t.ensureVisible(find.text('Show all 14'));
    await t.tap(find.text('Show all 14'));
    await t.pump();
    final text = _all(t);
    expect(text, contains('(14) ground number 14;'));
    expect(text, contains('Provided that he may give time.'));
    expect(find.text('Who and what this law covers'), findsOneWidget);
    expect(find.text('How an application is heard'), findsOneWidget);
    // D-425: a deadline stands before the grounds and the rest of the answer
    expect(text.indexOf('Time limits the law sets'), greaterThan(-1));
    expect(text.indexOf('Time limits the law sets'), lessThan(text.indexOf('The full list in the law')));
    expect(text, contains('“a written reply within fifteen days of the notice”'));
    expect(text, contains('Eviction of tenant: Rent Act, 1963, s. 17 '));
    expect(text, contains('“It extends to all the cantonments in Pakistan.” s. 1 '));        // same law: its section alone
  });

  testWidgets('the reply asks one question, with tap answers that answer it', (t) async {
    String? asked;
    String? tapped;
    await t.pumpWidget(MaterialApp(home: Scaffold(body: SingleChildScrollView(child: AnswerBody(
        withReply(question: {'fact': 'F1', 'text': 'Has the charge been framed?', 'options': ['Yes', 'Not yet']}),
        onAnswerFact: (q, [o]) {
          asked = q;
          tapped = o;
        })))));
    expect(find.text('Has the charge been framed?'), findsOneWidget);
    expect(find.text('It depends on'), findsNothing);
    await t.ensureVisible(find.text('Not yet'));
    await t.tap(find.text('Not yet'));
    expect(asked, 'Has the charge been framed?');
    expect(tapped, 'Not yet');
  });

  // D-432: four readers, one record
  test('every reader is shown every part a reply can carry, each once', () {
    for (final m in ReadingMode.values) {
      final keys = [for (final (k, _) in m.answerParts) k];
      expect(keys.toSet(), replyParts, reason: m.name);
      expect(keys.length, replyParts.length, reason: m.name);
    }
    expect({for (final m in ReadingMode.values) m.apiLevel}, {'citizen', 'student', 'lawyer', 'judge'});
  });

  Map<String, dynamic> full() {
    final a = withReply();
    (a['reply'] as Map).addAll(<String, Object?>{
      'times': [
        {'text': 'within fifteen days of the notice', 'citations': ['E1'], 'by': 'record'}
      ],
      'changes_if': [
        {'text': 'It is different before the charge.', 'citations': ['E1'], 'by': 'reply'}
      ],
      'procedure': [
        {'text': 'The Court shall hear the prosecutor.', 'citations': ['E1'], 'by': 'record'}
      ],
    });
    return a;
  }

  Future<String> shown(WidgetTester t, ReadingMode m) async {
    await t.pumpWidget(MaterialApp(home: Scaffold(body: SingleChildScrollView(child: AnswerBody(full(), key: ValueKey(m), mode: m)))));
    return _all(t);
  }

  testWidgets('a mode moves and renames the parts and never drops a word of the answer', (t) async {
    const words = [
      'The court can acquit you at any stage.', 'Only if there is no chance you will be convicted.',
      'The law lets you ask the court for this.', 'It is different before the charge.',
      'within fifteen days of the notice', 'The Court shall hear the prosecutor.',
      'Provided that the Court shall record its reasons.', 'The court held the power may be used',
      'The laws found do not say how long the court may take.',
    ];
    for (final m in ReadingMode.values) {
      final text = await shown(t, m);
      for (final w in words) {
        expect(text, contains(w), reason: '${m.name}: $w');
      }
      expect(text.indexOf(words.first), lessThan(text.indexOf(words[1])), reason: m.name);
      for (final (k, title) in m.answerParts) {
        if (const {'times', 'next_steps', 'changes_if', 'limits', 'procedure', 'not_found'}.contains(k)) {
          expect(find.text(title!), findsOneWidget, reason: '${m.name}: $k');
        }
      }
      expect(t.takeException(), isNull);
    }
  });

  testWidgets('the advocate reads the time limit first, the judge the provisos before the powers', (t) async {
    final l = await shown(t, ReadingMode.lawyer);
    expect(l.indexOf('within fifteen days'), lessThan(l.indexOf('Only if there is no chance')));
    final j = await shown(t, ReadingMode.judge);
    expect(j.indexOf('Provided that the Court'), lessThan(j.indexOf('The law lets you ask')));
  });

  testWidgets('the advocate and the judge see the date, place and standing above the answer, and copy the citations', (t) async {
    String? copied;
    t.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, (c) async {
      if (c.method == 'Clipboard.setData') copied = (c.arguments as Map)['text'] as String;
      return null;
    });
    addTearDown(() => t.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, null));
    final text = await shown(t, ReadingMode.judge);
    expect(find.byType(RecordPanel), findsOneWidget);
    expect(find.text('Law read as at 2026-12-14, for Punjab, with federal law'), findsOneWidget);
    expect(find.text('Code of Criminal Procedure, 1898, s. 265K: In force on 2026-12-14 (as recorded)'), findsOneWidget);
    expect(text.indexOf('Law read as at'), lessThan(text.indexOf('The court can acquit you')));
    await t.ensureVisible(find.text('Copy citations'));
    await t.tap(find.text('Copy citations'));
    await t.pump();
    expect(copied, contains('Code of Criminal Procedure, 1898, s. 265K'));
    expect(copied, contains('A. v. The State'));
    await shown(t, ReadingMode.everyday);
    expect(find.byType(RecordPanel), findsNothing);
    expect(find.text('Copy citations'), findsNothing);
  });

  testWidgets('the student revises from the provision itself, its quoted words behind a tap', (t) async {
    await shown(t, ReadingMode.student);
    expect(find.textContaining('Revise:'), findsOneWidget);
    await shown(t, ReadingMode.lawyer);
    expect(find.textContaining('Revise:'), findsNothing);
  });

  test('a law in force only by presumption is never called in force, and a repeal is named (D-432)', () {
    String line(String status, String currency, String reason) => lawStatusLine(
        {'status': status, 'currency': currency, 'currency_reason': reason, 'as_of': '2026-12-14'})!;
    expect(line('in_force', 'current', 'owner_presumption_in_force'), startsWith('Treated as in force on 2026-12-14: no repeal recorded'));
    expect(line('in_force', 'current', 'commences_at_once'), 'In force on 2026-12-14 (as recorded)');
    expect(line('unknown', 'not_current', 'repealed_date_not_established'), startsWith('Not law as at 2026-12-14 (repealed): check'));
    expect(line('in_force', 'not_current', 'replaced_by_later_act'), startsWith('Not law as at 2026-12-14 (replaced)'));
    expect(line('unknown', 'historical', 'pre_1947_text_not_in_official_consolidation'), startsWith('Historical text'));
  });
}
