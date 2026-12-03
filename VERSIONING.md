# Version ledger

This repository uses semantic versions: `MAJOR.MINOR.PATCH`.

| Range | Meaning | Git status |
| --- | --- | --- |
| `v0.1.0` | First recorded release | Existing local tag |
| `v0.2.0`, `v0.3.0` | Never cut | Intentionally absent; never backfill tags |
| `v0.4.0` to `v0.9.0` | Recorded historical releases | Existing local tags |
| `v0.10.0` to `v0.14.2` | Development candidates | Historical changelog entries, not releases |
| `v0.14.3-candidate` | Earlier packet snapshot (`1.0.2-draft-review`) | Pre-release tag; superseded |
| `v0.14.4-candidate` | Current packet snapshot (`1.0.3-draft-review`), AI-drafted corrections | Pre-release tag; external legal sign-off remains pending |

## Rules

1. A final `vX.Y.Z` tag is created only from a committed, tested release scope.
2. A `vX.Y.Z-candidate` tag may freeze a tested internal snapshot, but never
   claims legal approval, production readiness, or a release.
3. The reviewer sign-off must name the exact packet version. A packet-content
   change requires a patch version bump and invalidates an earlier approval.
4. Never add retrospective tags for versions that did not exist.
5. Push a commit and its tag only when explicitly requested.
