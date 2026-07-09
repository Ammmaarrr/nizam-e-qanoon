import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/cases.dart';
import '../data/characters.dart';
import '../models/models.dart';
import '../engine/trial_engine.dart';
import '../services/voice_service.dart';
import '../widgets/widgets.dart';

/// Screen 3 — Courtroom session (visual-novel engine).
class CourtroomScreen extends StatefulWidget {
  final String lang;
  final TrialEngine engine;
  final VoiceService voice;
  final void Function(VerdictResult verdict) onVerdict;
  const CourtroomScreen({super.key, required this.lang, required this.engine, required this.voice, required this.onVerdict});

  @override
  State<CourtroomScreen> createState() => _CourtroomScreenState();
}

class _CourtroomScreenState extends State<CourtroomScreen> {
  final _inputCtrl = TextEditingController();
  final _scrollCtrl = ScrollController();
  bool _recording = false;

  TrialEngine get eng => widget.engine;
  VoiceService get voice => widget.voice;

  @override
  void initState() {
    super.initState();
    eng.addListener(_onEngineChange);
    voice.checkTtsAvailability();
    eng.start();
  }

  @override
  void dispose() {
    eng.removeListener(_onEngineChange);
    _inputCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  void _onEngineChange() {
    setState(() {});
    // when the engine signals verdictPending, fetch the verdict
    if (eng.mode == CourtMode.verdictPending) {
      _fetchVerdict();
    }
  }

  Future<void> _fetchVerdict() async {
    final result = await eng.getVerdict();
    widget.onVerdict(result);
  }

  void _submit({bool forceObject = false}) {
    eng.submitArgument(_inputCtrl.text, forceObject: forceObject);
    _inputCtrl.clear();
  }

  void _showExhibits(BuildContext context) {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => DraggableScrollableSheet(
        initialChildSize: 0.75,
        maxChildSize: 0.95,
        builder: (_, ctrl) => Container(
          decoration: const BoxDecoration(
            color: Color(0xFFFFFBF0),
            borderRadius: BorderRadius.vertical(top: Radius.circular(22)),
          ),
          child: Column(children: [
            Container(
              padding: const EdgeInsets.fromLTRB(18, 14, 18, 10),
              child: Row(children: [
                Icon(Icons.folder_open, color: AppColors.witnessBlue, size: 20),
                const SizedBox(width: 10),
                Expanded(child: Text('Exhibits on Record', style: AppType.serif(size: 18))),
                GestureDetector(
                  onTap: () => Navigator.pop(context),
                  child: Icon(Icons.close, color: AppScheme.light.text3),
                ),
              ]),
            ),
            Divider(color: AppScheme.light.border),
            Expanded(child: ListView(
              controller: ctrl,
              padding: const EdgeInsets.all(16),
              children: kCase1.exhibits
                  .map((e) => ExhibitCard(exhibit: e, lang: widget.lang))
                  .toList(),
            )),
          ]),
        ),
      ),
    );
  }

  void _submitWitnessQ() {
    eng.askWitness(_inputCtrl.text);
    _inputCtrl.clear();
  }

  Future<void> _toggleRecording() async {
    if (_recording) {
      final text = await voice.stopAndTranscribe();
      _inputCtrl.text = text;
      setState(() => _recording = false);
    } else {
      final ok = await voice.requestMicPermission();
      if (!ok) return;
      await voice.startRecording();
      setState(() => _recording = true);
    }
  }

  Speaker get _litWho {
    if (eng.mode == CourtMode.input) return Speaker.player;
    if (eng.mode == CourtMode.witnessInput) return Speaker.witness;
    if (eng.mode == CourtMode.thinking) return eng.thinkingWho ?? Speaker.judge;
    return eng.currentLine?.who ?? Speaker.judge;
  }

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      // Round bar
      Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 7),
        color: AppScheme.light.surface2,
        child: Row(children: [
          Expanded(child: Text('State vs. Ahmed Khan', style: AppType.serif(size: 12))),
          // Temperament meter
          TemperamentMeter(level: eng.temperament),
          const SizedBox(width: 8),
          // Exhibits button
          GestureDetector(
            onTap: () => _showExhibits(context),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
              decoration: BoxDecoration(
                color: AppColors.witnessBlue.withOpacity(0.1),
                borderRadius: BorderRadius.circular(8),
                border: Border.all(color: AppColors.witnessBlue.withOpacity(0.3)),
              ),
              child: Row(mainAxisSize: MainAxisSize.min, children: [
                Icon(Icons.folder_open, size: 13, color: AppColors.witnessBlue),
                const SizedBox(width: 4),
                Text('Exhibits', style: AppType.sans(size: 11, color: AppColors.witnessBlue, weight: FontWeight.w700)),
              ]),
            ),
          ),
          const SizedBox(width: 8),
          Text.rich(TextSpan(children: [
            TextSpan(text: 'R', style: AppType.sans(size: 12, color: AppScheme.light.text2)),
            TextSpan(text: '${eng.round}', style: AppType.sans(size: 12, weight: FontWeight.w700, color: AppColors.green)),
            TextSpan(text: '/${eng.rounds.length}', style: AppType.sans(size: 12, color: AppScheme.light.text2)),
          ])),
        ]),
      ),

      // Courtroom scene
      Expanded(flex: 5, child: _CourtroomScene(
        litWho: _litWho,
        witnessActive: eng.witnessActive,
        judgeExpr: eng.currentLine?.who == Speaker.judge ? eng.currentLine!.expr : 'neutral',
        zaraExpr: eng.currentLine?.who == Speaker.opponent ? eng.currentLine!.expr : 'neutral',
        witnessExpr: eng.currentLine?.who == Speaker.witness ? eng.currentLine!.expr : 'neutral',
        sideLabel: eng.sideLabel,
        scoreToast: eng.scoreToast,
        witnessLabel: eng.currentWitness?.name.split(' ').last ?? 'Witness',
      )),

      // Objection flash overlay
      if (eng.objectionFlash)
        _ObjectionFlash(),

      // Zara's dynamic objection banner
      if (eng.mode == CourtMode.zaraObjection && eng.pendingObjection != null)
        ZaraObjectionBanner(
          objection: eng.pendingObjection!,
          lang: widget.lang,
          onDismiss: eng.dismissObjection,
        ),

      // Round card overlay
      if (eng.mode == CourtMode.roundCard && eng.roundCardDef != null)
        _RoundCard(roundDef: eng.roundCardDef!, lang: widget.lang),

      // Dialogue zone
      Expanded(flex: 4, child: Padding(
        padding: const EdgeInsets.fromLTRB(13, 11, 13, 4),
        child: eng.mode == CourtMode.thinking
            ? ThinkingBox(who: eng.thinkingWho ?? Speaker.judge, message: eng.thinkingMessage ?? '…')
            : eng.mode == CourtMode.play && eng.currentLine != null
                ? DialogueBox(
                    line: eng.currentLine!,
                    lang: widget.lang,
                    sideLabel: eng.sideLabel,
                    onTap: eng.advance,
                  )
                : const SizedBox.shrink(),
      )),

      // Input zone
      _InputZone(
        mode: eng.mode,
        witnessActive: eng.witnessActive,
        witnessName: eng.currentWitness?.name ?? kCase1.witnesses.first.name,
        witnessPersonality: eng.currentWitness?.personality,
        witnessQs: eng.witnessQuestions,
        sideLabel: eng.sideLabel,
        isAppeal: eng.appMode == AppMode.appeal,
        controller: _inputCtrl,
        recording: _recording,
        onSubmit: _submit,
        onObject: () => _submit(forceObject: true),
        onWitnessSubmit: _submitWitnessQ,
        onEndWitness: eng.endWitnessExamination,
        onToggleRecord: _toggleRecording,
        onCallWitness: eng.witnessActive ? (id) {
          eng.callWitness(id);
          _inputCtrl.clear();
        } : null,
        witnesses: eng.witnessActive ? kCase1.witnesses : [],
        currentWitnessId: eng.currentWitnessId,
      ),
    ]);
  }
}

// ============================================================
//  Courtroom Scene (top visual area)
// ============================================================

class _CourtroomScene extends StatelessWidget {
  final Speaker litWho;
  final bool witnessActive;
  final String judgeExpr, zaraExpr, witnessExpr, sideLabel;
  final String? scoreToast;
  final String witnessLabel;

  const _CourtroomScene({
    required this.litWho,
    required this.witnessActive,
    required this.judgeExpr,
    required this.zaraExpr,
    required this.witnessExpr,
    required this.sideLabel,
    this.scoreToast,
    this.witnessLabel = 'Witness',
  });

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        image: const DecorationImage(
          image: AssetImage('assets/img/scene-bench.png'),
          fit: BoxFit.cover,
          alignment: Alignment(0, -0.2),
          colorFilter: ColorFilter.mode(Color(0x88140C06), BlendMode.darken),
        ),
      ),
      child: Stack(children: [
        // Green dado at bottom
        Positioned(left: 0, right: 0, bottom: 0, height: 70,
          child: Container(
            decoration: BoxDecoration(
              gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
                  colors: [const Color(0xFF1B5E20), const Color(0xFF154A19)]),
              border: const Border(top: BorderSide(color: AppColors.gold, width: 3)),
            ),
          ),
        ),
        // Court header
        Positioned(top: 6, left: 0, right: 0, child: Text(
          'IN THE HIGH COURT OF LAHORE',
          textAlign: TextAlign.center,
          style: AppType.serif(size: 10.5, color: const Color(0xEEFFECC4)).copyWith(letterSpacing: 1.5, shadows: [const Shadow(color: Colors.black54, blurRadius: 3)]),
        )),
        // Judge (center, elevated)
        Positioned(bottom: witnessActive ? null : 10, top: witnessActive ? 10 : null,
            left: 0, right: 0,
            child: Center(child: AnimatedOpacity(
              duration: const Duration(milliseconds: 350),
              opacity: witnessActive ? 0.5 : 1.0,
              child: AnimatedScale(
                duration: const Duration(milliseconds: 350),
                scale: witnessActive ? 0.65 : (litWho == Speaker.judge ? 1.05 : 1.0),
                child: CameoFrame(
                  imagePath: judgeAsset(judgeExpr),
                  width: witnessActive ? 120 : 168,
                  height: witnessActive ? 100 : 138,
                  lit: litWho == Speaker.judge && !witnessActive,
                  label: 'Justice Malik',
                ),
              ),
            )),
        ),
        // Opponent (left)
        Positioned(left: 8, bottom: 10, child: AnimatedOpacity(
          duration: const Duration(milliseconds: 350),
          opacity: witnessActive ? 0.4 : 1.0,
          child: CameoFrame(
            imagePath: zaraAsset(zaraExpr),
            width: witnessActive ? 80 : 120,
            height: witnessActive ? 100 : 138,
            lit: litWho == Speaker.opponent,
            borderColor: AppColors.gold,
            label: 'Btr. Jehangir',
          ),
        )),
        // Player (right)
        Positioned(right: 8, bottom: 10, child: AnimatedOpacity(
          duration: const Duration(milliseconds: 350),
          opacity: witnessActive ? 0.35 : (litWho == Speaker.player ? 1.0 : 0.5),
          child: Container(
            width: witnessActive ? 70 : 110, height: witnessActive ? 80 : 116,
            decoration: BoxDecoration(
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: AppColors.green.withOpacity(0.7), width: 2.5),
              gradient: const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
                  colors: [Color(0xFF243A26), Color(0xFF16241A)]),
              boxShadow: litWho == Speaker.player
                  ? [BoxShadow(color: AppColors.green.withOpacity(0.4), blurRadius: 18)]
                  : null,
            ),
            alignment: Alignment.center,
            child: Icon(Icons.person, size: 36, color: Colors.white.withOpacity(0.4)),
          ),
        )),
        // Witness (center, when active)
        if (witnessActive)
          Positioned(bottom: 10, left: 0, right: 0, child: Center(
            child: CameoFrame(
              imagePath: witnessAsset(witnessExpr),
              width: 124, height: 138,
              lit: litWho == Speaker.witness,
              borderColor: AppColors.witnessBlue,
              label: witnessLabel,
              standTag: 'WITNESS STAND',
            ),
          )),
        // Score toast
        if (scoreToast != null)
          Positioned(top: 44, right: 14, child: ScoreToast(score: scoreToast!)),
      ]),
    );
  }
}

// ============================================================
//  Objection flash
// ============================================================

class _ObjectionFlash extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: Container(
        color: AppColors.prosecution.withOpacity(0.25),
        alignment: Alignment.center,
        child: Transform.rotate(
          angle: -0.1,
          child: Text('OBJECTION!',
            style: AppType.serif(size: 60, weight: FontWeight.w900, color: Colors.white).copyWith(
              shadows: [
                const Shadow(color: AppColors.prosecution, blurRadius: 2),
                const Shadow(color: Color(0xFF7A0000), blurRadius: 0, offset: Offset(4, 4)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

// ============================================================
//  Round transition card
// ============================================================

class _RoundCard extends StatelessWidget {
  final RoundDef roundDef;
  final String lang;
  const _RoundCard({required this.roundDef, required this.lang});

  @override
  Widget build(BuildContext context) {
    return Positioned.fill(
      child: Container(
        color: Colors.black54,
        alignment: Alignment.center,
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          const Text('🔔', style: TextStyle(fontSize: 34)),
          const SizedBox(height: 8),
          Text('Round ${roundDef.n}', style: AppType.serif(size: 13, color: AppColors.gold).copyWith(letterSpacing: 4)),
          Text(roundDef.title, style: AppType.serif(size: 27, weight: FontWeight.w800, color: Colors.white)),
          if (lang != 'en')
            Directionality(textDirection: TextDirection.rtl,
                child: Text(roundDef.titleUr, style: AppType.urdu(size: 18, color: Colors.white70))),
        ]),
      ),
    );
  }
}

// ============================================================
//  Input zone
// ============================================================

class _InputZone extends StatelessWidget {
  final CourtMode mode;
  final bool witnessActive;
  final bool isAppeal;
  final String witnessName;
  final WitnessPersonality? witnessPersonality;
  final int witnessQs;
  final String sideLabel;
  final TextEditingController controller;
  final bool recording;
  final VoidCallback onSubmit, onObject, onWitnessSubmit, onEndWitness, onToggleRecord;
  final void Function(String id)? onCallWitness;
  final List<WitnessProfile> witnesses;
  final String currentWitnessId;

  const _InputZone({
    required this.mode,
    required this.witnessActive,
    required this.witnessName,
    this.witnessPersonality,
    required this.witnessQs,
    required this.sideLabel,
    this.isAppeal = false,
    required this.controller,
    required this.recording,
    required this.onSubmit,
    required this.onObject,
    required this.onWitnessSubmit,
    required this.onEndWitness,
    required this.onToggleRecord,
    this.onCallWitness,
    this.witnesses = const [],
    this.currentWitnessId = '',
  });

  bool get _active => mode == CourtMode.input || mode == CourtMode.witnessInput;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.fromLTRB(13, 10, 13, 12),
      decoration: BoxDecoration(
        color: _active ? Colors.white : AppScheme.light.surface2,
        border: const Border(top: BorderSide(color: Color(0xFFE7DEC9))),
      ),
      child: _active ? _buildActive(context) : _buildLocked(),
    );
  }

  Widget _buildLocked() {
    return Row(mainAxisAlignment: MainAxisAlignment.center, children: [
      Icon(Icons.gavel, size: 14, color: AppScheme.light.text3),
      const SizedBox(width: 7),
      Text('The floor is not yours yet — listen.',
          style: TextStyle(fontSize: 12, fontStyle: FontStyle.italic, color: AppScheme.light.text3)),
    ]);
  }

  Widget _buildActive(BuildContext context) {
    final isWitness = mode == CourtMode.witnessInput;
    final chips = isWitness ? kWitnessChips : (isAppeal ? kAppealChips : kChips);

    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (isWitness) ...[
        Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: Row(children: [
            Icon(Icons.mic, size: 14, color: AppColors.witnessBlue),
            const SizedBox(width: 6),
            Expanded(child: Row(children: [
              Text(witnessName, style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w800, color: AppColors.witnessBlue)),
              const SizedBox(width: 6),
              if (witnessPersonality != null) Container(
                padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                decoration: BoxDecoration(color: AppColors.witnessBlue.withOpacity(0.1), borderRadius: BorderRadius.circular(99)),
                child: Text(witnessPersonality!.label, style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w700, color: AppColors.witnessBlue)),
              ),
              const Spacer(),
              Text('Q${witnessQs + 1}', style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: AppColors.witnessBlue)),
            ])),
          ]),
        ),
        // Witness switcher
        if (witnesses.length > 1 && onCallWitness != null)
          SizedBox(
            height: 30,
            child: ListView.separated(
              scrollDirection: Axis.horizontal,
              itemCount: witnesses.length,
              separatorBuilder: (_, __) => const SizedBox(width: 6),
              itemBuilder: (_, i) {
                final w = witnesses[i];
                final active = w.id == currentWitnessId;
                return GestureDetector(
                  onTap: () => onCallWitness!(w.id),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 150),
                    padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                    decoration: BoxDecoration(
                      color: active ? AppColors.witnessBlue : Colors.white,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: active ? AppColors.witnessBlue : AppScheme.light.border),
                    ),
                    child: Text(w.name.split(' ').last, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: active ? Colors.white : AppScheme.light.text2)),
                  ),
                );
              },
            ),
          ),
        const SizedBox(height: 6),
      ],
      // Chips
      SizedBox(
        height: 36,
        child: ListView.separated(
          scrollDirection: Axis.horizontal,
          itemCount: chips.length + (isWitness ? 0 : 1), // +1 for OBJECTION chip
          separatorBuilder: (_, __) => const SizedBox(width: 7),
          itemBuilder: (_, i) {
            if (!isWitness && i == chips.length) {
              return _Chip(label: '⚡ OBJECTION!', color: AppColors.prosecution, onTap: onObject);
            }
            final chip = chips[i];
            if (isWitness && chip.contains('No further')) {
              return _Chip(label: '✓ $chip', color: AppColors.witnessBlue, onTap: onEndWitness);
            }
            return _Chip(label: chip, onTap: () => controller.text = chip);
          },
        ),
      ),
      const SizedBox(height: 9),
      // Text + mic + send
      Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
        Expanded(
          child: TextField(
            controller: controller,
            maxLines: 2,
            minLines: 1,
            style: AppType.sans(size: 14),
            decoration: InputDecoration(
              hintText: isWitness ? 'Put your question to $witnessName…' : 'Address the Court, Counsel for the $sideLabel…',
              hintStyle: AppType.sans(size: 14, color: AppScheme.light.text3),
              contentPadding: const EdgeInsets.symmetric(horizontal: 13, vertical: 11),
              border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: BorderSide(color: AppScheme.light.border)),
              focusedBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: AppColors.green, width: 1.5)),
            ),
          ),
        ),
        const SizedBox(width: 8),
        // Mic button
        GestureDetector(
          onTap: onToggleRecord,
          child: Container(
            width: 46, height: 46,
            decoration: BoxDecoration(
              color: recording ? AppColors.prosecution : AppScheme.light.surface2,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: recording ? AppColors.prosecution : AppScheme.light.border),
            ),
            alignment: Alignment.center,
            child: Icon(recording ? Icons.stop : Icons.mic, size: 22, color: recording ? Colors.white : AppScheme.light.text2),
          ),
        ),
        const SizedBox(width: 8),
        // Send button
        GestureDetector(
          onTap: isWitness ? onWitnessSubmit : onSubmit,
          child: Container(
            width: 46, height: 46,
            decoration: BoxDecoration(
              gradient: const LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
                  colors: [AppColors.greenLight, AppColors.green]),
              borderRadius: BorderRadius.circular(14),
              boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.1), blurRadius: 4)],
            ),
            alignment: Alignment.center,
            child: const Icon(Icons.send, size: 20, color: Colors.white),
          ),
        ),
      ]),
    ]);
  }
}

class _Chip extends StatelessWidget {
  final String label;
  final Color? color;
  final VoidCallback onTap;
  const _Chip({required this.label, this.color, required this.onTap});
  @override
  Widget build(BuildContext context) {
    final c = color ?? AppScheme.light.text2;
    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 7),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(AppRadii.pill),
          border: Border.all(color: c.withOpacity(0.4)),
          color: c.withOpacity(0.08),
        ),
        child: Text(label, style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: c)),
      ),
    );
  }
}
