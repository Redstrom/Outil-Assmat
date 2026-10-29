# Domain docs

## Layout: single-context

This repo uses a **single-context** layout:

- `CONTEXT.md` at the repo root — high-level overview of the project, its architecture, and key decisions
- `docs/adr/` — Architecture Decision Records (one file per decision), numbered sequentially (e.g. `001-use-sqlalchemy.md`)

## Consumer rules

- `CONTEXT.md` is the entry point. It should be readable in ~2-3 minutes.
- ADRs in `docs/adr/` are consumed in chronological order when they exist.
- Both files are read by the `implement`, `tdd`, and `to-spec` skills to understand project context before taking action.
- The `improve-codebase-architecture` skill writes ADRs to `docs/adr/`.
