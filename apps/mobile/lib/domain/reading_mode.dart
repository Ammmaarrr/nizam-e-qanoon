/// Reading modes (client domain: pure). Doc 13 §02: "model circumstances and capabilities, not decorative personas";
/// the everyday view is "progressive disclosure, not information deletion" and a professional view "increases
/// evidence density and tools, not legal certainty". So a mode changes density, defaults and tools -- never which
/// law is served, never a status, never a qualification. It is a reading preference, not an identity: choosing
/// "Judge" verifies nothing and unlocks nothing (doc 13 §00, possession of a phone is not professional identity).
///
/// D-432: the mode also says who an answer is written for ([apiLevel], the server's own reply policy for that reader)
/// and in what order its parts are shown ([answerParts]). Every part a reply carries is in every reader's list, so a
/// mode can move a condition or rename its heading but can never leave it out; a test holds that.
library;

/// The parts a reply can carry, in the server's own keys, besides the short answer (always first).
const replyParts = {
  'times', 'sections', 'next_steps', 'procedure', 'changes_if', 'lists', 'applies', 'limits', 'other_laws',
  'judgments', 'not_found',
};

enum ReadingMode { everyday, student, lawyer, judge }

extension ReadingModeTraits on ReadingMode {
  String get label => switch (this) {
        ReadingMode.everyday => 'Everyday',
        ReadingMode.student => 'Student',
        ReadingMode.lawyer => 'Lawyer',
        ReadingMode.judge => 'Judge',
      };

  String get description => switch (this) {
        ReadingMode.everyday =>
          'Larger text and plain wording. Every status and qualification is still shown.',
        ReadingMode.student => 'Parts and chapters stay in view, with citations to note down.',
        ReadingMode.lawyer => 'Denser lists, citations with one-tap copy, source pages inline.',
        ReadingMode.judge =>
          'As lawyer, plus a record panel above the text: the date it is read at, the territory, and the '
              'recorded basis of the law\'s status.',
      };

  /// The reader the server writes for (POST /v1/answers `reading_level`).
  String get apiLevel => switch (this) {
        ReadingMode.everyday => 'citizen',
        ReadingMode.student => 'student',
        ReadingMode.lawyer => 'lawyer',
        ReadingMode.judge => 'judge',
      };

  /// Who picks this one, said on the Ask screen.
  String get askingAs => switch (this) {
        ReadingMode.everyday => 'I have a question about my own life',
        ReadingMode.student => 'I am studying law',
        ReadingMode.lawyer => 'I practise law',
        ReadingMode.judge => 'I sit as a judge or judicial officer',
      };

  /// What an answer looks like in this mode, in one line.
  String get answerShape => switch (this) {
        ReadingMode.everyday => 'Plain words, what the law allows next, and what would change the answer.',
        ReadingMode.student => 'The rule, how its parts fit together, the terms, and a list to revise from.',
        ReadingMode.lawyer => 'Time limits first, then elements, provisos, forum and authorities, with citations to copy.',
        ReadingMode.judge => 'What must be shown, exceptions, jurisdiction and authorities, stated neutrally.',
      };

  /// The order of an answer's parts, each with its heading (null: the part brings its own).
  List<(String, String?)> get answerParts => switch (this) {
        ReadingMode.everyday => const [
            ('times', 'Time limits the law sets'),
            ('sections', null),
            ('next_steps', 'What the law allows next'),
            ('procedure', 'How an application is heard'),
            ('changes_if', 'This changes if'),
            ('lists', 'The full list in the law'),
            ('applies', 'Who and what this law covers'),
            ('limits', 'Conditions the law sets'),
            ('other_laws', 'Another law may cover you instead'),
            ('not_found', 'Not found in the laws searched'),
            ('judgments', null),
          ],
        ReadingMode.student => const [
            ('sections', null),
            ('lists', 'The full list in the law'),
            ('limits', 'Exceptions and conditions, in the law\'s words'),
            ('next_steps', 'How it works in practice'),
            ('procedure', 'Procedure'),
            ('times', 'Time limits'),
            ('changes_if', 'What if'),
            ('judgments', null),
            ('applies', 'Where and to whom it applies'),
            ('other_laws', 'Compare: other laws on the subject'),
            ('not_found', 'Not found in the laws searched'),
          ],
        ReadingMode.lawyer => const [
            ('times', 'Time'),
            ('sections', null),
            ('limits', 'Provisos and conditions, as enacted'),
            ('lists', 'Grounds and items, as enacted'),
            ('next_steps', 'Remedies and forum'),
            ('procedure', 'Procedure, as enacted'),
            ('judgments', null),
            ('changes_if', 'Facts the outcome turns on'),
            ('applies', 'Application and extent'),
            ('other_laws', 'Other laws on the subject'),
            ('not_found', 'Not found in the laws searched'),
          ],
        ReadingMode.judge => const [
            ('sections', null),
            ('limits', 'Provisos and conditions, as enacted'),
            ('lists', 'Grounds and items, as enacted'),
            ('procedure', 'Procedure, as enacted'),
            ('times', 'Time'),
            ('next_steps', 'Powers and duties'),
            ('judgments', null),
            ('changes_if', 'Findings the result turns on'),
            ('applies', 'Application and extent'),
            ('other_laws', 'Other laws on the subject'),
            ('not_found', 'Not found in the laws searched'),
          ],
      };

  /// The date and place an answer was read for, and each cited law's standing, set above the answer.
  bool get showRecordPanel => this == ReadingMode.lawyer || this == ReadingMode.judge;

  /// A list to revise from: each source's heading, its quoted words behind a tap.
  bool get showRevision => this == ReadingMode.student;

  /// Added to the reader's chosen size.
  double get sizeDelta => switch (this) {
        ReadingMode.everyday => 2,
        ReadingMode.student => 0,
        ReadingMode.lawyer => -1,
        ReadingMode.judge => -1,
      };

  /// Part/Chapter headings inside a law's section list.
  bool get showGroups => this != ReadingMode.everyday;

  /// The citation, rendered by the server from the records (INV-1), shown with each section.
  bool get showCitation => this != ReadingMode.everyday;

  /// One-tap copy of that citation.
  bool get copyCitation => this == ReadingMode.lawyer || this == ReadingMode.judge;

  /// Compact section rows.
  bool get compact => this == ReadingMode.lawyer || this == ReadingMode.judge;

  /// The as-at date and the serving reason code beside the status.
  bool get showTemporal => this == ReadingMode.judge;

  /// PDF page numbers beside each section.
  bool get showPages => this == ReadingMode.lawyer || this == ReadingMode.judge;
}
