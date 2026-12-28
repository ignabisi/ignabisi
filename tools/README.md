# Tools

Python 3.11 or later, no dependencies.

```sh
python tools/sync_progress.py --dry-run                                      # preview
python tools/sync_progress.py                                                # from GitHub
python tools/sync_progress.py --source ../aws-ml-engineer/progress.json      # from a local clone
python tools/check_repo.py                                                   # links, SVG, secrets
python -m unittest discover -s tests
```

## How progress reaches the profile

The learning repository owns the data. The
[sync workflow](../.github/workflows/sync-progress.yml) reads its public
`progress.json` without credentials, then commits here only if the text changed.
Neither repository can write to the other. The workflow is off until the repository
variable `PROGRESS_AUTOMATION` is set to `true`.

## Limits

- It runs once a day, so an update can take 24 hours or more to appear. GitHub can
  delay or skip scheduled runs. To update sooner, run the workflow manually.
- `raw.githubusercontent.com` caches files for a few minutes.
- GitHub disables scheduled workflows in public repositories after 60 days without
  activity. Re-enable it in the Actions tab.
- The learning repository must be public, and its default branch must be `main`.
- Branch protection that blocks direct pushes to `main` also blocks this workflow.
- If a sync fails, the run fails and the README keeps its last valid value.

## Alternatives considered

| Option | Why not |
| :-- | :-- |
| Learning repository pushes here | Needs a stored credential with write access to this repository |
| `repository_dispatch` for instant updates | Also needs a stored cross-repository credential |
| GitHub App | Short-lived tokens, but a private key to store and more to maintain |
| Dynamic badge service | Depends on a third party |
