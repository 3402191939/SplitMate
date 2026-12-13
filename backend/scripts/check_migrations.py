#!/usr/bin/env python3
"""Guard a merge request against stale branches and migration history changes.

This checks repository history only. The backend-test job runs the SQL against
a fresh PostgreSQL database; review of existing data still needs a human.
"""

import re
import subprocess
import sys

MIGRATION_NAME = re.compile(r"^(\d{4})_.+\.sql$")
MIGRATIONS_PATH = "backend/migrations/"


def git(*args: str) -> bytes:
    return subprocess.check_output(("git", *args), stderr=subprocess.STDOUT)


def migrations_at(revision: str) -> dict[str, str]:
    """Return migration filenames and blob IDs at a Git revision."""
    entries = git("ls-tree", "-r", "-z", revision, "--", MIGRATIONS_PATH)
    result = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        blob_id = metadata.split()[2].decode("ascii")
        filename = path.decode("utf-8").removeprefix(MIGRATIONS_PATH)
        if filename.endswith(".sql"):
            result[filename] = blob_id
    return result


def check(target_branch: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]*", target_branch):
        raise ValueError("Invalid target branch name")

    # Fetch explicitly: the runner's checkout can predate the latest target.
    target_ref = f"refs/remotes/origin/{target_branch}"
    git("fetch", "--no-tags", "origin", f"+refs/heads/{target_branch}:{target_ref}")
    target_sha = git("rev-parse", target_ref).decode().strip()
    if subprocess.call(("git", "merge-base", "--is-ancestor", target_sha, "HEAD")):
        raise ValueError(
            f"This branch does not include the latest {target_branch} ({target_sha[:8]}). "
            "Merge the target branch before requesting integration."
        )

    target = migrations_at(target_sha)
    source = migrations_at("HEAD")
    changed = [name for name, blob_id in target.items() if source.get(name) != blob_id]
    if changed:
        raise ValueError(
            "Existing migrations were changed or removed: " + ", ".join(sorted(changed))
        )

    # The migrator sorts filenames, so a new file must get a fresh number
    # greater than all numbers already present on the target branch.
    target_numbers = {
        int(match.group(1)) for name in target if (match := MIGRATION_NAME.fullmatch(name))
    }
    highest_target = max(target_numbers, default=0)
    new_numbers = set()
    for name in sorted(source.keys() - target.keys()):
        match = MIGRATION_NAME.fullmatch(name)
        if not match:
            raise ValueError(f"New migration has an invalid filename: {name}")
        number = int(match.group(1))
        if number <= highest_target or number in new_numbers:
            raise ValueError(f"New migration has a reused or out-of-order number: {name}")
        new_numbers.add(number)

    print(
        f"Migration check passed against {target_branch} ({target_sha[:8]}): "
        f"{len(target)} existing migration(s) unchanged, {len(new_numbers)} new."
    )


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("Usage: check_migrations.py TARGET_BRANCH")
        check(sys.argv[1])
    except (subprocess.CalledProcessError, ValueError) as exc:
        print(f"migration-check failed: {exc}", file=sys.stderr)
        sys.exit(1)
