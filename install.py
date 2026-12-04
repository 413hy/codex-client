#!/usr/bin/env python3
"""Install the pinned Codex package under the current user's home."""
import argparse
from pathlib import Path
import platform
import shlex
import subprocess
import tempfile

from scripts.release_assets import MANIFEST, VERSION, download, verify


def install(args):
    arch = platform.machine()
    if platform.system() != "Linux" or arch not in MANIFEST["sha256"]:
        raise ValueError(f"Unsupported platform: {platform.system()} {arch}")
    root = args.prefix.expanduser().resolve()
    releases = root / "releases"
    releases.mkdir(mode=0o700, parents=True, exist_ok=True)
    package = releases / f"{VERSION}-{arch}"
    launcher = root / "codex"
    if args.link:
        link = args.link.expanduser().absolute()
        if link.is_symlink() and link.readlink() == launcher:
            pass
        elif link.exists() or link.is_symlink():
            raise FileExistsError(f"Existing entry point: {link}. Install without --link or choose a free path.")

    with tempfile.TemporaryDirectory(dir=releases) as scratch:
        staging = Path(scratch)
        if not package.exists():
            archive = args.archive or download(staging, arch)
            verify(archive, arch)
            unpacked = staging / "package"
            unpacked.mkdir()
            # The archive is byte-for-byte verified against the pinned official release.
            subprocess.run(["tar", "-xzf", str(archive.resolve()), "-C", str(unpacked),
                            "--no-same-owner", "--no-same-permissions"], check=True)
            status = subprocess.check_output([unpacked / "bin/codex", "--version"], text=True)
            if status.strip() != f"codex-cli {VERSION}":
                raise ValueError(f"Unexpected binary version: {status.strip()}")
            unpacked.rename(package)

        binary = package / "bin/codex"
        status = subprocess.check_output([binary, "--version"], text=True).strip()
        if status != f"codex-cli {VERSION}":
            raise ValueError(f"Unexpected installed version: {status}")
        current = staging / "current"
        current.symlink_to(package, target_is_directory=True)
        current.replace(root / "current")

        wrapper = staging / "codex"
        wrapper.write_text(
            '#!/bin/sh\nexec ' + shlex.quote(str(root / "current/bin/codex")) +
            ' -c check_for_update_on_startup=false "$@"\n'
        )
        wrapper.chmod(0o755)
        wrapper.replace(launcher)

    if args.link:
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.is_symlink():
            link.symlink_to(launcher)
    print(f"{status}: {launcher}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prefix", type=Path, default=Path.home() / ".local/share/codex-client")
    parser.add_argument("--archive", type=Path, help="Use a local copy of the verified release archive")
    parser.add_argument("--link", type=Path, help="Create an entry point at an unused path")
    try:
        install(parser.parse_args())
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"{exc}\n")
