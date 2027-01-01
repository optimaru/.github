# optimaru/.github

The public profile of the optimaru organization and the GitHub Actions its repositories share.

| Path | What it is |
| --- | --- |
| `profile/` | The page at [github.com/optimaru](https://github.com/optimaru): `README.md` and the logos |
| [`actions/coverage`](actions/coverage/README.md) | Writes line and function coverage to the job summary and can fail below a minimum |
| [`actions/version`](actions/version/README.md) | Works out the version of a deploy, then tags and releases it. Also says which bump to choose |
| `.github/workflows/` | This repository's own checks: the tests of the coverage action, Claude reviews and `@claude` mentions |

Other repositories run these actions at `@main`. A merge here changes their CI and releases at once.

## Tests

```sh
python3 -m unittest discover -s actions/coverage -v
```

`actions/version` has no tests. [AGENTS.md](AGENTS.md) says how to try it before a merge.
