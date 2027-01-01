import 'dart:async';
import 'dart:convert';

/// One server-sent event: its name and its JSON data (D-358).
class SseEvent {
  final String event;
  final Map<String, dynamic> data;
  const SseEvent(this.event, this.data);
}

/// Reads a text/event-stream body line by line (the WHATWG event-stream format, as the API sends it: an `event:`
/// line, one or more `data:` lines, a blank line). Comments and unknown fields are skipped; an event whose data is
/// not a JSON object is dropped rather than guessed at.
///
/// A transform and not an `async*` loop, so that a reader who stops listening closes the connection at once (D-436): a
/// loop waiting on its next line hears of it only when that line comes.
Stream<SseEvent> parseSse(Stream<String> lines) {
  var event = 'message';
  final data = <String>[];
  void take(EventSink<SseEvent> sink) {
    final raw = data.join('\n');
    final name = event;
    event = 'message';
    if (data.isEmpty) return;
    data.clear();
    try {
      final decoded = jsonDecode(raw);
      if (decoded is Map<String, dynamic>) sink.add(SseEvent(name, decoded));
    } on FormatException {
      return;
    }
  }

  return lines.transform(StreamTransformer.fromHandlers(handleData: (line, sink) {
    if (line.isEmpty) return take(sink);
    if (line.startsWith(':')) return;
    final colon = line.indexOf(':');
    final field = colon < 0 ? line : line.substring(0, colon);
    var value = colon < 0 ? '' : line.substring(colon + 1);
    if (value.startsWith(' ')) value = value.substring(1);
    if (field == 'event') event = value;
    if (field == 'data') data.add(value);
  }, handleDone: (sink) {
    take(sink);
    sink.close();
  }));
}

/// bytes -> lines, for parseSse
Stream<String> sseLines(Stream<List<int>> bytes) => bytes.transform(utf8.decoder).transform(const LineSplitter());
