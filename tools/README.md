# Tools

Edit progress in the learning repository, not here.

```sh
python tools/sync_progress.py --dry-run                                      # preview
python tools/sync_progress.py                                                # from GitHub
python tools/sync_progress.py --source ../aws-ml-engineer/progress.json      # from a clone next to this one
python tools/check_repo.py                                                   # links, SVG, secrets
python -m unittest discover -s tests
```

## Setup

This repository works on its own, and there is nothing to install with `pip`. Clone
`aws-ml-engineer` next to it only to preview progress locally or to compare the files
that both repositories share.

- **Windows** (PowerShell): install [Git](https://git-scm.com/) and
  [Python 3.11 or later](https://www.python.org/downloads/). If `python` is not found,
  use `py`.
- **macOS** (Terminal): install Git with `xcode-select --install`, and Python 3.11 or
  later from [python.org](https://www.python.org/downloads/) or with
  `brew install python`. Use `python3` instead of `python`. The version that comes with
  Apple's tools is too old.

## Dependencies

| Task | Needs |
| :-- | :-- |
| `sync_progress.py` | Python 3.11 or later, plus internet access unless `--source` is a local file |
| `check_repo.py` | Python and Git, plus internet access with `--external` |
| Tests | Python and Git |
| CI and sync | GitHub-hosted runners, `actions/checkout` v7.0.1 and `actions/setup-python` v7.1.0 |

Python uses only its standard library.

## How progress reaches the profile

The learning repository owns the data. The
[sync workflow](../.github/workflows/sync-progress.yml) reads its public
`progress.json` without credentials and applies the same validation as the learning
repository. It then checks this repository and commits only `README.md` and
`assets/progress.svg`, if they changed.
Neither repository can write to the other. The workflow is off until the repository
variable `PROGRESS_AUTOMATION` is set to `true`.

`assets/progress.svg` is drawn from the same calculated value as the text, in the same
run, and the tests compare both files. The percentage is always in the text too, so the
bar is never the only way to read it. If the bar is deleted, restore it with
`git restore assets/progress.svg` before syncing. GitHub may show an old image for a few
minutes after a change.

## Known issues

Keep the sync workflow off until V2-01 is closed. Both were found in an independent review.

- **V2-01:** the workflow does not reject files that were already staged before its last
  step. It must check that every staged path is on the allowed list, including deletions
  and renames, and a test must stage an unrelated file and see it refused.
- **V2-03:** two local syncs running at once can leave the older result, because the
  download happens outside the lock. Run one at a time, and repeat it if in doubt. To
  close this, cover the download with the lock or compare source revisions, with a test
  for overlapping runs that still accepts reopened items.

## Limits

- It runs once a day, so an update can take 24 hours or more to appear. GitHub can
  delay or skip scheduled runs. To update sooner, run the workflow manually.
- `raw.githubusercontent.com` caches files for a few minutes.
- GitHub disables scheduled workflows in public repositories after 60 days without
  activity. Re-enable it in the Actions tab.
- The learning repository must be public, and its default branch must be `main`.
- Branch protection that blocks direct pushes to `main` also blocks this workflow.
- If the document is invalid or a sync fails, the run fails and the README keeps its last
  valid value.
- The sync does not wait for CI in the learning repository. It relies on its own
  validation.
- Locally, a change that another program saves at the exact moment the README is replaced
  can still be lost. Changes saved before that are detected and kept.

## Shared files

`study_plan.py`, `check_repo.py`, and in `tests/` `contract.json`, `contract.py`,
`test_study_plan.py` and `test_check_repo.py` are identical in `aws-ml-engineer`. If both
clones are side by side, the tests compare them. CI cannot, so run the tests locally
after changing any of them.

## Alternatives considered

| Option | Why not |
| :-- | :-- |
| Learning repository pushes here | Needs a stored credential with write access to this repository |
| `repository_dispatch` for instant updates | Also needs a stored cross-repository credential |
| GitHub App | Short-lived tokens, but a private key to store and more to maintain |
| Dynamic badge service | Depends on a third party |
