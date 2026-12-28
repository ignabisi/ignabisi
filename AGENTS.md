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
  learning repository through `tools/sync_progress.py`. Do not copy progress figures
  anywhere else.
- `check_repo.py` and its test also exist in `aws-ml-engineer`. Keep both copies identical.
- No secrets or personal contact details.
- Python standard library only. Pin GitHub Actions to full commit SHAs, and declare
  minimal `permissions`.
- Do not push, merge or publish without explicit approval.
