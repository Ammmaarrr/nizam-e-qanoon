---
tags:
  - graph
  - preview
---
# Vault Graph Preview

```mermaid
graph TD
  Home[Home]
  Map[Project Map]
  Architecture[Architecture]
  Backend[Backend]
  Mobile[Mobile]
  ML[ML]
  Runbook[Runbook]
  Decisions[Decisions]

  Home --> Map
  Home --> Architecture
  Home --> Backend
  Home --> Mobile
  Home --> ML
  Home --> Runbook
  Home --> Decisions

  Map --> Architecture
  Map --> Backend
  Map --> Mobile
  Map --> ML
  Map --> Runbook
  Map --> Decisions
```

## What This Shows
- `Home` is the main entry point.
- `Project Map` is the hub.
- The area notes branch out from both the home note and the map.
- This keeps the vault shallow and easy to navigate.
