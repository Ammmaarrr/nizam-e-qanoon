import 'dart:convert';
import 'dart:io';

import 'package:crypto/crypto.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:nizam_app/data/courtroom_installer.dart';

/// D-421: the courtroom app is downloaded from the Nizam server and installed only if its sha256 is the server's.
void main() {
  final apk = List<int>.generate(300000, (i) => i % 251);
  final good = sha256.convert(apk).toString();

  http.Client server({String? sha, int status = 200, bool available = true}) => MockClient.streaming((req, _) async {
        if (req.url.path == '/v1/apps/nomosphere') {
          final body = utf8.encode(jsonEncode(available
              ? {'package': 'pk.nizam.nomosphere', 'available': true, 'version': '0.2.0', 'version_code': 2,
                  'size': apk.length, 'sha256': sha ?? good, 'download': '/v1/apps/nomosphere.apk'}
              : {'package': 'pk.nizam.nomosphere', 'available': false}));
          return http.StreamedResponse(Stream.value(body), 200);
        }
        if (status != 200) return http.StreamedResponse(const Stream.empty(), status);
        // in pieces, as a network gives it
        return http.StreamedResponse(
            Stream.fromIterable([for (var i = 0; i < apk.length; i += 65536) apk.sublist(i, (i + 65536).clamp(0, apk.length))]),
            200, contentLength: apk.length);
      });

  late Directory dir;
  setUp(() => dir = Directory.systemTemp.createTempSync('courtroom'));
  tearDown(() => dir.deleteSync(recursive: true));

  test('reads what the server offers', () async {
    final r = await CourtroomInstaller(server(), 'http://api').release();
    expect(r.available, isTrue);
    expect(r.versionCode, 2);
    expect(r.sizeLabel, '0 MB');
    expect((await CourtroomInstaller(server(available: false), 'http://api').release()).available, isFalse);
  });

  test('a file that matches the server is kept, with progress to the end', () async {
    final installer = CourtroomInstaller(server(), 'http://api');
    final seen = <int>[];
    final file = await installer.download(await installer.release(), dir, (got, total) {
      expect(total, apk.length);
      seen.add(got);
    });
    expect(await file.readAsBytes(), apk);
    expect(file.path.endsWith('nomosphere.apk'), isTrue);
    expect(seen.last, apk.length);
    expect(seen.length, greaterThan(1));
  });

  test('a file that does not match is deleted and never offered for install', () async {
    final installer = CourtroomInstaller(server(sha: '0' * 64), 'http://api');
    final release = await installer.release();
    await expectLater(installer.download(release, dir, (_, __) {}),
        throwsA(isA<CourtroomInstallFailure>().having((e) => e.message, 'message', contains('did not match'))));
    expect(dir.listSync(), isEmpty);
  });

  test('a download the server refuses leaves nothing behind', () async {
    final installer = CourtroomInstaller(server(status: 404), 'http://api');
    final release = await installer.release();
    await expectLater(installer.download(release, dir, (_, __) {}), throwsA(isA<CourtroomInstallFailure>()));
    expect(dir.listSync(), isEmpty);
  });

  test('an unreachable server says so', () async {
    final down = MockClient((_) async => throw const SocketException('down'));
    await expectLater(CourtroomInstaller(down, 'http://api').release(), throwsA(isA<CourtroomInstallFailure>()));
  });
}
