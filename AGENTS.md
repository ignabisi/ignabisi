# Agent instructions

GitHub profile repository. `README.md` is shown on the public profile page.
This file is the only source of agent instructions; `CLAUDE.md` just imports it.
If `../HANDOFF.md` exists, read it for the current state of work.

## Commands

```sh
python tools/check_repo.py
python -m unittest discover -s tests
```

Run both before committing.

## Rules

- The owner approved the wording of `README.md` and the diagram in `assets/routing.svg`.
  Do not change either without being asked.
- Write in natural, professional English, with a minimal layout that works in GitHub's
  light and dark modes.
- Do not invent experience, results, certifications or statistics.
- Do not name employers, clients, organizations, or specific computer or GPU models.
  For hardware acceleration, mention only CUDA and Metal.
- Never edit text between `<!-- progress:study:... -->` markers. It comes from the
  learning repository through `tools/sync_progress.py`, which also draws
  `assets/progress.svg`. Do not edit that file or copy progress figures anywhere else.
- Files listed under "Shared files" in `tools/README.md` must stay identical in
  `aws-ml-engineer`. Change both copies together.
- The diagram has two layouts in one file. The `compact` one is shown when the image is
  640 px wide or less; keep its text readable on phones.
- No secrets or personal contact details.
- Python standard library only. Pin GitHub Actions to full commit SHAs, and declare
  minimal `permissions`.
- Do not push, merge or publish without explicit approval.
