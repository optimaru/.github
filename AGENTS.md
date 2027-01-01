# Agent instructions

- This repository is public. Write everything in English, and do not name private repositories or what is in them.
- Other repositories run `actions/coverage` and `actions/version` at `@main`, so a merge changes their CI and releases at once. Keep the inputs, outputs and defaults as they are, or change every caller in the same round.
- `actions/coverage`: run `python3 -m unittest discover -s actions/coverage -v`.
- `actions/version` has no tests. After a change to `version.py`, read `plan` and `publish` for both prod and stage, and run `plan` in a scratch clone of a repository that has release tags (Python 3.11 or newer). It changes files in the clone and pushes nothing:

  ```sh
  ENVIRONMENT=stage FILES=pyproject.toml GITHUB_OUTPUT=/dev/stdout python3 <this checkout>/actions/version/version.py plan
  ```

- A change to an action's inputs, outputs or behavior also changes its README.
- `profile/README.md` is the public page of the organization, not the README of this repository.
