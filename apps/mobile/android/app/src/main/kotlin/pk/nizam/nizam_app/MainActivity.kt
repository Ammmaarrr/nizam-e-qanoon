package pk.nizam.nizam_app

import android.content.pm.PackageManager
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "pk.nizam/nomosphere").setMethodCallHandler { call, result ->
            when (call.method) {
                // D-421: whether the courtroom app is installed, and its version code, so the app offers an update
                "courtroomInstalled" -> result.success(installed())
                // opens it with the courtroom service's address, so the phone has one setting, not two
                "openCourtroom" -> {
                    val courtroom = packageManager.getLaunchIntentForPackage(COURTROOM)
                    if (courtroom != null) {
                        call.argument<String>("backendUrl")?.let { courtroom.putExtra("nq_backend_url", it) }
                        startActivity(courtroom)
                    }
                    result.success(courtroom != null)
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun installed(): Map<String, Any?> = try {
        val info = if (Build.VERSION.SDK_INT >= 33) {
            packageManager.getPackageInfo(COURTROOM, PackageManager.PackageInfoFlags.of(0))
        } else {
            @Suppress("DEPRECATION") packageManager.getPackageInfo(COURTROOM, 0)
        }
        val code = if (Build.VERSION.SDK_INT >= 28) info.longVersionCode else @Suppress("DEPRECATION") info.versionCode.toLong()
        mapOf("installed" to true, "versionCode" to code, "version" to info.versionName)
    } catch (e: PackageManager.NameNotFoundException) {
        mapOf("installed" to false)
    }

    companion object {
        const val COURTROOM = "pk.nizam.nomosphere"
    }
}
