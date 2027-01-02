/// The phone's microphone, for a question asked aloud (D-437).
///
/// A recording lives in one temporary file for as long as it takes to read it, and is deleted before it is sent. A file a
/// crash left behind is deleted when the next recording starts (docs/11: a voice question is someone describing a
/// legal problem aloud).
library;

import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';
import 'package:record/record.dart';

/// What was recorded, and the audio type the server is told
typedef Recording = ({Uint8List bytes, String kind});

abstract class VoiceRecorder {
  /// false when the reader did not allow the microphone
  Future<bool> start();

  /// the loudness heard now, in decibels below the loudest the phone can record (0 the loudest)
  Stream<double> get level;

  Future<Recording?> stop();
  Future<void> cancel();
}

final voiceRecorderProvider = Provider<VoiceRecorder>((ref) {
  final recorder = DeviceVoiceRecorder();
  ref.onDispose(recorder.dispose);
  return recorder;
});

class DeviceVoiceRecorder implements VoiceRecorder {
  final _device = AudioRecorder();
  bool _packed = true;

  Future<Directory> _folder() async => Directory('${(await getTemporaryDirectory()).path}/voice');

  Future<void> _clear() async {
    final folder = await _folder();
    if (folder.existsSync()) await folder.delete(recursive: true);
  }

  @override
  Future<bool> start() async {
    if (!await _device.hasPermission()) return false;
    await _clear();
    final folder = await (await _folder()).create(recursive: true);
    // Ogg Opus is a sixth of a WAV's size; Android writes it from version 10. An older phone and iOS send a WAV.
    _packed = Platform.isAndroid && await _device.isEncoderSupported(AudioEncoder.opus);
    await _device.start(
        RecordConfig(encoder: _packed ? AudioEncoder.opus : AudioEncoder.wav, sampleRate: 16000, numChannels: 1, bitRate: 64000,
            noiseSuppress: true),
        path: '${folder.path}/question.${_packed ? 'ogg' : 'wav'}');
    return true;
  }

  @override
  Stream<double> get level => _device.onAmplitudeChanged(const Duration(milliseconds: 150)).map((a) => a.current);

  @override
  Future<Recording?> stop() async {
    final path = await _device.stop();
    if (path == null) return null;
    final bytes = await File(path).readAsBytes();
    await _clear();
    return bytes.isEmpty ? null : (bytes: bytes, kind: _packed ? 'audio/ogg' : 'audio/wav');
  }

  @override
  Future<void> cancel() async {
    await _device.cancel();
    await _clear();
  }

  void dispose() => _device.dispose();
}
