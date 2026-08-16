---
tags:
  - mobile
  - flutter
---
# Mobile

## Role
The Flutter app is the user-facing client for Android, web, and Windows.

## Stack
- Riverpod for state management
- go_router for navigation
- Dio for HTTP
- google_fonts for typography
- sqflite for offline local storage

## Platform URLs
- Web and Windows use `http://localhost:8000/api/v1`
- Android emulator uses `http://10.0.2.2:8000/api/v1`
- Physical Android devices should point at the host LAN IP

## Visual Notes
- Brand tokens center on deep green, gold accents, and a paper-like background.
- The app is bilingual by default, so every user-facing string should support English and Urdu.
