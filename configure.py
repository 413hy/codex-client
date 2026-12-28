#!/usr/bin/env python3
"""Merge the personal VPS profile into the default Codex home, preserving unrelated settings."""
import argparse
from collections.abc import Mapping
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

RESUME = "codex-client-full-access"
PROFILE = Path(__file__).resolve().with_name("personal-vps.toml")
URL = ("https://files.pythonhosted.org/packages/bd/75/"
       "8539d011f6be8e29f339c42e633aae3cb73bffa95dd0f9adec09b9c58e85/"
       "tomlkit-0.13.3-py3-none-any.whl")
DIGEST = "c89c649d79ee40629a9fda55f8ace8c6a1b42deb912b2a8fd8d942ddadb606b0"


def parser_module():
    # Use a verified, pure Python wheel without installing packages into system Python.
    cache = Path.home() / ".cache/codex-client"
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    wheel = cache / URL.split("/")[-1]
    if not wheel.is_file() or hashlib.sha256(wheel.read_bytes()).hexdigest() != DIGEST:
        with tempfile.TemporaryDirectory(dir=cache) as scratch:
            temp = Path(scratch) / wheel.name
            subprocess.run(["curl", "-fsSL", "--retry", "2", "--connect-timeout", "15",
                            URL, "-o", temp], check=True)
            if hashlib.sha256(temp.read_bytes()).hexdigest() != DIGEST:
                raise ValueError("Invalid tomlkit wheel checksum")
            temp.replace(wheel)
    sys.path.insert(0, str(wheel))
    import tomlkit
    return tomlkit


def merge(toml, original, full_access):
    doc = toml.parse(original)
    expected = doc.unwrap()
    values = toml.parse(PROFILE.read_bytes()).unwrap()
    if not full_access:
        for key in ("approval_policy", "sandbox_mode"):
            values.pop(key)
    changes = []

    def update(table, result, profile, prefix=""):
        for key, value in profile.items():
            if isinstance(value, dict):
                if key not in table:
                    table[key] = toml.table()
                if not isinstance(table[key], Mapping):
                    raise ValueError(f"Expected a TOML table for {prefix}{key}")
                update(table[key], result.setdefault(key, {}), value, prefix + key + ".")
            elif type(result.get(key)) is not type(value) or result[key] != value:
                changes.append(prefix + key)
                result[key] = value
                table[key] = value

    update(doc, expected, values)
    content = toml.dumps(doc).encode()
    if toml.parse(content).unwrap() != expected:
        raise ValueError("Configuration did not round-trip, refusing to write")
    return content, changes


def configure(home, toml, full_access, apply):
    path = home / "config.toml"
    if path.is_symlink():
        raise ValueError("Resolve the config.toml symlink before merging this profile")
    original = path.read_bytes() if path.exists() else None
    content, changes = merge(toml, original or b"", full_access)
    config_changed = bool(changes)
    marker = home / RESUME
    if marker.is_symlink() or (marker.exists() and not marker.is_file()):
        raise ValueError("Unexpected Codex Client permission marker")
    if full_access and not marker.exists():
        changes.append("full access on resume")
    if not changes:
        print("Profile matches:", path)
        return 0
    print("Settings to merge:", ", ".join(changes))
    if not apply:
        return 1
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    backups = home / "backups"
    backups.mkdir(mode=0o700, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix="personal-vps-", dir=backups))
    if marker.exists():
        (backup / RESUME).write_bytes(marker.read_bytes())
    if original is not None:
        (backup / "config.toml").write_bytes(original)
    else:
        (backup / "originally-absent").touch()
    with tempfile.TemporaryDirectory(dir=home) as staging:
        tmp = Path(staging) / path.name
        tmp.write_bytes(content)
        tmp.chmod(0o600)
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise RuntimeError("Configuration changed during merge. Rerun against the new file.")
        if config_changed:
            tmp.replace(path)
        if full_access and not marker.exists():
            marker.touch(mode=0o600, exist_ok=False)
    print("Configuration backup:", backup)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Report mismatched keys without writing config")
    mode.add_argument("--apply", action="store_true", help="Back up and atomically merge config")
    parser.add_argument("--full-access", action="store_true",
                        help="Use full access for new and resumed interactive sessions")
    args = parser.parse_args()
    home = Path.home() / ".codex"
    if Path(os.getenv("CODEX_HOME") or home).resolve() != home.resolve():
        parser.error("Local history requires the default ~/.codex. Inspect CODEX_HOME first.")
    try:
        toml = parser_module()
        return configure(home, toml, args.full_access, args.apply)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"{exc}\n")
    except Exception as exc:
        # A parser exception could include values from the user's file.
        parser.exit(2, f"Cannot merge configuration ({type(exc).__name__})\n")


if __name__ == "__main__":
    sys.exit(main())
