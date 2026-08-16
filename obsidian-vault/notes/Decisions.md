---
tags:
  - decisions
  - adr
---
# Decisions

## Settled Decisions

- The vault stays inside the repo (`obsidian-vault/`) so it's versioned with git and readable by Claude Code without any Obsidian app or sync step.
- Root `CLAUDE.md` §1a now points at this vault, so Claude sessions know it exists and will consult it for cross-area context instead of re-deriving architecture per task.
- Mirroring is manual, not automatic: root `CLAUDE.md` is the source of truth, and the vault notes are condensed summaries kept in sync by hand whenever the underlying facts change.

## Open Decisions

- Whether to add daily notes, task tracking, or meeting notes.
- Whether staleness between `CLAUDE.md` and the vault should be checked by a script/hook instead of manual discipline.

## Current Rules

- Keep notes short and linked.
- Prefer factual summaries over long prose.
- Update this vault when architecture or run commands change — do it in the same edit that changes `CLAUDE.md`, not as a follow-up.
