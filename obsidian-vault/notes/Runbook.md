---
tags:
  - runbook
  - ops
---
# Runbook

## Start Services
- Backend: `D:\fyp\start_backend.bat`
- Flutter web: `cd D:\fyp\mobile && flutter run -d chrome --web-port 9090`
- Flutter Android: `cd D:\fyp\mobile && flutter run -d emulator-5554`

## Common Checks
- Use `backend/test_connection.py` to verify database connectivity.
- Check `backend/app/core/config.py` when environment values look wrong.
- Confirm the local ports and platform URLs before debugging client-server issues.

## Known Constraints
- Port 9090 is used for web on this machine.
- Supabase direct access is preferred over the broken pooler path.
- Windows desktop Flutter builds require Developer Mode.
