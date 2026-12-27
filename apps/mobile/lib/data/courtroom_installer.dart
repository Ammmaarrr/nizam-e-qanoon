import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:http/http.dart' as http;

/// What the server offers to install (GET /v1/apps/nomosphere, D-421).
class CourtroomRelease {
  final bool available;
  final int? size;
  final String? sha256;
  final int? versionCode;
  final String? version;
  final String? download;
  const CourtroomRelease({required this.available, this.size, this.sha256, this.versionCode, this.version, this.download});

  factory CourtroomRelease.fromJson(Map<String, dynamic> j) => CourtroomRelease(
        available: j['available'] == true && j['sha256'] is String && j['download'] is String,
        size: (j['size'] as num?)?.toInt(),
        sha256: j['sha256'] as String?,
        versionCode: (j['version_code'] as num?)?.toInt(),
        version: j['version'] as String?,
        download: j['download'] as String?,
      );

  /// "123 MB", for the install button
  String get sizeLabel => size == null ? '' : '${(size! / (1024 * 1024)).toStringAsFixed(0)} MB';
}

class CourtroomInstallFailure implements Exception {
  final String message;
  const CourtroomInstallFailure(this.message);
  @override
  String toString() => message;
}

/// Downloads the courtroom app from the Nizam server and checks it before Android is asked to install it: a file
/// whose sha256 is not the server's is deleted, never installed (docs/11).
class CourtroomInstaller {
  final http.Client _client;
  final String baseUrl;
  CourtroomInstaller(this._client, this.baseUrl);

  Future<CourtroomRelease> release() async {
    try {
      final r = await _client.get(Uri.parse('$baseUrl/v1/apps/nomosphere')).timeout(const Duration(seconds: 20));
      if (r.statusCode != 200) return const CourtroomRelease(available: false);
      return CourtroomRelease.fromJson(jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>);
    } on Exception {
      throw const CourtroomInstallFailure('The Nizam server could not be reached. Check the connection and try again.');
    }
  }

  /// Streams the file into [into], reporting (received, total); returns the checked file.
  Future<File> download(CourtroomRelease release, Directory into, void Function(int received, int total) progress) async {
    final file = File('${into.path}/nomosphere.apk');
    final part = File('${file.path}.part');
    if (await part.exists()) await part.delete();
    final sink = part.openWrite();
    final digest = _DigestSink();
    final hashing = sha256.startChunkedConversion(digest);
    var received = 0;
    try {
      final response = await _client.send(http.Request('GET', Uri.parse('$baseUrl${release.download}')));
      if (response.statusCode != 200) {
        throw const CourtroomInstallFailure('The courtroom app is not available from the server right now.');
      }
      final total = response.contentLength ?? release.size ?? 0;
      await for (final chunk in response.stream.timeout(const Duration(seconds: 60))) {
        sink.add(chunk);
        hashing.add(chunk);
        received += chunk.length;
        progress(received, total);
      }
    } on CourtroomInstallFailure {
      await _discard(sink, part);
      rethrow;
    } on Exception {
      await _discard(sink, part);
      throw const CourtroomInstallFailure('The download stopped. Check the connection and try again.');
    }
    await sink.close();
    hashing.close();
    if (digest.value?.toString() != release.sha256) {
      await part.delete();
      throw const CourtroomInstallFailure('The downloaded file did not match the server\'s, so it was deleted and not '
          'installed. Try again.');
    }
    if (await file.exists()) await file.delete();
    return part.rename(file.path);
  }

  Future<void> _discard(IOSink sink, File part) async {
    try {
      await sink.close();
    } on Exception {
      // the file is deleted below either way
    }
    if (await part.exists()) await part.delete();
  }
}

class _DigestSink implements Sink<Digest> {
  Digest? value;
  @override
  void add(Digest data) => value = data;
  @override
  void close() {}
}
