"""Download the prebuilt search index, so it does not have to be built.

    python index_file.py          # download
    python index_file.py pack     # make the file for a release
"""

import hashlib
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

INDEX = Path(__file__).parent / "data" / "index"
VERSION = "index-1"
URL = f"https://github.com/jwjp/php-assistant/releases/download/{VERSION}/index.zip"
SHA256 = "ec49db752fc3352f35455af865ed21b2024fb94e6ac4871f03b3042f0f008ca8"
FILES = ("ci4.json", "ci4.f32", "laravel.json", "laravel.f32")
LICENSES = {"ci4": "license.md", "laravel": "license.md"}


def pack() -> None:
    target = INDEX.parent / "index.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(INDEX / name, name)
        for name, page in LICENSES.items():
            archive.write(INDEX.parent / name / page, f"LICENSE-{name}.md")
    print(target, hashlib.sha256(target.read_bytes()).hexdigest())


def unpack(content: bytes) -> None:
    if hashlib.sha256(content).hexdigest() != SHA256:
        raise ValueError("The downloaded index is damaged. Try again.")
    INDEX.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        for name in archive.namelist():
            (INDEX / Path(name).name).write_bytes(archive.read(name))


if __name__ == "__main__":
    if sys.argv[1:] == ["pack"]:
        pack()
    else:
        with urllib.request.urlopen(URL, timeout=60) as response:
            unpack(response.read())
        print("The search index is ready.")
