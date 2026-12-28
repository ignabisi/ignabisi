# Tools

Edit progress in the learning repository, not here.

```sh
python tools/sync_progress.py --dry-run                                      # preview
python tools/sync_progress.py                                                # from GitHub
python tools/sync_progress.py --source ../aws-ml-engineer/progress.json      # from a local clone
python tools/check_repo.py                                                   # links, SVG, secrets
python -m unittest discover -s tests
```

## Setup

There is nothing to install with `pip`. Clone this repository and
[aws-ml-engineer](https://github.com/ignabisi/aws-ml-engineer) side by side in the same
folder.

- **Windows** (PowerShell): install [Git](https://git-scm.com/) and
  [Python](https://www.python.org/downloads/). If `python` is not found, use `py`.
- **macOS** (Terminal): install Git with `xcode-select --install`, and Python from
  [python.org](https://www.python.org/downloads/) or with `brew install python`. Use
  `python3` instead of `python`. The version that comes with Apple's tools is too old.

## Dependencies

| Dependency | Needed for |
| :-- | :-- |
| Python 3.11 or later, standard library only | All tools and tests |
| Git | Version control, and listing files in `check_repo.py` |
| `progress.json` in `aws-ml-engineer` | Progress data, `schema_version` 1 |
| `raw.githubusercontent.com` | Reading that file, except with a local `--source` |
| GitHub Actions hosted runners | CI and sync, with Python 3.13 |
| `actions/checkout` v7.0.1, `actions/setup-python` v7.1.0 | CI and sync, pinned to commits |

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
