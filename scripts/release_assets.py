#!/usr/bin/env python3
"""Download and verify upstream standalone Linux packages."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / "release.json").read_text())
VERSION = MANIFEST["version"]
UPSTREAM = f"https://github.com/openai/codex/releases/download/{MANIFEST['upstream_tag']}"
MIRROR = f"https://github.com/413hy/codex-client/releases/download/v{VERSION}"


def asset_name(arch):
    return f"codex-package-{arch}-unknown-linux-musl.tar.gz"


def verify(path, arch):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != MANIFEST["sha256"][arch]:
        raise ValueError(f"SHA-256 mismatch: {path}")


def download(directory, arch, *, upstream_only=False):
    filename = asset_name(arch)
    target = directory / filename
    if target.exists():
        verify(target, arch)
        return target
    sources = [UPSTREAM] if upstream_only else [MIRROR, UPSTREAM]
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        staged = Path(scratch) / filename
        for source in sources:
            result = subprocess.run(
                ["curl", "--fail", "--silent", "--show-error", "--location",
                 "--retry", "2", "--connect-timeout", "15",
                 f"{source}/{filename}", "-o", str(staged)], check=False
            )
            if result.returncode == 0:
                verify(staged, arch)
                staged.replace(target)
                return target
    raise RuntimeError(f"Could not download {filename}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    for architecture, digest in MANIFEST["sha256"].items():
        download(args.directory, architecture, upstream_only=True)
    checksums = "".join(f"{digest}  {asset_name(arch)}\n"
                        for arch, digest in MANIFEST["sha256"].items())
    (args.directory / "SHA256SUMS").write_text(checksums)
