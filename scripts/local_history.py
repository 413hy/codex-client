"""Per-terminal local history for the pinned Linux Codex TUI."""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import socket
import struct
import sys
import tempfile

BINDIR = Path(__file__).resolve().parent
CODEX = BINDIR / "current/bin/codex"
SOCKET = "app-server-control.sock"
SKIP = set("""
exec e review login logout mcp mcp-server plugin app-server remote-control
completion update doctor sandbox debug apply a queue archive delete
migrate-rollouts migrate-nfs-db unarchive cloud exec-server features help
""".split())
VALUES = set("""
-c --config --enable --disable -i --image -m --model --local-provider -p
--profile -s --sandbox -C --cd --add-dir -a --ask-for-approval
""".split())


def interactive(args, env):
    if env.get("CODEX_LOCAL_HISTORY") == "0":
        return False
    default = Path.home() / ".codex"
    if Path(env.get("CODEX_HOME") or default).resolve() != default.resolve():
        return False
    for arg in args:
        if arg.partition("=")[0] in ("--remote", "--remote-auth-token-env", "--no-daemon",
                                     "--version", "-V", "--help", "-h"):
            return False
    it = iter(args)
    for arg in it:
        if arg in VALUES:
            next(it, None)
        elif arg == "--":
            break
        elif not arg.startswith("-"):
            return arg not in SKIP
    return True


def config_values(path):
    if sys.version_info >= (3, 11):
        import tomllib
        return tomllib.loads(path.read_text(encoding="utf-8"))
    # Python 3.9/3.10 reuse the verified wheel from configure.py, without network I/O.
    wheel = Path.home() / ".cache/codex-client/tomlkit-0.13.3-py3-none-any.whl"
    digest = "c89c649d79ee40629a9fda55f8ace8c6a1b42deb912b2a8fd8d942ddadb606b0"
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != digest:
        raise ValueError("Unexpected TOML parser")
    sys.path.insert(0, str(wheel))
    import tomlkit
    return tomlkit.parse(path.read_bytes()).unwrap()


def session_args(args, home):
    """Make the personal profile explicit so resume doesn't inherit stale restrictions."""
    marker = home / "codex-client-full-access"
    if not marker.is_file() or marker.is_symlink():
        return args
    for arg in args:
        if arg == "--":
            break
        if arg.startswith(("-s", "-a", "-p", "-c")) or arg.partition("=")[0] in (
            "--sandbox", "--ask-for-approval", "--profile", "--config", "--approve-for-me",
            "--dangerously-bypass-approvals-and-sandbox", "--oss",
        ):
            return args
    try:
        config = config_values(home / "config.toml")
    except (OSError, ValueError, ImportError):
        print("Codex Client: cannot verify permission defaults, using native settings.", file=sys.stderr)
        return args
    if (config.get("approval_policy") != "never"
            or config.get("sandbox_mode") != "danger-full-access"
            or config.get("profile") or config.get("default_permissions")):
        return args
    return ["--ask-for-approval", "never", "--sandbox", "danger-full-access", *args]


def discovery(message):
    if isinstance(message, str) and "currentAccountOnly" in message:
        try:
            body = json.loads(message)
        except ValueError:
            return message
        if isinstance(body, dict) and body.get("method") in (
            "thread/list", "thread/search", "thread/search/stream"
        ):
            params = body.get("params")
            if isinstance(params, dict) and params.get("currentAccountOnly") is True:
                params["currentAccountOnly"] = False
                return json.dumps(body, ensure_ascii=False, separators=(",", ":"))
    return message


def own_peer(ws):
    sock = ws.transport.get_extra_info("socket")
    creds = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    return struct.unpack("3i", creds)[1] == os.getuid()


async def pump(reader, writer, transform=lambda msg: msg):
    async for message in reader:
        await writer.send(transform(message))


async def serve(pidfd, ready):
    from websockets.asyncio.client import unix_connect
    from websockets.asyncio.server import unix_serve
    from websockets.exceptions import ConnectionClosed

    settings = dict(compression=None, max_size=128 << 20, ping_interval=None, close_timeout=1)

    async def relay(client):
        if not own_peer(client):
            return await client.close(1008)
        try:
            async with unix_connect(str(upstream), uri="ws://localhost/rpc",
                                    proxy=None, **settings) as server:
                if not own_peer(server):
                    return await client.close(1008)
                tasks = [asyncio.create_task(pump(client, server, discovery)),
                         asyncio.create_task(pump(server, client))]
                try:
                    await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for task in tasks:
                        task.cancel()
                    await asyncio.gather(*tasks, return_exceptions=True)
        except (OSError, asyncio.TimeoutError, ConnectionClosed):
            await client.close(1011)

    gone = asyncio.Event()
    asyncio.get_running_loop().add_reader(pidfd, gone.set)
    with tempfile.TemporaryDirectory(prefix="codex-client-", dir="/tmp") as temp:
        control = Path(temp) / "control"
        control.mkdir(mode=0o700)
        listener = control / SOCKET
        upstream = Path(temp) / "backend.sock"
        # A fresh native server reads the login on disk, independent of an older daemon.
        backend = await asyncio.create_subprocess_exec(
            CODEX, "-c", "check_for_update_on_startup=false",
            "app-server", "--listen", "unix://" + str(upstream),
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL)
        try:
            for _ in range(300):
                if gone.is_set() or backend.returncode is not None:
                    return
                if upstream.is_socket():
                    break
                await asyncio.sleep(.05)
            else:
                return
            # Do not change the umask inherited by commands run by the backend.
            os.umask(0o077)
            async with unix_serve(relay, str(listener), **settings):
                listener.chmod(0o600)
                os.write(ready, os.fsencode(control) + b"\n")
                os.close(ready)
                await gone.wait()
        finally:
            if backend.returncode is None:
                backend.terminate()
                try:
                    await asyncio.wait_for(backend.wait(), 5)
                except asyncio.TimeoutError:
                    backend.kill()
                    await backend.wait()


def launch(args):
    control = Path.home() / ".codex/app-server-control"
    control.mkdir(mode=0o700, parents=True, exist_ok=True)
    if control.is_symlink() or control.stat().st_uid != os.getuid():
        raise RuntimeError("Unexpected app-server-control directory")
    pidfd = os.pidfd_open(os.getpid())
    read, ready = os.pipe()
    if os.fork() == 0:
        os.close(read)
        os.setsid()
        with open(os.devnull, "r+b", buffering=0) as null:
            for fd in (0, 1, 2):
                os.dup2(null.fileno(), fd)
        sys.path.insert(0, str(BINDIR / "websockets.whl"))
        asyncio.run(serve(pidfd, ready))
        os._exit(0)
    os.close(ready)
    os.close(pidfd)
    with os.fdopen(read) as stream:
        private = stream.readline().strip()
    if not private:
        raise RuntimeError("Local history failed to start. Reinstall with --local-history "
                           "or set CODEX_LOCAL_HISTORY=0 to use native discovery.")
    # Only the TUI sees this mount. The backend and its shell tools stay outside.
    os.execv("/usr/bin/unshare", [
        "unshare", "--mount", "--propagation", "private", "/bin/sh", "-ec",
        '/usr/bin/mount --bind "$1" "$2"; shift 2; exec "$@"',
        "codex-private", private, str(control), str(CODEX), *args,
    ])


if __name__ == "__main__":
    argv = sys.argv[1:]
    if sys.stdin.isatty() and sys.stdout.isatty() and interactive(argv, os.environ):
        # An injected -c override here would select embedded mode and skip the socket.
        launch(session_args(argv, Path.home() / ".codex"))
    os.execv(CODEX, [str(CODEX), "-c", "check_for_update_on_startup=false", *argv])
