# Issue tracker — local markdown

This repo is local-only (no git remote). Issues live as markdown files under `.scratch/<feature>/` directories within this repo.

## Workflow

- Each issue is a file: `.scratch/<feature>/<issue-title>.md`
- Use a simple front-matter header for status tracking:

```markdown
---
status: open|in-progress|done
---
```

- The `triage`, `to-tickets`, and `to-spec` skills are configured to read/write here.
- No PR surface: this is a local-only repo with no PR workflow.

## Commands

The engineering skills will create files under `.scratch/` directly. No CLI tool (`gh`, `glab`) is required — all operations are filesystem-based.
