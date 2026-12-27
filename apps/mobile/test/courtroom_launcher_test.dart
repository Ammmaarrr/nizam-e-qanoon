import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/data/courtroom_launcher.dart';

void main() {
  final messenger = TestWidgetsFlutterBinding.ensureInitialized().defaultBinaryMessenger;

  test('reports whether the courtroom app opened, and gives it the courtroom service address (D-421)', () async {
    MethodCall? seen;
    messenger.setMockMethodCallHandler(courtroomChannel, (call) async {
      seen = call;
      return true;
    });
    expect(await openCourtroom(backendUrl: 'http://court.example:8100'), isTrue);
    expect(seen?.method, 'openCourtroom');
    expect((seen?.arguments as Map)['backendUrl'], 'http://court.example:8100');
    messenger.setMockMethodCallHandler(courtroomChannel, (_) async => false);
    expect(await openCourtroom(), isFalse);
  });

  test('is false where nothing can open it', () async {
    messenger.setMockMethodCallHandler(courtroomChannel, null);
    expect(await openCourtroom(), isFalse);
  });

  test('reads whether it is installed and which build', () async {
    messenger.setMockMethodCallHandler(courtroomChannel,
        (call) async => {'installed': true, 'versionCode': 3, 'version': '0.3.0'});
    final on = await courtroomOnDevice();
    expect(on.installed, isTrue);
    expect(on.versionCode, 3);
    expect(on.version, '0.3.0');
    messenger.setMockMethodCallHandler(courtroomChannel, (call) async => {'installed': false});
    expect((await courtroomOnDevice()).installed, isFalse);
    messenger.setMockMethodCallHandler(courtroomChannel, null);
    expect((await courtroomOnDevice()).installed, isFalse);
    messenger.setMockMethodCallHandler(courtroomChannel, (_) async => throw PlatformException(code: 'x'));
    expect((await courtroomOnDevice()).installed, isFalse);
  });
}
