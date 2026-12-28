"""Install the private local history adapter, without modifying system Python."""
import hashlib
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

WHEEL_URL = (
    "https://files.pythonhosted.org/packages/fa/a8/"
    "5b41e0da817d64113292ab1f8247140aac61cbf6cfd085d6a0fa77f4984f/"
    "websockets-15.0.1-py3-none-any.whl"
)
WHEEL_SHA256 = "f7a866fbc1e97b5c617ee4116daaa09b722101d4a3c170c787450ba409f9736f"
MARKER = "# codex-client: local-history"


def enabled(launcher, choice):
    if choice is not None:
        return choice
    if launcher.is_file():
        with launcher.open("rb") as stream:
            return MARKER.encode() in stream.read(256)
    return False


def prepare(root, staging):
    if not hasattr(os, "pidfd_open"):
        raise RuntimeError("Local history requires Python 3.9+ and Linux pidfd support")
    os.close(os.pidfd_open(os.getpid()))
    # Test the actual mount operation before changing the installed entry point.
    source = staging / "source"
    target = staging / "target"
    source.mkdir()
    target.mkdir()
    subprocess.run(["/usr/bin/unshare", "--mount", "--propagation", "private",
                    "/usr/bin/mount", "--bind", source, target], check=True)
    wheel = root / "websockets.whl"
    if not wheel.exists() or hashlib.sha256(wheel.read_bytes()).hexdigest() != WHEEL_SHA256:
        incoming = staging / wheel.name
        subprocess.run(["curl", "-fsSL", "--retry", "2", "--connect-timeout", "15",
                        WHEEL_URL, "-o", incoming], check=True)
        if hashlib.sha256(incoming.read_bytes()).hexdigest() != WHEEL_SHA256:
            raise ValueError("websockets wheel SHA-256 mismatch")
        incoming.replace(wheel)
    subprocess.run([sys.executable, "-I", "-c",
                    "import sys; sys.path.insert(0, sys.argv[1]); "
                    "from websockets.asyncio.server import unix_serve; "
                    "from websockets.asyncio.client import unix_connect", wheel], check=True)
    script = staging / "local_history.py"
    shutil.copyfile(Path(__file__).with_name(script.name), script)
    script.replace(root / script.name)
    return ("#!/bin/sh\n" + MARKER + "\nexec " +
            shlex.join([sys.executable, "-I", str(root / script.name)]) + ' "$@"\n')
