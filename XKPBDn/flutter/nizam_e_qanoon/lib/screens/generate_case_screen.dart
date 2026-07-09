import 'package:flutter/material.dart';
import '../theme.dart';
import '../models/models.dart';
import '../services/agent_service.dart';

/// AI-powered case generator — lets students generate novel practice cases.
class GenerateCaseScreen extends StatefulWidget {
  const GenerateCaseScreen({super.key});
  @override
  State<GenerateCaseScreen> createState() => _GenerateCaseScreenState();
}

class _GenerateCaseScreenState extends State<GenerateCaseScreen> {
  final _agent = AgentService();
  final _notesCtrl = TextEditingController();

  String _caseType = 'criminal';
  String _difficulty = 'intermediate';
  bool _loading = false;
  GeneratedCase? _result;
  String? _error;

  @override
  void dispose() {
    _notesCtrl.dispose();
    super.dispose();
  }

  Future<void> _generate() async {
    setState(() { _loading = true; _error = null; _result = null; });
    try {
      final c = await _agent.generateCase(
        caseType: _caseType,
        difficulty: _difficulty,
        extraNotes: _notesCtrl.text.trim(),
      );
      setState(() { _result = c; _loading = false; });
    } catch (e) {
      setState(() { _error = 'Generation failed — is the backend running?'; _loading = false; });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppScheme.light.bg,
      appBar: AppBar(
        backgroundColor: AppColors.green,
        foregroundColor: Colors.white,
        elevation: 0,
        title: Text('AI Case Lab', style: AppType.serif(size: 18, color: Colors.white)),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text('Generate a Practice Case', style: AppType.serif(size: 22)),
          const SizedBox(height: 6),
          Text(
            'The AI will craft a realistic Pakistani court case with witnesses, exhibits, and legal issues.',
            style: AppType.sans(size: 14, color: AppScheme.light.text2),
          ),
          const SizedBox(height: 22),

          _Label('Case Type'),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8, runSpacing: 8,
            children: const [
              ('criminal',       'Criminal',       AppColors.catCriminal),
              ('civil',          'Civil',          AppColors.catCivil),
              ('family',         'Family',         AppColors.catFamily),
              ('constitutional', 'Constitutional', AppColors.catConstitution),
              ('labour',         'Labour',         AppColors.catLabour),
            ].map<Widget>((t) => _Chip(
              label: t.$2, color: t.$3,
              selected: _caseType == t.$1,
              onTap: () => setState(() => _caseType = t.$1),
            )).toList(),
          ),
          const SizedBox(height: 18),

          _Label('Difficulty'),
          const SizedBox(height: 8),
          Row(
            children: const [
              ('beginner',     'Beginner',     AppColors.diffBeginner),
              ('intermediate', 'Intermediate', AppColors.diffIntermediate),
              ('advanced',     'Advanced',     AppColors.diffAdvanced),
            ].map<Widget>((t) => Expanded(
              child: Padding(
                padding: const EdgeInsets.only(right: 8),
                child: _Chip(
                  label: t.$2, color: t.$3,
                  selected: _difficulty == t.$1,
                  onTap: () => setState(() => _difficulty = t.$1),
                ),
              ),
            )).toList(),
          ),
          const SizedBox(height: 18),

          _Label('Extra Notes (optional)'),
          const SizedBox(height: 8),
          TextField(
            controller: _notesCtrl,
            maxLines: 2,
            style: AppType.sans(size: 14),
            decoration: InputDecoration(
              hintText: 'e.g. Include a disputed promissory note and two hostile witnesses',
              hintStyle: AppType.sans(size: 13, color: AppScheme.light.text3),
              filled: true, fillColor: Colors.white,
              contentPadding: const EdgeInsets.all(12),
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppRadii.card),
                borderSide: BorderSide(color: AppScheme.light.border),
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(AppRadii.card),
                borderSide: BorderSide(color: AppScheme.light.border),
              ),
            ),
          ),
          const SizedBox(height: 20),

          SizedBox(
            width: double.infinity,
            child: ElevatedButton.icon(
              onPressed: _loading ? null : _generate,
              icon: _loading
                  ? const SizedBox(width: 18, height: 18,
                      child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
                  : const Icon(Icons.auto_awesome),
              label: Text(_loading ? 'Generating…' : 'Generate Case',
                  style: const TextStyle(fontWeight: FontWeight.w700)),
              style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.green, foregroundColor: Colors.white,
                padding: const EdgeInsets.symmetric(vertical: 14),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadii.card)),
              ),
            ),
          ),

          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: AppType.sans(size: 13, color: AppColors.catCriminal)),
          ],

          if (_result != null) ...[
            const SizedBox(height: 28),
            _CaseResult(c: _result!),
          ],
        ],
      ),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Result display
// ─────────────────────────────────────────────────────────────────────────────

class _CaseResult extends StatelessWidget {
  final GeneratedCase c;
  const _CaseResult({required this.c});

  @override
  Widget build(BuildContext context) {
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(c.title, style: AppType.serif(size: 20)),
        const SizedBox(height: 4),
        Text(c.court, style: AppType.sans(size: 13, color: AppScheme.light.text2)),
        const SizedBox(height: 10),
        Wrap(spacing: 8, runSpacing: 6, children: [
          _Badge(c.chargeSection, AppColors.catCriminal),
          _Badge(c.difficulty, AppColors.diffIntermediate),
          _Badge(c.category, AppColors.catCivil),
          _Badge(c.burdenOfProof, AppColors.witnessBlue),
        ]),
      ])),
      const SizedBox(height: 12),

      _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        _CardTitle('Facts of the Case'),
        const SizedBox(height: 8),
        Text(c.factsSummary, style: AppType.sans(size: 13.5)),
      ])),
      const SizedBox(height: 12),

      if (c.legalIssues.isNotEmpty) ...[
        _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _CardTitle('Legal Issues to Navigate'),
          const SizedBox(height: 8),
          ...c.legalIssues.asMap().entries.map((e) => Padding(
            padding: const EdgeInsets.only(bottom: 7),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Container(
                width: 22, height: 22,
                margin: const EdgeInsets.only(right: 9, top: 1),
                decoration: const BoxDecoration(
                  color: Color(0x1A1B5E20), shape: BoxShape.circle),
                alignment: Alignment.center,
                child: Text('${e.key + 1}',
                    style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: AppColors.green)),
              ),
              Expanded(child: Text(e.value, style: AppType.sans(size: 13.5))),
            ]),
          )),
        ])),
        const SizedBox(height: 12),
      ],

      Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(child: _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _CardTitle('Prosecution', color: AppColors.prosecution),
          const SizedBox(height: 8),
          Text(c.prosecutionCase, style: AppType.sans(size: 13)),
        ]))),
        const SizedBox(width: 10),
        Expanded(child: _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _CardTitle('Defence', color: AppColors.defense),
          const SizedBox(height: 8),
          Text(c.defenceCase, style: AppType.sans(size: 13)),
        ]))),
      ]),

      if (c.keyPrecedents.isNotEmpty) ...[
        const SizedBox(height: 12),
        _Card(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          _CardTitle('Key Precedents'),
          const SizedBox(height: 8),
          ...c.keyPrecedents.map((p) => Padding(
            padding: const EdgeInsets.only(bottom: 5),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Padding(
                padding: EdgeInsets.only(top: 2, right: 8),
                child: Icon(Icons.gavel, size: 14, color: AppColors.goldSoft),
              ),
              Expanded(child: Text(p, style: AppType.sans(size: 13))),
            ]),
          )),
        ])),
      ],
      const SizedBox(height: 24),
    ]);
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Shared small widgets
// ─────────────────────────────────────────────────────────────────────────────

class _Label extends StatelessWidget {
  final String text;
  const _Label(this.text);
  @override
  Widget build(BuildContext context) =>
      Text(text, style: AppType.sans(size: 13, weight: FontWeight.w700, color: AppScheme.light.text2));
}

class _Chip extends StatelessWidget {
  final String label;
  final Color color;
  final bool selected;
  final VoidCallback onTap;
  const _Chip({required this.label, required this.color, required this.selected, required this.onTap});
  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 9),
        decoration: BoxDecoration(
          color: selected ? color.withOpacity(0.12) : Colors.white,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: selected ? color : AppScheme.light.border, width: 1.5),
        ),
        child: Text(label,
            textAlign: TextAlign.center,
            style: AppType.sans(size: 13, weight: FontWeight.w600,
                color: selected ? color : AppScheme.light.text2)),
      ),
    );
  }
}

class _Card extends StatelessWidget {
  final Widget child;
  const _Card({required this.child});
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(
      color: Colors.white,
      borderRadius: BorderRadius.circular(AppRadii.card),
      border: Border.all(color: AppScheme.light.border),
      boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.04), blurRadius: 6, offset: const Offset(0, 2))],
    ),
    child: child,
  );
}

class _CardTitle extends StatelessWidget {
  final String text;
  final Color? color;
  const _CardTitle(this.text, {this.color});
  @override
  Widget build(BuildContext context) => Text(text,
      style: AppType.sans(size: 12, weight: FontWeight.w800,
          color: color ?? AppScheme.light.text3));
}

class _Badge extends StatelessWidget {
  final String label;
  final Color color;
  const _Badge(this.label, this.color);
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
    decoration: BoxDecoration(color: color.withOpacity(0.12), borderRadius: BorderRadius.circular(6)),
    child: Text(label, style: AppType.sans(size: 11.5, weight: FontWeight.w700, color: color)),
  );
}
