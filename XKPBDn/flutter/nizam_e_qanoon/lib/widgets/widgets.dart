import 'package:flutter/material.dart';
import '../theme.dart';
import '../data/characters.dart';
import '../data/cases.dart';
import '../models/models.dart';

// ============================================================
//  Character portrait image with icon fallback when assets are missing
// ============================================================

class CharacterImage extends StatelessWidget {
  final String assetPath;
  final Speaker? who;
  final BoxFit fit;
  final Alignment alignment;
  const CharacterImage({
    super.key,
    required this.assetPath,
    this.who,
    this.fit = BoxFit.cover,
    this.alignment = const Alignment(0, -0.3),
  });

  @override
  Widget build(BuildContext context) {
    return Image.asset(
      assetPath,
      fit: fit,
      alignment: alignment,
      errorBuilder: (_, __, ___) => _CharacterPlaceholder(who: who),
    );
  }
}

class _CharacterPlaceholder extends StatelessWidget {
  final Speaker? who;
  const _CharacterPlaceholder({this.who});

  @override
  Widget build(BuildContext context) {
    final (icon, color) = switch (who) {
      Speaker.judge => (Icons.gavel, AppColors.gold),
      Speaker.opponent => (Icons.balance, AppColors.prosecution),
      Speaker.witness => (Icons.record_voice_over, AppColors.witnessBlue),
      Speaker.player => (Icons.person, AppColors.green),
      null => (Icons.person, AppColors.green),
    };
    return Container(
      color: color.withOpacity(0.12),
      alignment: Alignment.center,
      child: Icon(icon, size: 36, color: color),
    );
  }
}

// ============================================================
//  Temperament meter
// ============================================================

class TemperamentMeter extends StatelessWidget {
  final TemperamentLevel level;
  const TemperamentMeter({super.key, required this.level});

  @override
  Widget build(BuildContext context) {
    final (label, icon, color) = switch (level) {
      TemperamentLevel.impatient => ('Impatient', Icons.mood_bad, AppColors.prosecution),
      TemperamentLevel.neutral   => ('Neutral',   Icons.balance,   AppColors.gold),
      TemperamentLevel.impressed => ('Impressed', Icons.star,      AppColors.diffBeginner),
    };
    return AnimatedContainer(
      duration: const Duration(milliseconds: 400),
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: color.withOpacity(0.12),
        borderRadius: BorderRadius.circular(AppRadii.pill),
        border: Border.all(color: color.withOpacity(0.4)),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 13, color: color),
        const SizedBox(width: 4),
        Text(label, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: color)),
      ]),
    );
  }
}

// ============================================================
//  Exhibit card (inside the exhibit viewer modal)
// ============================================================

class ExhibitCard extends StatelessWidget {
  final Exhibit exhibit;
  final String lang;
  const ExhibitCard({super.key, required this.exhibit, required this.lang});

  Color get _typeColor => switch (exhibit.type) {
    'FIR'        => AppColors.prosecution,
    'Medical'    => const Color(0xFF6A4C93),
    'Forensic'   => AppColors.witnessBlue,
    'Documentary'=> AppColors.catConstitution,
    _            => AppColors.green,
  };

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(AppRadii.card),
        border: Border.all(color: _typeColor.withOpacity(0.3)),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.05), blurRadius: 6)],
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        // Header
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: _typeColor.withOpacity(0.08),
            borderRadius: const BorderRadius.vertical(top: Radius.circular(12)),
          ),
          child: Row(children: [
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
              decoration: BoxDecoration(color: _typeColor, borderRadius: BorderRadius.circular(6)),
              child: Text(exhibit.id, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: Colors.white)),
            ),
            const SizedBox(width: 10),
            Expanded(child: Text(exhibit.name, style: AppType.serif(size: 14))),
            Text(exhibit.type, style: AppType.sans(size: 11, color: _typeColor)),
          ]),
        ),
        // Content
        Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(exhibit.dateLogged, style: AppType.sans(size: 11, color: AppScheme.light.text3)),
            const SizedBox(height: 8),
            Text(exhibit.content, style: AppType.sans(size: 12.5, color: AppScheme.light.text)),
            if (lang != 'en') ...[
              const SizedBox(height: 10),
              Divider(color: AppScheme.light.border),
              const SizedBox(height: 6),
              Directionality(
                textDirection: TextDirection.rtl,
                child: Text(exhibit.contentUr, style: AppType.urdu(size: 12.5, color: AppScheme.light.text2)),
              ),
            ],
          ]),
        ),
      ]),
    );
  }
}

// ============================================================
//  Zara objection banner
// ============================================================

class ZaraObjectionBanner extends StatelessWidget {
  final ObjectionResult objection;
  final String lang;
  final VoidCallback onDismiss;
  const ZaraObjectionBanner({super.key, required this.objection, required this.lang, required this.onDismiss});

  @override
  Widget build(BuildContext context) {
    final sustained = objection.judgeRuling == 'sustained';
    final rulingColor = sustained ? AppColors.prosecution : AppColors.diffBeginner;

    return Container(
      margin: const EdgeInsets.fromLTRB(13, 0, 13, 8),
      decoration: BoxDecoration(
        color: AppColors.prosecution.withOpacity(0.06),
        border: Border.all(color: AppColors.prosecution.withOpacity(0.4)),
        borderRadius: BorderRadius.circular(13),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        // Zara's objection
        Padding(
          padding: const EdgeInsets.fromLTRB(13, 11, 13, 6),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            CirclePortrait(who: Speaker.opponent, expr: 'cross'),
            const SizedBox(width: 10),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 7, vertical: 2),
                  decoration: BoxDecoration(color: AppColors.prosecution, borderRadius: BorderRadius.circular(6)),
                  child: const Text('OBJECTION', style: TextStyle(fontSize: 10, fontWeight: FontWeight.w900, color: Colors.white, letterSpacing: 0.5)),
                ),
                const SizedBox(width: 6),
                Text(objection.type.toUpperCase(), style: AppType.sans(size: 10.5, color: AppColors.prosecution)),
              ]),
              const SizedBox(height: 5),
              Text(objection.text, style: AppType.sans(size: 13.5)),
              if (lang != 'en' && objection.textUr.isNotEmpty) ...[
                const SizedBox(height: 4),
                Directionality(textDirection: TextDirection.rtl,
                  child: Text(objection.textUr, style: AppType.urdu(size: 12, color: AppScheme.light.text2))),
              ],
            ])),
          ]),
        ),
        // Judge's ruling
        if (objection.judgeText.isNotEmpty)
          Container(
            margin: const EdgeInsets.fromLTRB(13, 0, 13, 10),
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(
              color: rulingColor.withOpacity(0.08),
              border: Border.all(color: rulingColor.withOpacity(0.3)),
              borderRadius: BorderRadius.circular(9),
            ),
            child: Row(children: [
              Icon(sustained ? Icons.gavel : Icons.do_not_disturb, size: 14, color: rulingColor),
              const SizedBox(width: 7),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(sustained ? 'SUSTAINED' : 'OVERRULED',
                  style: TextStyle(fontSize: 10, fontWeight: FontWeight.w900, color: rulingColor, letterSpacing: 0.5)),
                const SizedBox(height: 2),
                Text(objection.judgeText, style: AppType.sans(size: 12.5)),
              ])),
            ]),
          ),
        // Dismiss button
        GestureDetector(
          onTap: onDismiss,
          child: Container(
            width: double.infinity,
            padding: const EdgeInsets.symmetric(vertical: 9),
            decoration: BoxDecoration(
              border: Border(top: BorderSide(color: AppScheme.light.border)),
              borderRadius: const BorderRadius.vertical(bottom: Radius.circular(13)),
            ),
            child: Text('Continue', textAlign: TextAlign.center,
              style: AppType.sans(size: 12.5, weight: FontWeight.w700, color: AppScheme.light.text3)),
          ),
        ),
      ]),
    );
  }
}

// ============================================================
//  Bilingual text
// ============================================================

/// Inline bilingual: shows English, Urdu, or both based on [lang].
class BiText extends StatelessWidget {
  final String en;
  final String? ur;
  final String lang; // 'en' | 'ur' | 'both'
  final TextStyle? enStyle;
  final TextStyle? urStyle;
  const BiText({super.key, required this.en, this.ur, this.lang = 'both', this.enStyle, this.urStyle});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        if (lang == 'en' || lang == 'both')
          Text(en, style: enStyle),
        if ((lang == 'ur' || lang == 'both') && ur != null)
          Directionality(
            textDirection: TextDirection.rtl,
            child: Text(ur!, style: urStyle ?? AppType.urdu(size: 14, color: AppScheme.light.text3)),
          ),
      ],
    );
  }
}

// ============================================================
//  Category & difficulty badges
// ============================================================

class CategoryBadge extends StatelessWidget {
  final String category;
  final Color color;
  const CategoryBadge({super.key, required this.category, required this.color});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 4),
      decoration: BoxDecoration(
        color: color.withOpacity(0.12),
        borderRadius: BorderRadius.circular(AppRadii.pill),
      ),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Container(width: 6, height: 6, decoration: BoxDecoration(shape: BoxShape.circle, color: color)),
        const SizedBox(width: 5),
        Text(category, style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: color, letterSpacing: 0.3)),
      ]),
    );
  }
}

class DifficultyBadge extends StatelessWidget {
  final String difficulty;
  final Color color;
  const DifficultyBadge({super.key, required this.difficulty, required this.color});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(AppRadii.pill),
        border: Border.all(color: color),
      ),
      child: Text(difficulty.toUpperCase(),
          style: TextStyle(fontSize: 10.5, fontWeight: FontWeight.w700, color: color, letterSpacing: 0.4)),
    );
  }
}

// ============================================================
//  Character cameo frame (courtroom scene)
// ============================================================

class CameoFrame extends StatelessWidget {
  final String imagePath;
  final double width;
  final double height;
  final bool lit;
  final Color borderColor;
  final String? label;
  final String? standTag; // e.g. "WITNESS STAND"
  const CameoFrame({
    super.key,
    required this.imagePath,
    this.width = 120,
    this.height = 138,
    this.lit = false,
    this.borderColor = AppColors.gold,
    this.label,
    this.standTag,
  });

  @override
  Widget build(BuildContext context) {
    return AnimatedOpacity(
      duration: const Duration(milliseconds: 350),
      opacity: lit ? 1.0 : 0.5,
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        AnimatedContainer(
          duration: const Duration(milliseconds: 350),
          width: width,
          height: height,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(14),
            border: Border.all(color: lit ? borderColor : borderColor.withOpacity(0.5), width: 2.5),
            boxShadow: lit
                ? [
                    BoxShadow(color: borderColor.withOpacity(0.35), blurRadius: 30),
                    BoxShadow(color: Colors.black.withOpacity(0.5), blurRadius: 22, offset: const Offset(0, 10)),
                  ]
                : [BoxShadow(color: Colors.black.withOpacity(0.3), blurRadius: 14, offset: const Offset(0, 6))],
          ),
          clipBehavior: Clip.antiAlias,
          child: Stack(fit: StackFit.expand, children: [
            CharacterImage(assetPath: imagePath, who: _whoFromPath(imagePath), fit: BoxFit.cover),
            if (standTag != null)
              Positioned(
                bottom: 0,
                left: 0,
                right: 0,
                child: Container(
                  padding: const EdgeInsets.only(top: 10, bottom: 3),
                  decoration: BoxDecoration(
                    gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
                        colors: [Colors.transparent, Colors.black.withOpacity(0.9)]),
                  ),
                  child: Text(standTag!, textAlign: TextAlign.center,
                      style: const TextStyle(fontSize: 8, fontWeight: FontWeight.w800, color: Colors.white, letterSpacing: 1)),
                ),
              ),
          ]),
        ),
        if (label != null)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 9, vertical: 3),
              decoration: BoxDecoration(
                color: Colors.black.withOpacity(0.78),
                borderRadius: BorderRadius.circular(AppRadii.pill),
                border: Border.all(color: borderColor.withOpacity(0.4)),
              ),
              child: Text(label!, style: TextStyle(fontSize: 9.5, fontWeight: FontWeight.w800,
                  color: borderColor, letterSpacing: 0.6)),
            ),
          ),
      ]),
    );
  }
}

// ============================================================
//  Circular portrait for dialogue box
// ============================================================

class CirclePortrait extends StatelessWidget {
  final Speaker who;
  final String expr;
  const CirclePortrait({super.key, required this.who, this.expr = 'neutral'});

  @override
  Widget build(BuildContext context) {
    String asset;
    Color border;
    switch (who) {
      case Speaker.judge:
        asset = judgeAsset(expr);
        border = AppColors.gold;
        break;
      case Speaker.opponent:
        asset = zaraAsset(expr);
        border = AppColors.prosecution;
        break;
      case Speaker.witness:
        asset = witnessAsset(expr);
        border = AppColors.witnessBlue;
        break;
      case Speaker.player:
        asset = judgeAsset('neutral'); // shouldn't render
        border = AppColors.green;
    }
    return Container(
      width: 60, height: 60,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        border: Border.all(color: border, width: 2.5),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.15), blurRadius: 6)],
      ),
      clipBehavior: Clip.antiAlias,
      child: CharacterImage(assetPath: asset, who: who, fit: BoxFit.cover),
    );
  }
}

Speaker? _whoFromPath(String path) {
  if (path.contains('judge')) return Speaker.judge;
  if (path.contains('zara')) return Speaker.opponent;
  if (path.contains('wit')) return Speaker.witness;
  return null;
}

// ============================================================
//  Nameplate bar (inside dialogue box)
// ============================================================

class Nameplate extends StatelessWidget {
  final Speaker who;
  final String sideLabel;
  const Nameplate({super.key, required this.who, this.sideLabel = 'Defence'});

  @override
  Widget build(BuildContext context) {
    String label;
    String? sub;
    Color bg;
    Color textColor = Colors.white;
    switch (who) {
      case Speaker.judge:
        label = "Hon'ble Justice — The Court";
        sub = 'Justice Khalil-ur-Rahman Malik';
        bg = AppColors.gold;
        textColor = const Color(0xFF3A2C00);
        break;
      case Speaker.opponent:
        label = 'Btr. Zara Jehangir — Opposing Counsel';
        sub = '"The Surgeon"';
        bg = const Color(0xFF8B0000);
        break;
      case Speaker.witness:
        label = '${kCase1.witnesses.first.name} — Witness';
        sub = kCase1.witnesses.first.designation;
        bg = AppColors.witnessBlue;
        break;
      case Speaker.player:
        label = 'You — Counsel for the $sideLabel';
        sub = null;
        bg = AppColors.green;
    }
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 3),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(AppRadii.pill)),
      child: Row(mainAxisSize: MainAxisSize.min, children: [
        Text(label, style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w800, color: textColor, letterSpacing: 0.2)),
        if (sub != null) ...[
          const SizedBox(width: 7),
          Text(sub, style: TextStyle(fontSize: 10, fontWeight: FontWeight.w600, color: textColor.withOpacity(0.85), fontStyle: FontStyle.italic)),
        ],
      ]),
    );
  }
}

// ============================================================
//  Citation card
// ============================================================

class CitationCard extends StatelessWidget {
  final Citation citation;
  const CitationCard({super.key, required this.citation});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(8),
      margin: const EdgeInsets.only(top: 4),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppScheme.light.border),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.05), blurRadius: 4, offset: const Offset(0, 1))],
      ),
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(Icons.menu_book, size: 14, color: AppColors.green),
        const SizedBox(width: 8),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(citation.ref, style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w800)),
            if (citation.note.isNotEmpty)
              Text(citation.note, style: TextStyle(fontSize: 10.5, color: AppScheme.light.text3)),
          ]),
        ),
      ]),
    );
  }
}

// ============================================================
//  Dialogue box
// ============================================================

class DialogueBox extends StatelessWidget {
  final DialogueLine line;
  final String lang;
  final String sideLabel;
  final VoidCallback? onTap;
  const DialogueBox({super.key, required this.line, this.lang = 'both', this.sideLabel = 'Defence', this.onTap});

  @override
  Widget build(BuildContext context) {
    Color bg;
    Color borderC;
    switch (line.who) {
      case Speaker.judge:
        bg = AppColors.cream;
        borderC = AppColors.gold.withOpacity(0.45);
        break;
      case Speaker.opponent:
        bg = AppColors.prosecution.withOpacity(0.05);
        borderC = AppScheme.light.border;
        break;
      case Speaker.witness:
        bg = AppColors.witnessBlue.withOpacity(0.06);
        borderC = AppColors.witnessBlue.withOpacity(0.35);
        break;
      case Speaker.player:
        bg = AppColors.green.withOpacity(0.06);
        borderC = AppScheme.light.border;
    }

    return GestureDetector(
      onTap: onTap,
      child: Container(
        padding: const EdgeInsets.all(13),
        decoration: BoxDecoration(
          color: bg,
          border: Border.all(color: borderC),
          borderRadius: BorderRadius.circular(16),
          boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.1), blurRadius: 14, offset: const Offset(0, 4))],
        ),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (line.who != Speaker.player)
            Padding(
              padding: const EdgeInsets.only(right: 12),
              child: CirclePortrait(who: line.who, expr: line.expr),
            ),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Nameplate(who: line.who, sideLabel: sideLabel),
              const SizedBox(height: 7),
              Text(line.text,
                  style: line.who == Speaker.judge
                      ? AppType.serif(size: 14.5, weight: FontWeight.w400)
                      : AppType.sans(size: 14.5)),
              if ((lang == 'ur' || lang == 'both') && line.textUr != null) ...[
                const SizedBox(height: 8),
                Container(height: 1, color: AppScheme.light.border.withOpacity(0.5)),
                const SizedBox(height: 8),
                Directionality(
                  textDirection: TextDirection.rtl,
                  child: Text(line.textUr!, style: AppType.urdu(size: 13.5, color: AppScheme.light.text2)),
                ),
              ],
              if (line.citations.isNotEmpty) ...[
                const SizedBox(height: 10),
                ...line.citations.map((c) => CitationCard(citation: c)),
              ],
              const SizedBox(height: 8),
              Text('Tap to continue ›', style: TextStyle(fontSize: 10.5, color: AppScheme.light.text3, fontWeight: FontWeight.w600)),
            ]),
          ),
        ]),
      ),
    );
  }
}

// ============================================================
//  Thinking indicator
// ============================================================

class ThinkingBox extends StatelessWidget {
  final Speaker who;
  final String message;
  final String? messageUr;
  const ThinkingBox({super.key, required this.who, required this.message, this.messageUr});

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(13),
      decoration: BoxDecoration(
        color: AppColors.cream,
        border: Border.all(color: AppScheme.light.border),
        borderRadius: BorderRadius.circular(16),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.1), blurRadius: 14, offset: const Offset(0, 4))],
      ),
      child: Row(children: [
        if (who != Speaker.player)
          Padding(
            padding: const EdgeInsets.only(right: 12),
            child: CirclePortrait(who: who, expr: 'neutral'),
          ),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text(message, style: TextStyle(fontSize: 13.5, fontStyle: FontStyle.italic, color: AppScheme.light.text2))),
              const SizedBox(width: 8),
              const _ThinkingDots(),
            ]),
          ]),
        ),
      ]),
    );
  }
}

class _ThinkingDots extends StatefulWidget {
  const _ThinkingDots();
  @override
  State<_ThinkingDots> createState() => _ThinkingDotsState();
}

class _ThinkingDotsState extends State<_ThinkingDots> with SingleTickerProviderStateMixin {
  late AnimationController _ctrl;
  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(vsync: this, duration: const Duration(milliseconds: 1100))..repeat();
  }
  @override
  void dispose() { _ctrl.dispose(); super.dispose(); }
  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _ctrl,
      builder: (_, __) => Row(mainAxisSize: MainAxisSize.min, children: List.generate(3, (i) {
        final phase = (_ctrl.value + i * 0.18) % 1.0;
        final y = phase < 0.5 ? -4.0 * (0.5 - (phase - 0.25).abs()) : 0.0;
        return Transform.translate(
          offset: Offset(0, y),
          child: Container(
            width: 6, height: 6, margin: const EdgeInsets.symmetric(horizontal: 2),
            decoration: BoxDecoration(shape: BoxShape.circle, color: AppScheme.light.text3.withOpacity(0.5 + 0.5 * (y.abs() / 4))),
          ),
        );
      })),
    );
  }
}

// ============================================================
//  Score toast overlay
// ============================================================

class ScoreToast extends StatelessWidget {
  final String score;
  const ScoreToast({super.key, required this.score});

  @override
  Widget build(BuildContext context) {
    Color c;
    switch (score.toLowerCase()) {
      case 'strong':
        c = AppColors.diffBeginner;
        break;
      case 'moderate':
        c = AppColors.diffIntermediate;
        break;
      case 'weak':
        c = AppColors.diffAdvanced;
        break;
      case 'concession':
        c = AppColors.witnessBlue;
        break;
      default:
        c = AppColors.gold;
    }
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 13, vertical: 7),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface,
        borderRadius: BorderRadius.circular(11),
        border: Border.all(color: c, width: 2),
        boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.15), blurRadius: 8, offset: const Offset(0, 3))],
      ),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text(score == 'Concession' ? 'POINT' : 'RELEVANCE',
            style: TextStyle(fontSize: 8, fontWeight: FontWeight.w800, letterSpacing: 1, color: AppScheme.light.text3)),
        Text(score == 'Concession' ? 'Conceded!' : score,
            style: AppType.serif(size: 16, weight: FontWeight.w800, color: c)),
      ]),
    );
  }
}
