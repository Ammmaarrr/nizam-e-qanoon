import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:http/testing.dart';
import 'package:http/http.dart' as http;
import 'package:nizam_app/data/courtroom_installer.dart';
import 'package:nizam_app/data/courtroom_launcher.dart';
import 'package:nizam_app/presentation/simulation.dart';

/// The server and the download, without the network or the disk: the real download, its sha256 check and the file
/// it leaves are tested in courtroom_installer_test.dart.
class _FakeInstaller extends CourtroomInstaller {
  final CourtroomRelease offer;
  final bool matches;
  _FakeInstaller(this.offer, {this.matches = true}) : super(MockClient((_) async => http.Response('', 500)), 'http://api');

  @override
  Future<CourtroomRelease> release() async => offer;

  @override
  Future<File> download(CourtroomRelease release, Directory into, void Function(int, int) progress) async {
    progress(release.size ?? 0, release.size ?? 0);
    if (!matches) {
      throw const CourtroomInstallFailure("The downloaded file did not match the server's, so it was deleted and not "
          'installed. Try again.');
    }
    return File('${into.path}/nomosphere.apk');
  }
}

const _offer = CourtroomRelease(
    available: true, size: 157286400, sha256: 'abc', versionCode: 2, version: '0.2.0', download: '/v1/apps/nomosphere.apk');

/// D-421 (owner): the Simulation tab opens Nomosphere when it is installed, and otherwise installs it.
void main() {
  Future<List<String>> pump(WidgetTester tester,
      {required CourtroomOnDevice device, CourtroomInstaller? installer, bool android = true}) async {
    // a phone's screen (360 x 800), so the tab is laid out as a reader sees it
    tester.view.physicalSize = const Size(1080, 2400);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    final installs = <String>[];
    final screen = SimulationScreen(
      android: android,
      onDevice: () async => device,
      installFile: (path) async {
        installs.add(path);
        return true;
      },
      downloads: () async => Directory('/downloads'),
    );
    await tester.pumpWidget(ProviderScope(
      overrides: [courtroomInstallerProvider.overrideWithValue(installer ?? _FakeInstaller(_offer))],
      child: MaterialApp.router(routerConfig: GoRouter(routes: [GoRoute(path: '/', builder: (_, __) => screen)])),
    ));
    await tester.pump();
    await tester.pump();
    return installs;
  }

  testWidgets('not installed: offers the install with its size, downloads, and hands the file to Android', (tester) async {
    final installs = await pump(tester, device: CourtroomOnDevice.absent);
    expect(find.text('Install Nomosphere · 150 MB'), findsOneWidget);
    expect(find.text('Enter the courtroom'), findsNothing);
    await tester.tap(find.text('Install Nomosphere · 150 MB'));
    await tester.pump();
    await tester.pump();
    expect(installs, ['/downloads/nomosphere.apk']);
    expect(find.text('Install'), findsOneWidget);           // stays until Android reports it installed
  });

  testWidgets('installed and current: one button enters the courtroom, no update offered', (tester) async {
    await pump(tester, device: const CourtroomOnDevice(true, versionCode: 2));
    expect(find.text('Enter the courtroom'), findsOneWidget);
    expect(find.textContaining('Update to'), findsNothing);
  });

  testWidgets('installed but older than the server: the update is offered beside it', (tester) async {
    await pump(tester, device: const CourtroomOnDevice(true, versionCode: 1));
    expect(find.text('Enter the courtroom'), findsOneWidget);
    expect(find.text('Update to 0.2.0 · 150 MB'), findsOneWidget);
  });

  testWidgets('a file that does not match the server is never installed', (tester) async {
    final installs = await pump(tester, device: CourtroomOnDevice.absent, installer: _FakeInstaller(_offer, matches: false));
    await tester.tap(find.text('Install Nomosphere · 150 MB'));
    await tester.pump();
    await tester.pump();
    expect(installs, isEmpty);
    expect(find.textContaining('did not match'), findsOneWidget);
    expect(find.text('Install Nomosphere · 150 MB'), findsOneWidget);
  });

  testWidgets('nothing on the server yet: said so, never an error', (tester) async {
    await pump(tester,
        device: CourtroomOnDevice.absent, installer: _FakeInstaller(const CourtroomRelease(available: false)));
    expect(find.text('Not available yet'), findsOneWidget);
    expect(find.text('Check again'), findsOneWidget);
  });

  testWidgets('off Android: says where it runs', (tester) async {
    await pump(tester, device: CourtroomOnDevice.absent, android: false);
    expect(find.text('Android only'), findsOneWidget);
  });

  testWidgets('the text hearing is gone from the tab', (tester) async {
    await pump(tester, device: const CourtroomOnDevice(true, versionCode: 2));
    expect(find.text('Your submission'), findsNothing);
    expect(find.text('Address the Court'), findsNothing);
  });
}
