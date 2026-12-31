"""Download the framework documentation (MIT licensed) at a pinned version."""

import shutil
import subprocess
import tempfile
from pathlib import Path

DATA = Path(__file__).parent / "data"

# name: (repository, commit, folder inside the repository)
SOURCES = {
    "ci4": (  # v4.7.7
        "https://github.com/codeigniter4/CodeIgniter4.git",
        "3077a9679cfc4505caaf16cd81e15b2b6edacd0e",
        "docs",
    ),
    "laravel": (  # 13.x, 2026-12-31
        "https://github.com/laravel/docs.git",
        "ccf2a05e194315074f191b9a1257d6ed3d4710b8",
        ".",
    ),
}


def fetch(name: str) -> int:
    url, commit, folder = SOURCES[name]
    target = DATA / name
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        def git(*args: str) -> None:
            subprocess.run(["git", "-C", tmp, *args], check=True)

        git("init", "-q")
        git("fetch", "-q", "--depth", "1", url, commit)
        git("-c", "advice.detachedHead=false", "checkout", "-q", "FETCH_HEAD")
        source = Path(tmp) / folder
        shutil.rmtree(target, ignore_errors=True)
        files = [p for p in source.rglob("*.md") if ".git" not in p.parts]
        for path in files:
            copy = target / path.relative_to(source)
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, copy)
    return len(files)


if __name__ == "__main__":
    for source_name in SOURCES:
        print(f"{source_name}: {fetch(source_name)} files")
