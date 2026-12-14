#!/usr/bin/env python3
"""Versioning shared by the deploy workflows of the optimaru repositories.

Production releases are calendar versions `vYYYY.M.N`: the year and month of the
deploy (Asia/Seoul) and N, the deploy's number in that month counting from 1 —
`v2026.12.7` is the seventh production deploy of December 2026. The day is on the
GitHub release (shown in UTC, so a deploy in the first nine hours of a month may show
the previous day). Stage deploys are `vX.Y.Z-stageN`: the latest production version
with a counter that starts at 0 and grows with each stage deploy of that version.
Releases before the switch (`v0.9.98` and the like) stay as they are and sort below.

  plan     work out the version, write it into the versioned files of the
           checkout (so the build carries it) and set the step outputs.
  publish  after the deploy succeeded: stage pushes its tag on the deployed
           commit; prod commits the versioned files on top of the deployed
           commit, tags that commit, pushes the tag, brings the commit to the
           default branch (through a pull request where the branch takes
           nothing else) and creates the GitHub release with generated notes.

Versioned files: `pyproject.toml` gets the PEP 440 form (`1.2.3`,
`1.2.3+stage0`) and a `uv.lock` next to it follows; `package.json` (and a
`package-lock.json` next to it) gets the semver form (`1.2.3`, `1.2.3-stage0`).
Inputs come from environment variables (see action.yml), never from argv.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROD_TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
SEMVER = re.compile(r"^(\d+)\.(\d+)\.(\d+)")

Version = tuple[int, int, int]


def git(*args: str, check: bool = True) -> str:
    result = subprocess.run(["git", *args], capture_output=True, text=True)
    if check and result.returncode != 0:
        # The output is captured, so say why git failed before stopping.
        fail(f"git {' '.join(args)}: {(result.stderr or result.stdout).strip()}")
    return result.stdout.strip()


def fail(message: str) -> None:
    print(f"::error::{message}")
    sys.exit(1)


def fmt(v: Version) -> str:
    return ".".join(map(str, v))


def files() -> list[Path]:
    paths: list[Path] = []
    for line in os.environ.get("FILES", "").splitlines():
        if pattern := line.strip():
            # A glob (apps/*/package.json) expands in sorted order; a plain path is kept as given.
            paths += sorted(Path().glob(pattern)) if any(c in pattern for c in "*?[") else [Path(pattern)]
    for path in paths:
        if path.name not in ("pyproject.toml", "package.json"):
            fail(f"{path}: only pyproject.toml and package.json are versioned files")
        if not path.is_file():
            fail(f"{path}: no such file")
    return paths


def output(**values: str) -> None:
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        for key, value in values.items():
            out.write(f"{key}={value}\n")


def summary(text: str) -> None:
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as out:
            out.write(text + "\n")


# --- versioned files -------------------------------------------------------------------------


def project_table(text: str) -> tuple[int, int]:
    """Start and end offsets of the [project] table of a pyproject.toml."""
    start = re.search(r"(?m)^\[project\]\s*$", text)
    if not start:
        raise ValueError("no [project] table")
    end = re.search(r"(?m)^\[", text[start.end() :])
    return start.end(), start.end() + end.start() if end else len(text)


def read_version(path: Path) -> str | None:
    if path.name == "pyproject.toml":
        return tomllib.loads(path.read_text()).get("project", {}).get("version")
    return json.loads(path.read_text()).get("version")


def write_pyproject(path: Path, version: str) -> None:
    text = path.read_text()
    start, end = project_table(text)
    table, n = re.subn(r'(?m)^(version\s*=\s*)"[^"]*"', rf'\g<1>"{version}"', text[start:end], count=1)
    if not n:
        fail(f"{path}: [project] has no static version")
    path.write_text(text[:start] + table + text[end:])
    lock = path.with_name("uv.lock")
    if lock.is_file():
        name = re.sub(r"[-_.]+", "-", tomllib.loads(path.read_text())["project"]["name"]).lower()
        pattern = rf'(?m)^(\[\[package\]\]\nname = "{re.escape(name)}"\nversion = )"[^"]*"'
        text, n = re.subn(pattern, rf'\g<1>"{version}"', lock.read_text(), count=1)
        if n:
            lock.write_text(text)


def write_package_json(path: Path, version: str) -> None:
    text = path.read_text()
    # Only the top-level key: at the indent of the file's first key (two spaces, four, a tab ...), before any nested
    # object — nested keys sit deeper.
    first = re.search(r'(?m)^([ \t]+)"', text)
    indent = re.escape(first.group(1)) if first else "(?!)"
    text, n = re.subn(rf'(?m)^({indent})("version"\s*:\s*)"[^"]*"', rf'\g<1>\g<2>"{version}"', text, count=1)
    if not n:
        fail(f'{path}: no top-level "version" field')
    path.write_text(text)
    lock = path.with_name("package-lock.json")
    if lock.is_file():
        data = json.loads(lock.read_text())
        data["version"] = version
        if "" in data.get("packages", {}):
            data["packages"][""]["version"] = version
        lock.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def stamp(paths: list[Path], semver: str, pep440: str) -> list[Path]:
    """Write the version; return every file that changed (lockfiles included)."""
    for path in paths:
        if path.name == "pyproject.toml":
            write_pyproject(path, pep440)
        else:
            write_package_json(path, semver)
    return [Path(p) for p in git("diff", "--name-only").splitlines()]


# --- plan ------------------------------------------------------------------------------------


def prod_versions(tags: list[str]) -> list[Version]:
    return sorted(tuple(map(int, m.groups())) for t in tags if (m := PROD_TAG.match(t)))


# Korea has no daylight saving time: a fixed offset needs no tz database on the runner.
SEOUL = timezone(timedelta(hours=9), "Asia/Seoul")


def calendar_version(released: list[Version], now: datetime) -> Version:
    """vYYYY.M.N: N is one more than the highest release of that month, starting at 1."""
    numbers = [n for y, m, n in released if (y, m) == (now.year, now.month)]
    return (now.year, now.month, max(numbers) + 1 if numbers else 1)


def plan() -> None:
    environment = os.environ["ENVIRONMENT"]
    if environment not in ("prod", "stage"):
        fail(f"environment must be prod or stage, not {environment!r}")
    paths = files()
    git("fetch", "--force", "--tags", "--quiet", "origin")
    tags = git("tag", "--list", "v*").splitlines()
    released = prod_versions(tags)

    base: Version = (0, 0, 0)
    if released:
        base = released[-1]
    elif paths and (current := read_version(paths[0])) and (m := SEMVER.match(current)):
        base = tuple(map(int, m.groups()))

    ref = os.environ.get("GITHUB_REF", "")
    previous = ""
    existing = "false"
    if environment == "prod" and (m := PROD_TAG.match(ref.removeprefix("refs/tags/"))) and ref.startswith("refs/tags/"):
        # A run on a production tag deploys that release; the tag commit already carries the version.
        version: Version = tuple(map(int, m.groups()))
        older = [v for v in released if v < version]
        previous = f"v{fmt(older[-1])}" if older else ""
        semver = pep440 = fmt(version)
        existing = "true"
    elif environment == "prod":
        version = calendar_version(released, datetime.now(SEOUL))
        if released and version <= released[-1]:
            fail(f"v{fmt(version)} would not be newer than the latest release v{fmt(released[-1])}")
        if os.environ.get("BUMP", "") not in ("", "patch"):
            print(f"::warning::bump {os.environ['BUMP']!r} is ignored: production versions are vYYYY.M.N.")
        previous = f"v{fmt(released[-1])}" if released else ""
        semver = pep440 = fmt(version)
    else:
        stage = re.compile(rf"^v{re.escape(fmt(base))}-stage(\d+)$")
        counters = [int(m.group(1)) for t in tags if (m := stage.match(t))]
        n = max(counters) + 1 if counters else 0
        semver = f"{fmt(base)}-stage{n}"
        pep440 = f"{fmt(base)}+stage{n}"

    tag = f"v{semver}"
    if existing == "false" and tag in tags:
        fail(f"tag {tag} already exists")
    changed = stamp(paths, semver, pep440) if existing == "false" else []
    output(
        version=semver,
        pep440=pep440,
        tag=tag,
        previous_tag=previous,
        existing=existing,
        files=" ".join(map(str, changed)),
    )
    summary(f"### Version `{tag}` ({environment})")
    print(f"{environment}: {tag} (previous release: {previous or 'none'})")


# --- publish ---------------------------------------------------------------------------------


def run(*args: str) -> bool:
    return subprocess.run(args).returncode == 0


def merge_through_pull_request(commit: str, branch: str, tag: str) -> bool:
    """Where the branch only takes pull requests: open one with the version commit and merge it."""
    head = f"release/{tag}"
    if not run("git", "push", "--force", "origin", f"{commit}:refs/heads/{head}"):
        return False
    title = f"Release {tag} [skip ci]"
    body = f"Version files of {tag}, opened by the deploy because {branch} only takes pull requests."
    merged = run("gh", "pr", "create", "--base", branch, "--head", head, "--title", title, "--body", body) and run(
        "gh", "pr", "merge", head, "--squash", "--subject", title, "--body", ""
    )
    # Merged or not, the branch has served; an open pull request closes with it.
    run("git", "push", "origin", "--delete", head)
    return merged


def push_to_default_branch(commit: str, tag: str) -> None:
    """Bring the release commit to the default branch: fast-forward, replay on top if the branch
    moved, and through a pull request if the branch refuses direct pushes."""
    branch = os.environ.get("BRANCH") or "main"
    if run("git", "push", "origin", f"{commit}:refs/heads/{branch}"):
        return
    git("fetch", "--quiet", "origin", branch)
    git("checkout", "--quiet", "--detach", "FETCH_HEAD")
    if subprocess.run(["git", "cherry-pick", commit], capture_output=True, text=True).returncode != 0:
        git("cherry-pick", "--abort", check=False)
        print(f"::warning::The version commit of {tag} conflicts with {branch}. Raise the version files there in a PR.")
        return
    head = git("rev-parse", "HEAD")
    if run("git", "push", "origin", f"{head}:refs/heads/{branch}") or merge_through_pull_request(head, branch, tag):
        return
    print(
        f"::warning::Could not bring the version commit of {tag} to {branch}. The release tag is pushed. "
        f"If {branch} only takes pull requests, the job needs `pull-requests: write` and the organization "
        "must allow GitHub Actions to create pull requests; until then raise the version files in a PR."
    )


def publish() -> None:
    environment = os.environ["ENVIRONMENT"]
    tag = os.environ["TAG"]
    if not tag:
        fail("no tag: run the version action first")
    sha = os.environ["GITHUB_SHA"]
    git("config", "user.name", "github-actions[bot]")
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")

    if os.environ.get("EXISTING") != "true":
        target = sha
        if environment == "prod":
            changed = os.environ.get("CHANGED", "").split()
            if changed:
                git("add", "--", *changed)
                git("commit", "--quiet", "--no-verify", "-m", f"Release {tag} [skip ci]")
                target = git("rev-parse", "HEAD")
        git("tag", "-a", tag, "-m", tag, target)
        git("push", "origin", f"refs/tags/{tag}")
        print(f"pushed {tag} on {target}")
        if environment == "prod" and target != sha:
            push_to_default_branch(target, tag)

    if environment == "prod" and os.environ.get("RELEASE", "true") == "true":
        if subprocess.run(["gh", "release", "view", tag], capture_output=True).returncode == 0:
            print(f"release {tag} already exists")
            return
        args = ["gh", "release", "create", tag, "--verify-tag", "--title", tag, "--generate-notes"]
        if previous := os.environ.get("PREVIOUS_TAG"):
            args += ["--notes-start-tag", previous]
        subprocess.run(args, check=True)


if __name__ == "__main__":
    {"plan": plan, "publish": publish}[sys.argv[1]]()
