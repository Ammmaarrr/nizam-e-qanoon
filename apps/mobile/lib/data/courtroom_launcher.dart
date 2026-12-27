import 'package:flutter/services.dart';

const courtroomChannel = MethodChannel('pk.nizam/nomosphere');

/// The courtroom service's address, which the 3D courtroom is given when this app opens it (D-421).
const nomosphereBaseUrl = String.fromEnvironment('NOMOSPHERE_BASE_URL', defaultValue: 'http://10.0.2.2:8100');

/// Whether the 3D courtroom app (unity/, package pk.nizam.nomosphere) is on this device, and which build.
class CourtroomOnDevice {
  final bool installed;
  final int? versionCode;
  final String? version;
  const CourtroomOnDevice(this.installed, {this.versionCode, this.version});
  static const absent = CourtroomOnDevice(false);
}

/// Asks Android whether the courtroom app is installed. Where nothing can answer (not Android, a test), absent.
Future<CourtroomOnDevice> courtroomOnDevice() async {
  try {
    final m = await courtroomChannel.invokeMapMethod<String, Object?>('courtroomInstalled');
    if (m == null || m['installed'] != true) return CourtroomOnDevice.absent;
    return CourtroomOnDevice(true, versionCode: (m['versionCode'] as num?)?.toInt(), version: m['version'] as String?);
  } on PlatformException {
    return CourtroomOnDevice.absent;
  } on MissingPluginException {
    return CourtroomOnDevice.absent;
  }
}

/// Opens the 3D courtroom app with the courtroom service's address. False when it is not installed or the platform
/// cannot open it, so the caller can offer to install it.
Future<bool> openCourtroom({String backendUrl = nomosphereBaseUrl}) async {
  try {
    return await courtroomChannel.invokeMethod<bool>('openCourtroom', {'backendUrl': backendUrl}) ?? false;
  } on PlatformException {
    return false;
  } on MissingPluginException {
    return false;
  }
}
