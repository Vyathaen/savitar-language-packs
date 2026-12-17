#!/usr/bin/env python3
"""Refuse a pack whose bytes no longer match packs/manifest.json.

The player hashes the file it downloads against `packs/manifest.json` and
**discards a pack whose hash does not match**, so an edit to a pack that arrives
without a regenerated manifest does not merely go stale: it takes that language
off the download button, reporting a mismatch, until it is fixed.

What is checked is the same in every mode - the manifest, against the exact bytes
of every pack, in both directions, plus the `id` in each pack matching its file
name and `.gitattributes` still carrying `*.json -text`:

    python check-manifest.py                 # the tree this file sits in
    python check-manifest.py --tree DIR      # a tree extracted elsewhere
    python check-manifest.py --commit SHA    # a commit's own tree, from git objects
    python check-manifest.py --range A..B    # every commit in A..B, each on its own

The range mode is what CI runs, and it exists because checking only the tip
answers the wrong question: a clean tip pushed on top of a broken commit leaves
that commit in history, where a bisect or a `git checkout` of it gets a
repository whose packs cannot be verified. The pre-push hook checks the commits a
push delivers for the same reason; this is the same rule on the server side.

No commit is downloaded or extracted: entries are read straight out of the object
database, so a check of twenty commits costs the same as one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ZERO = "0" * 40


def report(problems: list[str], label: str) -> None:
    """One FAIL line naming the tree, then each problem indented under it."""
    if not problems:
        return
    print(f"FAIL {label}", file=sys.stderr)
    for problem in problems:
        print(f"     {problem}", file=sys.stderr)


def verify(packs: dict[str, bytes], attributes: str | None) -> list[str]:
    """Problems with one tree. `packs` maps "packs/<id>.json" to its exact bytes."""
    problems: list[str] = []

    # The hash is over the file's exact bytes, so a checkout that rewrites line
    # endings produces a different file from the one that was hashed.
    if attributes is None or "*.json -text" not in attributes:
        problems.append(".gitattributes must contain '*.json -text' - without "
                        "it git rewrites line endings and every hash here describes a "
                        "file nobody downloads")

    manifest = packs.get("packs/manifest.json")
    if manifest is None:
        problems.append("packs/manifest.json is missing - the player cannot "
                        "verify a single pack without it")
        published: dict[str, str] = {}
    else:
        try:
            document = json.loads(manifest.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            problems.append(f"packs/manifest.json is not JSON ({error})")
            document = {}
        published = document.get("packs", document) if isinstance(document, dict) else {}
        if not isinstance(published, dict) or not published:
            problems.append("packs/manifest.json has no 'packs' object")
            published = {}

    actual: dict[str, str] = {}
    for path, raw in sorted(packs.items()):
        if path == "packs/manifest.json":
            continue
        name = path.rsplit("/", 1)[-1]
        try:
            pack = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            problems.append(f"{name}: not readable JSON ({error})")
            continue
        if pack.get("id") != Path(name).stem:
            problems.append(f"{name}: id is '{pack.get('id')}', so the player "
                            f"would ask for {pack.get('id')}.json and never see this hash")
            continue
        if not pack.get("strings"):
            continue
        actual[Path(name).stem] = hashlib.sha256(raw).hexdigest()

    for pack_id, digest in sorted(actual.items()):
        if pack_id not in published:
            problems.append(f"{pack_id}: pack exists but is not in the manifest")
        elif str(published[pack_id]).lower() != digest:
            problems.append(f"{pack_id}: manifest says {published[pack_id]}, "
                            f"pack hashes to {digest}")

    for pack_id in sorted(published):
        if pack_id not in actual:
            problems.append(f"{pack_id}: listed in the manifest but there is no "
                            f"such pack")

    return problems


def read_tree_from_disk(root: Path) -> tuple[dict[str, bytes], str | None]:
    packs: dict[str, bytes] = {}
    folder = root / "packs"
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            packs[f"packs/{path.name}"] = path.read_bytes()
    attributes = root / ".gitattributes"
    return packs, (attributes.read_text(encoding="utf-8") if attributes.is_file() else None)


def git(*args: str) -> bytes:
    result = subprocess.run(["git", *args], capture_output=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip() or "git failed")
    return result.stdout


def read_tree_from_commit(sha: str) -> tuple[dict[str, bytes], str | None]:
    """The commit's own tree, straight from the object database."""
    packs: dict[str, bytes] = {}
    attributes: str | None = None

    for entry in git("ls-tree", "-r", "-z", sha).split(b"\0"):
        if not entry:
            continue
        meta, _, path = entry.partition(b"\t")
        _, _, object_id = meta.split(b" ")
        name = path.decode("utf-8", "replace")
        if name == ".gitattributes":
            attributes = git("cat-file", "blob", object_id.decode()).decode("utf-8", "replace")
        elif name.startswith("packs/") and name.endswith(".json"):
            packs[name] = git("cat-file", "blob", object_id.decode())

    return packs, attributes


def check_commit(sha: str) -> list[str]:
    packs, attributes = read_tree_from_commit(sha)
    # A commit before the packs existed has nothing to verify.
    if "packs/manifest.json" not in packs and not any(p != "packs/manifest.json" for p in packs):
        return []
    return verify(packs, attributes)


def new_branch_base(tip: str) -> str | None:
    """The commit a new branch starts from: its merge base with the default branch."""
    for ref in ("origin/main", "main", "origin/HEAD"):
        try:
            return git("merge-base", tip, ref).decode().strip() or None
        except RuntimeError:
            continue
    return None


def commits_in_range(spec: str) -> list[tuple[str, str]]:
    if ".." in spec:
        before, after = spec.split("..", 1)
        # A new branch reports an all-zero "before"; check the commits it adds
        # since the default branch, not the whole history before the manifest.
        if not before or before == ZERO:
            base = new_branch_base(after)
            if base is not None:
                revs = git("rev-list", f"{base}..{after}").decode().split()
            else:
                revs = git("rev-list", "-n", "1", after).decode().split()
        else:
            revs = git("rev-list", f"{before}..{after}").decode().split()
    else:
        revs = git("rev-list", spec).decode().split()

    return [(rev, describe(rev)) for rev in revs]


def describe(rev: str) -> str:
    """`<short hash> <subject>` - the label a failing tree is reported under."""
    try:
        return git("log", "-1", "--format=%h %s", rev).decode("utf-8", "replace").strip()
    except RuntimeError:
        return rev


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tree", default=None,
                        help="root of the tree to check (default: this file's folder)")
    parser.add_argument("--commit", default=None, metavar="SHA",
                        help="check one commit's tree, read from git objects")
    parser.add_argument("--range", default=None, metavar="A..B",
                        help="check every commit in A..B (B alone means its history)")
    args = parser.parse_args()

    worst: list[str] = []

    if args.range:
        try:
            targets = commits_in_range(args.range)
        except RuntimeError as error:
            print(f"FAIL could not resolve {args.range}: {error}", file=sys.stderr)
            return 1
        if not targets:
            print(f"no commits in {args.range}")
            return 0
        print(f"checking {len(targets)} commit(s) in {args.range}")
        for sha, subject in targets:
            problems = check_commit(sha)
            if problems:
                report(problems, subject)
                worst.extend(problems)
            else:
                print(f"  ok   {subject}")
    elif args.commit:
        problems = check_commit(args.commit)
        label = describe(args.commit)
        if problems:
            report(problems, label)
            worst.extend(problems)
        else:
            print(f"ok: {label} matches its manifest")
    else:
        root = Path(args.tree).resolve() if args.tree else Path(__file__).resolve().parent
        if not (root / "packs").is_dir():
            print(f"FAIL no packs/ folder in {root}", file=sys.stderr)
            return 1
        packs, attributes = read_tree_from_disk(root)
        problems = verify(packs, attributes)
        if problems:
            report(problems, str(root))
            worst.extend(problems)
        else:
            print(f"ok: {len(packs) - 1} packs match packs/manifest.json")

    if worst:
        print(file=sys.stderr)
        print("Regenerate the manifest in the player repository and commit it with the packs:",
              file=sys.stderr)
        print("  uv run python bench/pack-languages.py --packs <repo>/packs "
              "--out <repo>/packs/manifest.json", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
