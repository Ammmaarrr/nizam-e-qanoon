import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../platform/voice_recorder.dart';
import '../state/library_state.dart';

/// whether the server can write down a spoken question now; the microphone is offered only then (D-437)
final voiceAvailableProvider = FutureProvider.autoDispose<bool>((ref) => ref.watch(repositoryProvider).speechAvailable());

/// The longest question taken by voice, and the quiet after speech that ends one.
const longestQuestion = Duration(minutes: 1), quietEnds = Duration(milliseconds: 2500);

/// Hears when a speaker has finished: something was said well above the room, and then the room alone for [quietEnds].
class Hush {
  double _loudest = -160;
  int _quietSince = -1;
  bool add(double level, int ms) {
    if (level.isFinite && level > _loudest) _loudest = level;
    final spoke = _loudest > -40;
    if (!spoke || level > _loudest - 18) {
      _quietSince = -1;
      return false;
    }
    if (_quietSince < 0) _quietSince = ms;
    return ms - _quietSince >= quietEnds.inMilliseconds;
  }
}

/// A question asked aloud, in the question box's place while it is taken (D-437). The words are handed to [onWords] for the
/// reader to check and send; nothing is asked for them. What happens to the recording is said while they speak.
class VoiceQuestion extends ConsumerStatefulWidget {
  final void Function(String words) onWords;
  final void Function([String? why]) onClosed;
  const VoiceQuestion({super.key, required this.onWords, required this.onClosed});
  @override
  ConsumerState<VoiceQuestion> createState() => _VoiceQuestionState();
}

class _VoiceQuestionState extends ConsumerState<VoiceQuestion> {
  late final VoiceRecorder _recorder = ref.read(voiceRecorderProvider);
  final _clock = Stopwatch();
  final _hush = Hush();
  StreamSubscription<double>? _levels;
  Timer? _tick;
  double _level = 0;
  bool _reading = false, _done = false;

  @override
  void initState() {
    super.initState();
    _begin();
  }

  Future<void> _begin() async {
    bool allowed;
    try {
      allowed = await _recorder.start();
    } on Exception {
      return _close('The microphone could not be started. Please type your question.');
    }
    if (!mounted || _done) {   // they left, or cancelled, while the phone was still asking or starting
      if (allowed) _recorder.cancel();
      return;
    }
    if (!allowed) {
      return _close('To ask by voice, allow the microphone for Nizam-e-Qanoon in your phone\'s settings.');
    }
    _clock.start();
    _levels = _recorder.level.listen((level) {
      if (!mounted || _reading) return;
      setState(() => _level = ((level + 50) / 45).clamp(0.0, 1.0));
      if (_hush.add(level, _clock.elapsedMilliseconds)) _finish();
    });
    _tick = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_clock.elapsed >= longestQuestion) {
        _finish();
      } else {
        setState(() {});
      }
    });
    setState(() {});
  }

  void _quiet() {
    _levels?.cancel();
    _tick?.cancel();
    _clock.stop();
  }

  void _close([String? why]) {
    if (_done) return;
    _done = true;
    widget.onClosed(why);
  }

  Future<void> _finish() async {
    if (_reading || !_clock.isRunning) return;
    _quiet();
    setState(() => _reading = true);
    try {
      final recording = await _recorder.stop();
      if (recording == null) return _close('Nothing was recorded. Please try again.');
      final words = await ref.read(repositoryProvider).spokenWords(recording.bytes, recording.kind);
      if (!mounted || _done) return;
      if (words.isEmpty) return _close('No words were heard. Hold the phone closer and try again, or type your question.');
      _done = true;
      widget.onWords(words);
    } on LibraryFailure catch (e) {
      if (mounted) _close(e.message);
    } on Exception {   // the phone could not finish or read back its own recording
      if (mounted) _close('The recording could not be read. Please try again, or type your question.');
    }
  }

  void _cancel() {
    _quiet();
    if (!_reading) _recorder.cancel();
    _close();
  }

  @override
  void dispose() {
    _quiet();
    if (!_done && !_reading) _recorder.cancel();   // the page was left while they spoke
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = _clock.elapsed.inSeconds;
    final says = _reading ? 'Writing down what you said…' : _clock.isRunning ? 'Listening, in English or Urdu' : 'Starting the microphone…';
    return Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Expanded(child: Semantics(liveRegion: true, child: Text(says, style: const TextStyle(fontWeight: FontWeight.w600)))),
        // the seconds are for the eye: a screen reader would be told each one while it is listening
        if (_clock.isRunning) ExcludeSemantics(child: Text('${s ~/ 60}:${(s % 60).toString().padLeft(2, '0')}')),
      ]),
      const SizedBox(height: 8),
      LinearProgressIndicator(value: _reading ? null : _level, minHeight: 4, borderRadius: BorderRadius.circular(2),
          backgroundColor: theme.dividerColor, color: theme.colorScheme.secondary),
      const SizedBox(height: 8),
      Text('Your voice goes to our server to be written down, and is not kept.',
          style: theme.textTheme.bodySmall),
      const SizedBox(height: 4),
      Align(
        alignment: Alignment.centerRight,
        child: Wrap(spacing: 8, children: [
          TextButton(onPressed: _cancel, child: const Text('Cancel')),
          FilledButton(onPressed: _reading || !_clock.isRunning ? null : _finish, child: const Text('Done')),
        ]),
      ),
    ]);
  }
}
