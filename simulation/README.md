# Evidence-Grounded Virtual Appellate Courtroom

Educational research prototype for the fictional appeal **Ahmed Khan v. The State**, Criminal Appeal No. 247/2026, before the Lahore High Court.

This software is not legal advice and is not a validated institutional examination tool. Case facts are fictional. Legal propositions available to the model are limited to the curated packet in `legal/cases/ahmed_appeal/`; formal Pakistani legal review is still pending.

## Run

```powershell
cd D:\fyp\simulation
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100

cd D:\fyp\simulation\courtroom_app
flutter run -d windows --dart-define=NQ_BASE_URL=http://127.0.0.1:8100 --dart-define=NQ_RESPONSE_TIMEOUT_SECONDS=700
```

The checked-in default is live Ollama and it never falls back to scripted text. A local ignored `service/.env` can temporarily select Google AI Studio for development:

```text
NQ_LLM_MODE=google
GOOGLE_API_KEY=your-temporary-key
NQ_GOOGLE_MODEL=gemini-3.6-flash
```

Google mode is for interactive development only; the frozen `judge_v0`/`judge_v1` research comparison remains pinned to the recorded Ollama digest, and the evaluation runner rejects non-Ollama responses. To run the visibly labelled test/demo mode:

```powershell
$env:NQ_LLM_MODE='scripted'
python -m uvicorn service.app.main:app --host 127.0.0.1 --port 8100
```

For a retained, development-only live Ollama smoke session across all five rounds and the scorecard:

```powershell
python evaluation\run_live_smoke.py --output evaluation\runs\live_ollama_full_session.json --timeout 700
```

On this measured local hardware, use a backend `NQ_LLM_TIMEOUT=650` and the Flutter `NQ_RESPONSE_TIMEOUT_SECONDS=700` define. These limits preserve slow live Ollama responses as live inference; failures still remain visible and retryable.

The State turn is live but closed: Ollama selects one packet argument ID, and the service renders its curated packet text and citations, still pending formal legal review. It never displays free-form State factual propositions.

See `METHODOLOGY.md`, `RESULTS.md`, `DEMO.md`, `VERIFICATION.md`, and `COMPLETION_AUDIT.md` for evaluation, demonstration, and current gate status.

On Windows, Flutter also requires Visual Studio's **Desktop development with C++** workload. This machine has the workload selected but its previous installation was cancelled. From an **Administrator PowerShell**, resume it with:

```powershell
& 'C:\Program Files (x86)\Microsoft Visual Studio\Installer\setup.exe' modify `
  --installPath 'C:\Program Files\Microsoft Visual Studio\2022\Community' `
  --add Microsoft.VisualStudio.Workload.NativeDesktop `
  --includeRecommended --passive --norestart
```

Then run `flutter doctor -v` and `flutter build windows`.

If the installer registration is still incomplete but the MSVC compiler and CMake are present, the checked Windows runner can be built without falsifying that state. From `courtroom_app`, open a Developer Command Prompt or run:

```powershell
cmd.exe /d /s /c 'call "C:\Program Files\Microsoft Visual Studio\2022\Community\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 >nul && cmake -S windows -B build\windows\manual-ninja-x64 -G Ninja && cmake --build build\windows\manual-ninja-x64 && cmake --install build\windows\manual-ninja-x64'
```

The runnable bundle is `build\windows\manual-ninja-x64\runner\courtroom_app.exe`. This uses the installed MSVC compiler and Flutter's normal CMake backend; it is a fallback until the Visual Studio installer is repaired.
