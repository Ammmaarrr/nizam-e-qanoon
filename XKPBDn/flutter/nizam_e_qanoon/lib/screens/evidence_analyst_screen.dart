import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/cases.dart';
import '../models/models.dart';
import '../services/agent_service.dart';

/// AI evidence analyst — extract facts, contradictions, and admissibility issues
/// from any exhibit or pasted document text.
class EvidenceAnalystScreen extends StatefulWidget {
  const EvidenceAnalystScreen({super.key});
  @override
  State<EvidenceAnalystScreen> createState() => _EvidenceAnalystScreenState();
}

class _EvidenceAnalystScreenState extends State<EvidenceAnalystScreen>
    with SingleTickerProviderStateMixin {
  final _agent = AgentService();
  final _textCtrl = TextEditingController();
  late final TabController _tabs;

  Exhibit? _pickedExhibit;
  String _docType = 'FIR';
  bool _loading = false;
  Map<String, dynamic>? _result;
  String? _error;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 2, vsync: this);
    _tabs.addListener(() => setState(() { _result = null; _error = null; }));
  }

  @override
  void dispose() {
    _tabs.dispose();
    _textCtrl.dispose();
    super.dispose();
  }

  Future<void> _analyze() async {
    final String text;
    final String type;
    if (_tabs.index == 0) {
      if (_pickedExhibit == null) return;
      text = _pickedExhibit!.content;
      type = _pickedExhibit!.type;
    } else {
      text = _textCtrl.text.trim();
      if (text.isEmpty) return;
      type = _docType;
    }

    setState(() { _loading = true; _error = null; _result = null; });
    try {
      final r = await _agent.analyzeEvidence(documentText: text, docType: type);
      setState(() { _result = r; _loading = false; });
    } catch (e) {
      setState(() { _error = 'Analysis failed — is the backend running?'; _loading = false; });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AppScheme.light.bg,
      appBar: AppBar(
        backgroundColor: AppColors.witnessBlue,
        foregroundColor: Colors.white,
        elevation: 0,
        title: Text('Evidence Analyst', style: AppType.serif(size: 18, color: Colors.white)),
        bottom: TabBar(
          controller: _tabs,
          indicatorColor: AppColors.gold,
          labelColor: Colors.white,
          unselectedLabelColor: Colors.white60,
          tabs: const [
            Tab(icon: Icon(Icons.folder_open, size: 18), text: 'Case Exhibits'),
            Tab(icon: Icon(Icons.edit_note, size: 18), text: 'Custom Text'),
          ],
        ),
      ),
      body: TabBarView(
        controller: _tabs,
        children: [_exhibitTab(), _customTab()],
      ),
    );
  }

  // ── Tab 1: pick a case exhibit ───────────────────────────────────────────

  Widget _exhibitTab() {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Select an exhibit to analyse:',
            style: AppType.sans(size: 13, color: AppScheme.light.text2)),
        const SizedBox(height: 10),
        ...kCase1.exhibits.map((ex) => GestureDetector(
          onTap: () => setState(() { _pickedExhibit = ex; _result = null; }),
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 150),
            margin: const EdgeInsets.only(bottom: 10),
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: _pickedExhibit?.id == ex.id
                  ? AppColors.witnessBlue.withOpacity(0.07)
                  : Colors.white,
              borderRadius: BorderRadius.circular(AppRadii.card),
              border: Border.all(
                color: _pickedExhibit?.id == ex.id
                    ? AppColors.witnessBlue
                    : AppScheme.light.border,
                width: _pickedExhibit?.id == ex.id ? 2 : 1,
              ),
            ),
            child: Row(children: [
              Container(
                width: 44, height: 44,
                decoration: BoxDecoration(
                  color: AppColors.witnessBlue.withOpacity(0.1),
                  borderRadius: BorderRadius.circular(8),
                ),
                alignment: Alignment.center,
                child: Text(ex.id,
                    style: const TextStyle(fontSize: 10.5, fontWeight: FontWeight.w800,
                        color: AppColors.witnessBlue)),
              ),
              const SizedBox(width: 12),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(ex.name, style: AppType.sans(size: 14, weight: FontWeight.w600)),
                Text('${ex.type} · ${ex.dateLogged}',
                    style: AppType.sans(size: 12, color: AppScheme.light.text3)),
              ])),
              if (_pickedExhibit?.id == ex.id)
                const Icon(Icons.check_circle, size: 20, color: AppColors.witnessBlue),
            ]),
          ),
        )),
        const SizedBox(height: 6),
        _AnalyzeBtn(
          loading: _loading,
          enabled: _pickedExhibit != null,
          onTap: _analyze,
        ),
        if (_error != null) _ErrorText(_error!),
        if (_result != null) ...[const SizedBox(height: 20), _AnalysisResult(data: _result!)],
      ],
    );
  }

  // ── Tab 2: paste custom text ─────────────────────────────────────────────

  Widget _customTab() {
    const docTypes = ['FIR', 'Medical', 'Forensic', 'Documentary', 'Statute', 'Judgment'];
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Text('Document Type:', style: AppType.sans(size: 13, color: AppScheme.light.text2)),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8, runSpacing: 8,
          children: docTypes.map((t) => _TypeChip(
            label: t,
            selected: _docType == t,
            onTap: () => setState(() => _docType = t),
          )).toList(),
        ),
        const SizedBox(height: 14),
        Text('Paste document text:', style: AppType.sans(size: 13, color: AppScheme.light.text2)),
        const SizedBox(height: 8),
        TextField(
          controller: _textCtrl,
          maxLines: 8,
          style: AppType.sans(size: 13.5),
          decoration: InputDecoration(
            hintText: 'Paste the full document text here…',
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
        const SizedBox(height: 14),
        _AnalyzeBtn(loading: _loading, enabled: true, onTap: _analyze),
        if (_error != null) _ErrorText(_error!),
        if (_result != null) ...[const SizedBox(height: 20), _AnalysisResult(data: _result!)],
      ],
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Analysis result display
// ─────────────────────────────────────────────────────────────────────────────

class _AnalysisResult extends StatelessWidget {
  final Map<String, dynamic> data;
  const _AnalysisResult({required this.data});

  @override
  Widget build(BuildContext context) {
    final facts          = (data['facts_extracted']       as List?) ?? [];
    final contradictions = (data['contradictions_or_gaps'] as List?) ?? [];
    final missing        = (data['missing_evidence']       as List?) ?? [];
    final admissibility  = (data['admissibility_issues']   as List?) ?? [];
    final strength       = data['overall_strength']?.toString() ?? '';
    final note           = data['analyst_note']?.toString() ?? '';

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      // Overall strength banner
      Container(
        width: double.infinity,
        padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 14),
        decoration: BoxDecoration(
          color: AppColors.witnessBlue.withOpacity(0.08),
          borderRadius: BorderRadius.circular(AppRadii.card),
          border: Border.all(color: AppColors.witnessBlue.withOpacity(0.3)),
        ),
        child: Column(children: [
          Text('Overall Strength',
              style: AppType.sans(size: 12, weight: FontWeight.w700,
                  color: AppScheme.light.text3)),
          const SizedBox(height: 4),
          Text(strength, style: AppType.serif(size: 22, color: AppColors.witnessBlue)),
          if (note.isNotEmpty) ...[
            const SizedBox(height: 6),
            Text(note, style: AppType.sans(size: 12.5, color: AppScheme.light.text2),
                textAlign: TextAlign.center),
          ],
        ]),
      ),
      const SizedBox(height: 12),

      if (facts.isNotEmpty)
        _Section(
          title: 'Facts Extracted',
          icon: Icons.fact_check_outlined,
          color: AppColors.green,
          children: facts.map<Widget>((f) => _FactRow(f)).toList(),
        ),

      if (contradictions.isNotEmpty)
        _Section(
          title: 'Contradictions & Gaps',
          icon: Icons.warning_amber_rounded,
          color: AppColors.catCriminal,
          children: contradictions.map<Widget>((c) => _IssueRow(
            title: c['issue']?.toString() ?? '',
            sub:   c['implication']?.toString() ?? '',
            color: AppColors.catCriminal,
          )).toList(),
        ),

      if (missing.isNotEmpty)
        _Section(
          title: 'Missing Evidence',
          icon: Icons.search_off,
          color: AppColors.diffIntermediate,
          children: missing.map<Widget>((m) => _IssueRow(
            title: m['item']?.toString() ?? '',
            sub:   m['why_important']?.toString() ?? '',
            color: AppColors.diffIntermediate,
          )).toList(),
        ),

      if (admissibility.isNotEmpty)
        _Section(
          title: 'Admissibility Issues',
          icon: Icons.gavel,
          color: AppColors.catConstitution,
          children: admissibility.map<Widget>((a) {
            final title = a is Map
                ? (a['issue'] ?? a.toString())
                : a.toString();
            final sub = a is Map ? (a['section'] ?? '') : '';
            return _IssueRow(title: title.toString(), sub: sub.toString(),
                color: AppColors.catConstitution);
          }).toList(),
        ),

      const SizedBox(height: 16),
    ]);
  }
}

class _Section extends StatelessWidget {
  final String title;
  final IconData icon;
  final Color color;
  final List<Widget> children;
  const _Section({required this.title, required this.icon, required this.color, required this.children});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(AppRadii.card),
          border: Border.all(color: AppScheme.light.border),
        ),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Icon(icon, size: 16, color: color),
            const SizedBox(width: 7),
            Text(title, style: AppType.sans(size: 13, weight: FontWeight.w800, color: color)),
          ]),
          const SizedBox(height: 10),
          ...children,
        ]),
      ),
    );
  }
}

class _FactRow extends StatelessWidget {
  final dynamic f;
  const _FactRow(this.f);
  @override
  Widget build(BuildContext context) {
    final type = f['type']?.toString() ?? '';
    final fact = f['fact']?.toString() ?? '';
    final sig  = f['significance']?.toString() ?? '';
    return Padding(
      padding: const EdgeInsets.only(bottom: 9),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 2),
          margin: const EdgeInsets.only(top: 2, right: 8),
          decoration: BoxDecoration(
            color: AppColors.green.withOpacity(0.1),
            borderRadius: BorderRadius.circular(4),
          ),
          child: Text(type,
              style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700,
                  color: AppColors.green)),
        ),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(fact, style: AppType.sans(size: 13, weight: FontWeight.w600)),
          if (sig.isNotEmpty)
            Text(sig, style: AppType.sans(size: 12, color: AppScheme.light.text2)),
        ])),
      ]),
    );
  }
}

class _IssueRow extends StatelessWidget {
  final String title, sub;
  final Color color;
  const _IssueRow({required this.title, required this.sub, required this.color});
  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 9),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Container(
          width: 6, height: 6,
          margin: const EdgeInsets.only(top: 5, right: 10),
          decoration: BoxDecoration(color: color, shape: BoxShape.circle),
        ),
        Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(title, style: AppType.sans(size: 13, weight: FontWeight.w600)),
          if (sub.isNotEmpty)
            Text(sub, style: AppType.sans(size: 12, color: AppScheme.light.text2)),
        ])),
      ]),
    );
  }
}

// ─────────────────────────────────────────────────────────────────────────────
//  Small shared widgets
// ─────────────────────────────────────────────────────────────────────────────

class _TypeChip extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;
  const _TypeChip({required this.label, required this.selected, required this.onTap});
  @override
  Widget build(BuildContext context) {
    const c = AppColors.witnessBlue;
    return GestureDetector(
      onTap: onTap,
      child: AnimatedContainer(
        duration: const Duration(milliseconds: 150),
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          color: selected ? const Color(0x1A1D4E7A) : Colors.white,
          borderRadius: BorderRadius.circular(8),
          border: Border.all(color: selected ? c : AppScheme.light.border, width: 1.5),
        ),
        child: Text(label,
            style: AppType.sans(size: 12.5, weight: FontWeight.w600,
                color: selected ? c : AppScheme.light.text2)),
      ),
    );
  }
}

class _AnalyzeBtn extends StatelessWidget {
  final bool loading, enabled;
  final VoidCallback onTap;
  const _AnalyzeBtn({required this.loading, required this.enabled, required this.onTap});
  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: double.infinity,
      child: ElevatedButton.icon(
        onPressed: (!loading && enabled) ? onTap : null,
        icon: loading
            ? const SizedBox(width: 18, height: 18,
                child: CircularProgressIndicator(color: Colors.white, strokeWidth: 2))
            : const Icon(Icons.manage_search),
        label: Text(loading ? 'Analysing…' : 'Analyse Document',
            style: const TextStyle(fontWeight: FontWeight.w700)),
        style: ElevatedButton.styleFrom(
          backgroundColor: AppColors.witnessBlue,
          foregroundColor: Colors.white,
          padding: const EdgeInsets.symmetric(vertical: 14),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(AppRadii.card)),
        ),
      ),
    );
  }
}

class _ErrorText extends StatelessWidget {
  final String text;
  const _ErrorText(this.text);
  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(top: 10),
    child: Text(text, style: AppType.sans(size: 13, color: AppColors.catCriminal)),
  );
}
