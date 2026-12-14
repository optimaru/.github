# version

Assigns and publishes release versions for optimaru deployment workflows.

| Deploy | Tag | `pyproject.toml` | `package.json` | GitHub release |
| --- | --- | --- | --- | --- |
| prod | `vYYYY.M.N`: year and month of the deploy (Asia/Seoul), N = that month's production deploy count from 1 (`v2026.12.7` = the seventh in December 2026) | `YYYY.M.N`, committed to `main` | `YYYY.M.N`, committed to `main` | yes, notes generated since the previous release |
| stage | `vX.Y.Z-stageN`: the latest `vX.Y.Z`, N counting up from 0 | `X.Y.Z+stageN` in the build only | `X.Y.Z-stageN` in the build only | no |

Releases from before calendar versions (`v0.9.98` and the like) stay and sort below. The deploy date is on the
GitHub release (in UTC: a deploy in the first nine hours of a month in Seoul shows the previous day). The `bump` input is ignored (a value other than empty or patch prints a warning); it stays so older
callers keep working. Stage versions build on the latest `vX.Y.Z`, so a repository with no prod tag yet
starts from the version in the first file listed in `files`. It also updates any adjacent `uv.lock` or `package-lock.json`.
The publish step pushes the tag and, for production, the version commit after deployment succeeds.

```yaml
permissions:
  contents: write
  pull-requests: write # only where main takes pull requests alone
steps:
  - uses: actions/checkout@v4
  - id: version
    uses: optimaru/.github/actions/version@main
    with:
      environment: ${{ inputs.environment == 'prod' && 'prod' || 'stage' }}
      files: |
        pyproject.toml
  # ... build and deploy ...
  - uses: optimaru/.github/actions/version/publish@main
    with:
      environment: ${{ inputs.environment == 'prod' && 'prod' || 'stage' }}
      tag: ${{ steps.version.outputs.tag }}
      previous_tag: ${{ steps.version.outputs.previous_tag }}
      existing: ${{ steps.version.outputs.existing }}
      files: ${{ steps.version.outputs.files }}
```

A run on a `vX.Y.Z` tag ref with `environment: prod` deploys that release as it is
(`existing` is true) and only creates its GitHub release if it is missing. Repositories
whose prod deploys run from tags use this: a dispatch workflow raises the version with
`publish` and `release: false`, then starts the deploy on the new tag.

The prod version commit is pushed to `main` with `GITHUB_TOKEN`, which starts no other
workflow. If `main` moved meanwhile the commit is replayed on top. If `main` refuses the
push (a ruleset that requires pull requests), the action opens a pull request
`Release vX.Y.Z [skip ci]` from `release/vX.Y.Z`, squash-merges it and deletes the branch;
the tag then sits on the release commit, one commit beside `main`, with the same files. That
path needs `pull-requests: write` on the job, the organization setting "Allow GitHub Actions
to create and approve pull requests", and a ruleset that asks for no approval or status
check. If it cannot merge either, the tag and release still go out and a warning says to
raise the files in a PR.

Tests: `python3 -m unittest discover -s actions/version` (the `test` workflow runs them).
