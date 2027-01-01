# Running Nomosphere from the Nizam-e-Qanoon app

Nomosphere is the courtroom part of Nizam-e-Qanoon (Aim 10). The Flutter app is how a user reaches it: the
**Simulation** tab in the footer and the **Continue to Nomosphere** button on Discover open the courtroom, the 3D Unity
app. When it is not installed, the Simulation tab downloads it from the Nizam API, checks it against the server's
sha256 and hands it to Android's installer (D-421). The in-app text hearing is gone (owner, D-421).

This page is for whoever clones this repository to integrate the courtroom with the rest of the app and run both.

## What a clone gives you, and what it does not

| Piece | In the clone? | What you do |
|---|---|---|
| Courtroom service (`simulation/service/`, FastAPI, port 8100) | Yes, the code | Install requirements, add a `.env`, start it |
| Unity courtroom project (`unity/`) | Yes, the code and art | Open with Unity **6000.0.25f1** (with Android Build Support) |
| Flutter app (`apps/mobile/`) with the Nomosphere button | Yes | `flutter run` |
| Android build script for the courtroom | Yes (`unity/Assets/Editor/BuildNomosphereAndroid.cs`) | Run it to make the APK |
| The courtroom APK (`pk.nizam.nomosphere`) | **No** (builds are git-ignored) | Build it, then install it on the phone |
| `simulation/service/.env` (model settings and keys) | **No** (git-ignored; see `.env.example`) | Create it |
| Piper voice models (`simulation/service/voice_models/`) | **No** | Run `python service/setup_local_voice.py` |
| A live language model | **No** | Choose one below |
| Unity `Library/` folder | **No** (regenerates) | The first open of the project takes a while |

## 1. Start the courtroom service

```powershell
cd simulation
python -m pip install -r service\requirements.txt
python service\setup_local_voice.py          # downloads the Piper voices
copy service\.env.example service\.env       # then edit it, see below
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

Check `http://127.0.0.1:8100/ready`. The service keeps the legal packet, citation and audit rules itself; the model
only writes the replies.

Choose the model in `service/.env` (the repository does not contain any keys):

- **Google AI Studio** (`NQ_LLM_MODE=google` plus your own `GOOGLE_API_KEY`): for interactive development only.
- **Local Ollama** (`qwen3:4b`): the default for runs that need to be repeatable.
- **Scripted** (`NQ_LLM_MODE=scripted`): fixed replies for demos. It is always labelled as scripted on screen.
- **Kaggle GPU tunnel — what the project runs (D-333):** the courtroom uses the project's writer, Qwen4-35B-A3B, on a
  Kaggle session it shares with the grounded answers. `bash tools/kaggle/nq_live.sh push` starts it (private kernel,
  ~20 min to load) and `bash tools/kaggle/nq_connect.sh` writes this `.env` (`NQ_LLM_MODE=kaggle_tunnel`, the local
  relay `http://127.0.0.1:8899`, the token from `~/.nq/`) and starts the service on `0.0.0.0:8100`. The original
  Qwen3-14B launcher (`ml/courtroom_corpus/kaggle/live_backend/README.md`) is kept. The token never goes in the
  repository.
- **The speech recogniser (optional, D-431, D-442):** `KG_ACCOUNT=n bash tools/kaggle/nq_live.sh speechpush` serves
  whisper-large-v3-turbo in 8 bits on one Kaggle T4; `KG_SPEECH_ACCOUNT=n` before `nq_connect.sh` connects it. Without it
  dictation is read on this machine, which is good enough for English only. On an account that also holds the private datasets
  `nq-llama-server` (`serverput`) and `nq-mio-voice` (`voiceput`), the same session makes the court's live voices (D-454).

## 2. Build and install the courtroom app (Android)

Close the Unity editor first. Then, from the repository root:

```powershell
$env:NQ_ANDROID_SDK = "C:\path\to\Android\Sdk"
$env:NQ_ANDROID_NDK = "C:\path\to\Android\Sdk\ndk\23.1.7779620"
$env:NQ_ANDROID_JDK = "C:\path\to\Unity\6000.0.25f1\Editor\Data\PlaybackEngines\AndroidPlayer\OpenJDK"
& "C:\path\to\Unity\6000.0.25f1\Editor\Unity.exe" -batchmode -quit -projectPath unity -buildTarget Android -executeMethod BuildNomosphereAndroid.Build
adb install -r unity\Builds\nomosphere.apk
adb reverse tcp:8100 tcp:8100                # the phone reaches the service on this computer
```

The build needs roughly 4.5 GB of free disk space. `adb reverse` has to be run again each time the phone is
reconnected. `NQ_COURTROOM_VERSION` and `NQ_COURTROOM_VERSION_CODE` set the build's version (raise the code for each
release, so installed phones are offered the update); `NQ_ANDROID_X86_64=1` adds x86_64 for an emulator. The build
writes `nomosphere.apk.json` beside the file with the version it set. It asks for OpenGL ES 3 first and Vulkan second:
with Unity's automatic choice the player took Vulkan, and it crashed 16 s after start on the emulator's software GPU.

**Serving it to phones (D-421).** Start the API with `NIZAM_COURTROOM_APK=<path>/nomosphere.apk`. The app reads
`GET /v1/apps/nomosphere` (package, version, version code, size, sha256) and downloads `GET /v1/apps/nomosphere.apk`.
With no file configured the tab says the courtroom is not available yet. Android asks the reader once to allow this
app to install apps. A Google Play release cannot use that permission; there the courtroom gets its own listing and
the button opens it.

**On a phone (D-439).** A tap on the court hurries the speaker, a finger drawn across it looks about, and a finger that
began on a button does neither (`unity/Assets/Scripts/CourtroomTouch.cs`). The scene starts on Low detail and is drawn at 720
lines (900 on Medium, 1080 on High) whatever the screen has; Settings offers all three. Many papers are one shape there rather
than one shape drawn many times, because OpenGL ES promises a vertex shader only 256 vectors. The interface starts at 125%. The
recorded voices are not in the app: the courtroom service sends them, so a phone hears a new pack without an update.

**Its address.** The Nizam app opens the courtroom with the courtroom service's address (`NOMOSPHERE_BASE_URL`, the
intent extra `nq_backend_url`), and the courtroom's voice routes follow it (`unity/Assets/Scripts/LaunchSettings.cs`).
A developer's `NQ_UNITY_BACKEND_URL` still wins; with neither, `Resources/BackendConfig.json` stands.

## 3. Run the Flutter app

```powershell
cd apps\mobile
flutter run -d <device>
```

On **Android with the courtroom app installed**, the button opens it ("Enter the courtroom"), with an update offered
beside it when the server holds a newer version code. Without it, the Simulation tab offers "Install Nomosphere" with
its size. Off Android the tab says the courtroom runs as its own Android app.

## Where the integration lives

- `apps/mobile/lib/presentation/simulation.dart`: the Simulation tab (open, install, update).
- `apps/mobile/lib/presentation/discover.dart`: the Nomosphere intro; its button opens the courtroom, or goes to the
  Simulation tab to install it.
- `apps/mobile/lib/data/courtroom_launcher.dart`: asks Android whether the courtroom app is installed and opens it.
- `apps/mobile/lib/data/courtroom_installer.dart`: downloads it and checks its sha256.
- `apps/mobile/android/.../MainActivity.kt` and `AndroidManifest.xml`: the Android side. The courtroom's package name
  is `pk.nizam.nomosphere`; the Flutter app's is `pk.nizam.nizam_app`.
- `nizam/api/companion.py`: the API's two installer routes.
- `simulation/service/`: the courtroom API that the Unity app talks to.

## Known limits

- The Nizam app and the courtroom app are two Android apps. The Nizam app does not log the user in to the courtroom.
- The courtroom has been run on one Samsung phone (an earlier build), on Windows and on an Android 16 emulator. The build
  with touch controls (0.2.1, D-439, D-441) has not yet been run on a real phone.
- The legal packet has not had a lawyer's sign-off, and the hearing says so on screen.
