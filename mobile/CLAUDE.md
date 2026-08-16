# Mobile — Claude context

Flutter 3.32.6 app. Targets: Android, Web, Windows desktop. Bilingual (English + Urdu).

## Layout

```
mobile/
├── lib/
│   ├── main.dart            Entry — ProviderScope, MaterialApp.router
│   ├── core/
│   │   ├── constants/app_constants.dart   API base URL, official portal URLs, categories, storage keys
│   │   └── theme/app_theme.dart           Light + dark themes (Material 3)
│   ├── data/                API clients, local SQLite, repos
│   └── presentation/        Screens, widgets, Riverpod providers, go_router config
├── web/, android/, windows/   platform runners (generated via `flutter create --platforms=...`)
└── pubspec.yaml
```

## Stack

- **State:** Riverpod
- **Routing:** go_router
- **HTTP:** Dio (timeout 60s — see `AppConstants.apiTimeout`)
- **Fonts:** google_fonts (Playfair Display for headings, Lato for body)
- **Local DB:** sqflite (name: `nizam_offline.db`, version 1)

## API base URL per platform

`lib/core/constants/app_constants.dart → apiBaseUrl` is a single constant.

| Platform | Correct value |
|---|---|
| Windows desktop / Chrome web | `http://localhost:8000/api/v1` |
| Android emulator | `http://10.0.2.2:8000/api/v1` |
| Physical Android device | `http://<host-LAN-IP>:8000/api/v1` |

Flip the constant per build, or route based on `Platform.isAndroid` at runtime.

## Theme — Flutter 3.32 API note

`ThemeData.cardTheme` now takes `CardThemeData`, **not** `CardTheme`. Same shape, different class name. The file already uses `CardThemeData(...)` — if you regenerate from older templates you'll need to re-apply this rename.

## Launch

```bat
REM Web (port 9090 because 3000/8080 are Hyper-V reserved on this machine)
cd D:\fyp\mobile
flutter run -d chrome --web-port 9090

REM Windows desktop — requires Developer Mode ON (plugin symlinks)
flutter run -d windows

REM Android — emulator must be up (AVD_HOME is D:\android_avd on this machine)
flutter run -d emulator-5554
```

## Official portal URLs

Hard-coded in `app_constants.dart` under `officialPortals`. These are the **only** external links the app should surface. Never AI-generate government URLs; always load from this constant.

## Brand tokens

| Token | Hex | Purpose |
|---|---|---|
| `primaryGreen` | `#1B5E20` | Deep Islamic green — primary brand |
| `accentGold` | `#FFB300` | Legal gold — accents, badges |
| `backgroundCream` | `#FFFBF0` | Paper-like background |
| `errorRed` | `#B71C1C` | Errors |

## Known quirks

- Windows desktop build fails without Developer Mode → `ms-settings:developers`.
- Web build requires `web/index.html` etc. — regenerate with `flutter create --platforms=web .` if missing.
- First web hot-reload after `pub get` can be slow; subsequent reloads are instant.
