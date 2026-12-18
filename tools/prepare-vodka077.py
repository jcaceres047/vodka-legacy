"""Vodka Legacy 0.8.9: the 0.8.8 candidate (prepare-vodka075.py) synchronized with Vodka 0.7.7.

sync077.patch is the diff from the 0.8.8 candidate tree to a three-way merge of Vodka 0.7.7
(base Vodka 0.7.6, ours the 0.8.8 candidate). Every step is checked against a pinned tree.
"""
import argparse
import gzip
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
UPSTREAM_077 = "6a4f304a73eb96a7ba3504a956ec93f4d6527614"
UPSTREAM_077_TREE = "24811f3a46392e116c27bb63344d4b9301627035"
BASE_SOURCE_TREE = "afb2758358de1e55bb12284484bfd3d0a811c8c9"
SOURCE_TREE = "201c201aa2c6d69007fb66604d93e26ea8d8b76e"
SYNC077_SHA256 = "42b65eb6ec0085fc491a77934c030b3d77b8fdafdd7ef53030f22fa77392e1aa"
SYNC077_PARTS = 4
RELEASE_VERSION = "0.8.9"
# Modes a copy on Windows does not keep: the 0.8.8 candidate tree's executables.
EXECUTABLES = (
    "linux/build-native.sh", "linux/build.sh", "linux/common.sh",
    "linux/run.sh", "linux/setup.sh", "linux/tests/launcher.sh",
)


def git(repo, *args, capture=False):
    return subprocess.run(
        ["git", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "core.filemode=false",
         "-C", str(repo), *map(str, args)],
        check=True, stdout=subprocess.PIPE if capture else None, text=True, encoding="utf-8",
    ).stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--vodka", type=Path, required=True,
                        help="a Vodka checkout holding 0.7.5, 0.7.6 and 0.7.7 (926b76c, 0f331e0, 6a4f304)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    args = parser.parse_args()
    repo, out, ledger = map(Path.resolve, (args.vodka, args.out, args.ledger))
    if out.exists():
        raise SystemExit(f"destination already exists: {out}")
    if git(repo, "rev-parse", f"{UPSTREAM_077}^{{tree}}", capture=True).strip() != UPSTREAM_077_TREE:
        raise SystemExit("pinned upstream 0.7.7 tree mismatch")
    packed = b"".join((HERE / "vodka075_candidate" / f"sync077.patch.gz.{i:02d}").read_bytes()
                      for i in range(SYNC077_PARTS))
    if hashlib.sha256(packed).hexdigest() != SYNC077_SHA256:
        raise SystemExit("0.7.7 sync patch digest mismatch")
    with tempfile.TemporaryDirectory(prefix="vodka077-") as directory:
        directory = Path(directory)
        base, base_ledger = directory / "base", directory / "candidate076.json"
        subprocess.run([sys.executable, str(HERE / "prepare-vodka075.py"), "--vodka", str(repo),
                        "--out", str(base), "--ledger", str(base_ledger)], check=True)
        stage = directory / "stage"
        shutil.copytree(base, stage)
        git(stage, "init", "-q")
        # Exactly the 0.8.8 candidate's tracked files, including ones its .gitignore matches.
        tracked = directory / "tracked.txt"
        names088 = json.loads(base_ledger.read_text(encoding="utf-8"))["source_files_sha256"]
        tracked.write_text("".join(f"{n}\0" for n in names088), encoding="utf-8")
        git(stage, "add", "-f", "--pathspec-from-file", tracked, "--pathspec-file-nul")
        git(stage, "update-index", "--chmod=+x", "--", *EXECUTABLES)
        tree = git(stage, "write-tree", capture=True).strip()
        if tree != BASE_SOURCE_TREE:
            raise RuntimeError(f"0.8.8 candidate tree differs: {tree}, expected {BASE_SOURCE_TREE}")
        patch = directory / "sync077.patch"
        patch.write_bytes(gzip.decompress(packed))
        # --index applies the patch's file modes (upstream's executable scripts) as well.
        git(stage, "apply", "--index", "--check", patch)
        git(stage, "apply", "--index", patch)
        tree = git(stage, "write-tree", capture=True).strip()
        if tree != SOURCE_TREE:
            raise RuntimeError(f"0.7.7 sync tree differs: {tree}, expected {SOURCE_TREE}")
        names = [n for n in git(stage, "ls-files", "-z", capture=True).split("\0") if n]
        files = {n: hashlib.sha256((stage / n).read_bytes()).hexdigest() for n in names}
        shutil.copytree(stage, out, ignore=shutil.ignore_patterns(".git"))
        data = json.loads(base_ledger.read_text(encoding="utf-8"))
        data.update(
            vodka_commit=UPSTREAM_077, vodka_release_commit=UPSTREAM_077, upstream_tree=UPSTREAM_077_TREE,
            candidate088_source_tree=BASE_SOURCE_TREE, sync077_patch_sha256=SYNC077_SHA256,
            source_tree=tree, source_files_sha256=files, release_version=RELEASE_VERSION,
            candidate=True, production_ready=False,
        )
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print(f"Vodka 0.7.7 Legacy sync candidate: {tree} ({len(names)} tracked source files)")


if __name__ == "__main__":
    main()
