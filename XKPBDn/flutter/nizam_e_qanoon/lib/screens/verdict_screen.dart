import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/characters.dart';
import '../models/models.dart';
import '../engine/trial_engine.dart';
import '../widgets/widgets.dart';

/// Screen 4 — Verdict, scorecard, judge feedback, opponent hallway comment.
class VerdictScreen extends StatefulWidget {
  final String lang, side;
  final VerdictResult verdict;
  final TrialEngine engine;
  final VoidCallback onRetry, onNewCase;
  final AppMode appMode;
  const VerdictScreen({
    super.key,
    required this.lang,
    required this.side,
    required this.verdict,
    required this.engine,
    required this.onRetry,
    required this.onNewCase,
    this.appMode = AppMode.trial,
  });

  @override
  State<VerdictScreen> createState() => _VerdictScreenState();
}

class _VerdictScreenState extends State<VerdictScreen> with SingleTickerProviderStateMixin {
  late TabController _tabs;
  Scorecard? _card;
  CoachReport? _coach;
  bool _loading = true;
  bool _coachLoading = false;

  bool get acquittal => widget.verdict.outcome == 'acquittal' || widget.verdict.outcome == 'allowed';
  bool get _isAppeal => widget.appMode == AppMode.appeal;
  String get sideLabel => widget.side == 'defense' ? 'Defence' : 'Prosecution';

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 4, vsync: this);
    _fetchScorecard();
  }

  Future<void> _fetchScorecard() async {
    final card = await widget.engine.getScorecard();
    if (mounted) setState(() { _card = card; _loading = false; });
  }

  Future<void> _fetchCoach() async {
    if (_coach != null || _coachLoading) return;
    setState(() => _coachLoading = true);
    final report = await widget.engine.getCoachReport();
    if (mounted) setState(() { _coach = report; _coachLoading = false; });
  }

  @override
  void dispose() { _tabs.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      // Verdict hero
      _VerdictHero(acquittal: acquittal, lang: widget.lang, isAppeal: _isAppeal),
      // Tabs
      TabBar(
        controller: _tabs,
        labelColor: AppScheme.light.text,
        unselectedLabelColor: AppScheme.light.text3,
        labelStyle: AppType.sans(size: 13, weight: FontWeight.w700),
        indicator: BoxDecoration(
          color: AppScheme.light.surface2,
          borderRadius: BorderRadius.circular(9),
          boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.06), blurRadius: 4)],
        ),
        indicatorPadding: const EdgeInsets.symmetric(vertical: 4, horizontal: -4),
        tabs: [
          Tab(text: _isAppeal ? 'The Judgment' : 'The Order'),
          const Tab(text: 'In Chambers'),
          Tab(text: _isAppeal ? 'The Corridor' : 'The Hallway'),
          const Tab(icon: Icon(Icons.sports_score, size: 16), text: 'Coach'),
        ],
      ),
      Expanded(
        child: TabBarView(
          controller: _tabs,
          children: [
            _OrderTab(verdict: widget.verdict, lang: widget.lang),
            _loading
                ? const Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
                    CircularProgressIndicator(color: AppColors.gold),
                    SizedBox(height: 14),
                    Text('The Court is preparing your assessment…', style: TextStyle(fontSize: 13.5, color: Color(0xFF8A8270))),
                  ]))
                : _FeedbackTab(card: _card!, lang: widget.lang),
            _loading
                ? const Center(child: CircularProgressIndicator(color: AppColors.gold))
                : _HallwayTab(card: _card!),
            _CoachTab(
              coach: _coach,
              loading: _coachLoading,
              onLoad: _fetchCoach,
            ),
          ],
        ),
      ),
      // Footer buttons
      Container(
        padding: const EdgeInsets.all(13),
        decoration: BoxDecoration(
          color: Colors.white,
          border: Border(top: BorderSide(color: AppScheme.light.border)),
        ),
        child: Row(children: [
          Expanded(child: OutlinedButton.icon(
            onPressed: widget.onRetry,
            icon: const Icon(Icons.arrow_back, size: 16),
            label: const Text('Try Again'),
            style: OutlinedButton.styleFrom(
              padding: const EdgeInsets.symmetric(vertical: 12),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadii.card)),
            ),
          )),
          const SizedBox(width: 9),
          Expanded(child: ElevatedButton.icon(
            onPressed: widget.onNewCase,
            icon: const Icon(Icons.balance, size: 16),
            label: const Text('New Case'),
            style: ElevatedButton.styleFrom(
              backgroundColor: AppColors.green, foregroundColor: Colors.white,
              padding: const EdgeInsets.symmetric(vertical: 12),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadii.card)),
            ),
          )),
        ]),
      ),
    ]);
  }
}

// ============================================================
//  Verdict hero banner
// ============================================================

class _VerdictHero extends StatelessWidget {
  final bool acquittal;
  final bool isAppeal;
  final String lang;
  const _VerdictHero({required this.acquittal, required this.lang, this.isAppeal = false});

  @override
  Widget build(BuildContext context) {
    final headline = isAppeal
        ? (acquittal ? 'ALLOWED' : 'DISMISSED')
        : (acquittal ? 'ACQUITTAL' : 'CONVICTION');
    final headlineUr = isAppeal
        ? (acquittal ? 'اپیل منظور' : 'اپیل مسترد')
        : (acquittal ? 'بریت' : 'سزا');
    final bannerLabel = isAppeal ? 'APPEAL DECISION' : 'VERDICT';

    return Container(
      padding: const EdgeInsets.all(18),
      decoration: const BoxDecoration(
        gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
            colors: [Color(0xFF20203C), Color(0xFF16162A)]),
      ),
      child: Row(children: [
        // Judge portrait
        Container(
          width: 104, height: 122,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(13),
            border: Border.all(color: AppColors.gold, width: 2.5),
            boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.5), blurRadius: 20, offset: const Offset(0, 8))],
          ),
          clipBehavior: Clip.antiAlias,
          child: CharacterImage(
            assetPath: judgeAsset('verdict'),
            who: Speaker.judge,
            fit: BoxFit.cover,
            alignment: const Alignment(0, -0.2),
          ),
        ),
        const SizedBox(width: 14),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(bannerLabel, style: AppType.serif(size: 13, color: AppColors.gold).copyWith(letterSpacing: 5)),
          const SizedBox(height: 4),
          Text(
            headline,
            style: AppType.serif(size: isAppeal ? 28 : 34, weight: FontWeight.w900,
                color: acquittal ? const Color(0xFF7CE08A) : const Color(0xFFFF6B6B)).copyWith(letterSpacing: 0.5),
          ),
          if (lang != 'en')
            Directionality(textDirection: TextDirection.rtl,
                child: Text(headlineUr,
                    style: AppType.urdu(size: 18, color: Colors.white.withOpacity(0.8)))),
        ])),
      ]),
    );
  }
}

// ============================================================
//  The Order tab
// ============================================================

class _OrderTab extends StatelessWidget {
  final VerdictResult verdict;
  final String lang;
  const _OrderTab({required this.verdict, required this.lang});

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Container(
        padding: const EdgeInsets.all(22),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(AppRadii.card),
          border: Border.all(color: AppScheme.light.border),
          boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.06), blurRadius: 8)],
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          // Gold top border accent
          Container(height: 4, width: 60, decoration: BoxDecoration(color: AppColors.gold, borderRadius: BorderRadius.circular(2))),
          const SizedBox(height: 16),
          ...verdict.text.split('\n').where((p) => p.trim().isNotEmpty).map((p) => Padding(
                padding: const EdgeInsets.only(bottom: 13),
                child: Text(p, style: AppType.sans(size: 14)),
              )),
          if ((lang == 'ur' || lang == 'both') && verdict.textUr != null) ...[
            Divider(color: AppScheme.light.border),
            const SizedBox(height: 8),
            Directionality(textDirection: TextDirection.rtl,
                child: Text(verdict.textUr!, style: AppType.urdu(size: 14, color: AppScheme.light.text2))),
          ],
          const SizedBox(height: 6),
          Align(
            alignment: Alignment.centerRight,
            child: Text('— Justice Khalil-ur-Rahman Malik',
                style: AppType.serif(size: 14, color: AppScheme.light.text2).copyWith(fontStyle: FontStyle.italic)),
          ),
        ]),
      ),
    ]);
  }
}

// ============================================================
//  In Chambers (feedback) tab
// ============================================================

class _FeedbackTab extends StatelessWidget {
  final Scorecard card;
  final String lang;
  const _FeedbackTab({required this.card, required this.lang});

  @override
  Widget build(BuildContext context) {
    final meters = [
      ('Legal Reasoning', 'قانونی استدلال', card.legal),
      ('Use of Precedent', 'نظائر کا استعمال', card.precedent),
      ('Persuasiveness', 'قائل کرنے کی صلاحیت', card.persuasion),
      ('Procedural Awareness', 'ضابطے کی آگاہی', card.procedure),
    ];

    return ListView(padding: const EdgeInsets.all(16), children: [
      // Intro card
      Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.gold.withOpacity(0.09),
          border: Border.all(color: AppColors.gold.withOpacity(0.25)),
          borderRadius: BorderRadius.circular(AppRadii.card),
        ),
        child: Row(children: [
          CirclePortrait(who: Speaker.judge, expr: 'amused'),
          const SizedBox(width: 12),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('"A word, counsel. Off the record."',
                style: AppType.serif(size: 16).copyWith(fontStyle: FontStyle.italic)),
            const SizedBox(height: 3),
            Text('Justice Malik, in chambers',
                style: AppType.sans(size: 11.5, color: AppScheme.light.text3)),
          ])),
        ]),
      ),
      const SizedBox(height: 16),

      // Meters
      ...meters.map((m) => _MeterCard(label: m.$1, labelUr: lang != 'en' ? m.$2 : null, item: m.$3)),

      // Overall
      const SizedBox(height: 14),
      Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          gradient: const LinearGradient(colors: [AppColors.green, Color(0xFF103E15)], begin: Alignment.topLeft, end: Alignment.bottomRight),
          borderRadius: BorderRadius.circular(AppRadii.card),
          boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.15), blurRadius: 14, offset: const Offset(0, 4))],
        ),
        child: Row(children: [
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('OVERALL', style: TextStyle(fontSize: 12, letterSpacing: 1, color: Colors.white.withOpacity(0.8))),
            Text('${card.total}', style: AppType.serif(size: 30, weight: FontWeight.w900, color: Colors.white)),
            Text('/40', style: AppType.sans(size: 14, color: Colors.white70)),
          ])),
          Container(
            width: 58, height: 58,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(16),
              color: Colors.white.withOpacity(0.15),
              border: Border.all(color: AppColors.gold, width: 2),
            ),
            alignment: Alignment.center,
            child: Text(card.grade, style: AppType.serif(size: 32, weight: FontWeight.w900, color: AppColors.gold)),
          ),
        ]),
      ),
      const SizedBox(height: 10),
      Text('"${card.overall}"',
          style: AppType.sans(size: 13.5, color: Colors.white).copyWith(fontStyle: FontStyle.italic)),
    ]);
  }
}

class _MeterCard extends StatelessWidget {
  final String label;
  final String? labelUr;
  final ScoreItem item;
  const _MeterCard({required this.label, this.labelUr, required this.item});

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 11),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(AppRadii.card),
        border: Border.all(color: AppScheme.light.border),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 4)],
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: Row(children: [
            Text(label, style: AppType.sans(size: 13.5, weight: FontWeight.w700)),
            if (labelUr != null) Text(' · ', style: TextStyle(color: AppScheme.light.text3)),
            if (labelUr != null) Text(labelUr!, style: AppType.urdu(size: 12, color: AppScheme.light.text3)),
          ])),
          Text('${item.score}', style: AppType.serif(size: 19, weight: FontWeight.w800, color: AppColors.green)),
          Text('/10', style: AppType.sans(size: 11, color: AppScheme.light.text3)),
        ]),
        const SizedBox(height: 9),
        ClipRRect(
          borderRadius: BorderRadius.circular(99),
          child: LinearProgressIndicator(
            value: item.score / 10,
            minHeight: 7,
            backgroundColor: AppScheme.light.border,
            valueColor: const AlwaysStoppedAnimation(AppColors.gold),
          ),
        ),
        const SizedBox(height: 9),
        Text('"${item.note}"',
            style: AppType.sans(size: 12.5, color: AppScheme.light.text2).copyWith(fontStyle: FontStyle.italic)),
      ]),
    );
  }
}

// ============================================================
//  Hallway tab (Zara's comment)
// ============================================================

class _HallwayTab extends StatelessWidget {
  final Scorecard card;
  const _HallwayTab({required this.card});

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.all(16), children: [
      Center(
        child: Container(
          width: 170, height: 200,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(16),
            border: Border.all(color: AppColors.prosecution, width: 2.5),
            boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.12), blurRadius: 14)],
          ),
          clipBehavior: Clip.antiAlias,
          child: CharacterImage(
            assetPath: zaraAsset('conceding'),
            who: Speaker.opponent,
            fit: BoxFit.cover,
            alignment: const Alignment(0, -0.15),
          ),
        ),
      ),
      const SizedBox(height: 14),
      Container(
        padding: const EdgeInsets.all(18),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(AppRadii.card),
          border: Border.all(color: AppScheme.light.border),
          boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.06), blurRadius: 8)],
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('Barrister Zara Jehangir', style: AppType.serif(size: 16)),
          Text('In the hallway, gown over her arm', style: AppType.sans(size: 11.5, color: AppScheme.light.text3)),
          const SizedBox(height: 11),
          Text('"${card.zara}"',
              style: AppType.sans(size: 14.5).copyWith(fontStyle: FontStyle.italic)),
        ]),
      ),
    ]);
  }
}

// ============================================================
//  AI Trial Coach tab
// ============================================================

class _CoachTab extends StatefulWidget {
  final CoachReport? coach;
  final bool loading;
  final VoidCallback onLoad;
  const _CoachTab({required this.coach, required this.loading, required this.onLoad});
  @override
  State<_CoachTab> createState() => _CoachTabState();
}

class _CoachTabState extends State<_CoachTab> {
  @override
  void initState() {
    super.initState();
    if (widget.coach == null && !widget.loading) widget.onLoad();
  }

  @override
  Widget build(BuildContext context) {
    if (widget.loading) {
      return const Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
        CircularProgressIndicator(color: AppColors.green),
        SizedBox(height: 14),
        Text('Your trial coach is reviewing the transcript…', style: TextStyle(fontSize: 13.5, color: Color(0xFF8A8270))),
      ]));
    }
    if (widget.coach == null) {
      return Center(child: ElevatedButton.icon(
        onPressed: widget.onLoad,
        icon: const Icon(Icons.sports_score),
        label: const Text('Get Coaching Report'),
        style: ElevatedButton.styleFrom(backgroundColor: AppColors.green, foregroundColor: Colors.white),
      ));
    }
    final c = widget.coach!;
    return ListView(padding: const EdgeInsets.all(16), children: [
      // Grade header
      Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          gradient: const LinearGradient(colors: [Color(0xFF1B3A1B), AppColors.green], begin: Alignment.topLeft, end: Alignment.bottomRight),
          borderRadius: BorderRadius.circular(AppRadii.card),
        ),
        child: Row(children: [
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text('TRIAL COACH REPORT', style: TextStyle(fontSize: 11, letterSpacing: 1, color: Colors.white.withOpacity(0.8))),
            const SizedBox(height: 4),
            Text('"${c.closingAdvice.split('.').first}."',
                style: const TextStyle(fontSize: 13, color: Colors.white, fontStyle: FontStyle.italic), maxLines: 2, overflow: TextOverflow.ellipsis),
          ])),
          const SizedBox(width: 12),
          CircleAvatar(radius: 28, backgroundColor: AppColors.gold,
            child: Text(c.overallGrade, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w900, color: Color(0xFF3A2C00)))),
        ]),
      ),
      const SizedBox(height: 16),

      // Strengths
      _CoachSection(
        icon: Icons.check_circle_outline, color: const Color(0xFF2E7D32),
        title: 'Strengths', items: c.strengths,
      ),
      const SizedBox(height: 12),

      // Weaknesses
      _CoachSection(
        icon: Icons.cancel_outlined, color: AppColors.prosecution,
        title: 'Weaknesses', items: c.weaknesses,
      ),
      const SizedBox(height: 12),

      // Missed opportunities
      _CoachSection(
        icon: Icons.lightbulb_outline, color: AppColors.gold,
        title: 'Missed Opportunities', items: c.missedOpportunities,
      ),
      const SizedBox(height: 14),

      // Specific advice cards
      _AdviceCard(title: 'Precedent Advice', icon: Icons.menu_book, text: c.precedentAdvice),
      const SizedBox(height: 10),
      _AdviceCard(title: 'Witness Technique', icon: Icons.record_voice_over, text: c.witnessTechnique),
      const SizedBox(height: 10),
      _AdviceCard(title: 'For Your Next Closing', icon: Icons.gavel, text: c.closingAdvice),
      const SizedBox(height: 10),
      _AdviceCard(title: 'Suggested Practice', icon: Icons.fitness_center, text: c.nextSteps, accentColor: AppColors.witnessBlue),
    ]);
  }
}

class _CoachSection extends StatelessWidget {
  final IconData icon;
  final Color color;
  final String title;
  final List<String> items;
  const _CoachSection({required this.icon, required this.color, required this.title, required this.items});

  @override
  Widget build(BuildContext context) {
    if (items.isEmpty) return const SizedBox.shrink();
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Icon(icon, size: 16, color: color),
        const SizedBox(width: 7),
        Text(title.toUpperCase(), style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w800, color: color, letterSpacing: 0.6)),
      ]),
      const SizedBox(height: 8),
      ...items.map((item) => Padding(
        padding: const EdgeInsets.only(bottom: 7),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(icon, size: 13, color: color.withOpacity(0.7)),
          const SizedBox(width: 8),
          Expanded(child: Text(item, style: AppType.sans(size: 13, color: AppScheme.light.text2))),
        ]),
      )),
    ]);
  }
}

class _AdviceCard extends StatelessWidget {
  final String title, text;
  final IconData icon;
  final Color accentColor;
  const _AdviceCard({required this.title, required this.icon, required this.text, this.accentColor = AppColors.green});

  @override
  Widget build(BuildContext context) {
    if (text.isEmpty) return const SizedBox.shrink();
    return Container(
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(AppRadii.card),
        border: Border.all(color: AppScheme.light.border),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 4)],
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Icon(icon, size: 15, color: accentColor),
          const SizedBox(width: 7),
          Text(title, style: AppType.sans(size: 13, weight: FontWeight.w700, color: accentColor)),
        ]),
        const SizedBox(height: 8),
        Text(text, style: AppType.sans(size: 13, color: AppScheme.light.text2)),
      ]),
    );
  }
}
