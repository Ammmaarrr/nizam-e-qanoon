import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:share_plus/share_plus.dart';

/// The phone's own share sheet, given text the reader chose to send (D-436). A test puts its own in its place.
final shareTextProvider = Provider<Future<void> Function(String text)>((ref) => (text) async => Share.share(text));
