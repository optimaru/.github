# version

Assigns and publishes release versions for optimaru deployment workflows.

## Which bump to choose

Every optimaru repository follows this rule. Pick the highest row that applies to anything in the release.

| Bump | When |
| --- | --- |
| `major` | A large change: a redesign, or a contract that callers have to be rewritten for |
| `minor` | A new feature, or any change to an existing schema, however small: a request or response field, an error code, a default, an event, a file format |
| `patch` | Everything else: bug fixes, small improvements, refactoring, speed, wording, documentation |

The rule is the same below 1.0. Libraries that are released by tag use it too.

## How the version is written

| Deploy | Tag | `pyproject.toml` | `package.json` | GitHub release |
| --- | --- | --- | --- | --- |
| prod | `vX.Y.Z`: the latest `vX.Y.Z` raised by the chosen bump (major, minor, patch (default; also when the caller passes an empty bump)) | `X.Y.Z`, committed to `main` | `X.Y.Z`, committed to `main` | yes, notes generated since the previous release |
| stage | `vX.Y.Z-stageN`: the latest `vX.Y.Z`, N counting up from 0 | `X.Y.Z+stageN` in the build only | `X.Y.Z-stageN` in the build only | no |

If the repository has no `vX.Y.Z` tag, the action starts from the version in the first file
listed in `files`. It also updates any adjacent `uv.lock` or `package-lock.json`.
The publish step pushes the tag and, for production, the version commit after deployment succeeds.

```yaml
permissions:
  contents: write
  pull-requests: write # only where main takes pull requests alone
steps:
  - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4.4.0
  - id: version
    uses: optimaru/.github/actions/version@main
    with:
      environment: ${{ inputs.environment == 'prod' && 'prod' || 'stage' }}
      bump: ${{ inputs.bump }}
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
