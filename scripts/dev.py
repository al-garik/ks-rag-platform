#!/usr/bin/env python3
"""Manage the fixed-port development preview and its isolated test slot."""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import ipaddress
import json
import os
import re
import secrets
import shlex
import signal
import socket
import stat
import subprocess
import sys
import time
import tempfile
import uuid
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / ".runtime"
LEDGER = RUNTIME / "ownership.json"
DEV_PROJECT = "ks-rag-dev"
TEST_PROJECT = "ks-rag-test"
PORTS = {"frontend": 5173, "backend": 8080, "test_frontend": 5174, "test_backend": 8081}
LOCK_PATH = RUNTIME / "lifecycle.lock"


class LifecycleError(RuntimeError):
    pass


def run(args: list[str], *, check: bool = True, capture: bool = False, **kwargs: Any) -> subprocess.CompletedProcess[str]:
    if args[:2] == ["docker", "compose"] and "env" not in kwargs:
        # Compose otherwise gives inherited credentials precedence over the per-project file.
        kwargs["env"] = {
            key: value for key, value in os.environ.items()
            if not key.startswith(("POSTGRES_", "CLICKHOUSE_")) and key != "ARCADEDB_ROOT_PASSWORD"
        }
        # Go may use an inherited logical PWD even when subprocess cwd is physical.
        kwargs["env"]["PWD"] = str(ROOT)
    return subprocess.run(
        args,
        cwd=ROOT,
        check=check,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.STDOUT if capture else None,
        **kwargs,
    )


@contextlib.contextmanager
def lifecycle_lock():
    RUNTIME.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(RUNTIME, 0o700)
    with LOCK_PATH.open("a", encoding="utf-8") as lock_file:
        try:
            fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise LifecycleError("another lifecycle command is active; retry after it finishes") from exc
        yield lock_file.fileno()


def read_ledger() -> dict[str, Any]:
    if not LEDGER.exists():
        return {"version": 1, "checkout": str(ROOT), "processes": {}, "projects": {}}
    try:
        data = json.loads(LEDGER.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise LifecycleError(f"runtime ownership ledger is unreadable: {LEDGER}") from exc
    if data.get("checkout") != str(ROOT):
        raise LifecycleError(f"runtime ledger belongs to a different checkout: {data.get('checkout')}")
    if data.get("version") != 1:
        raise LifecycleError("unsupported runtime ownership ledger version")
    return data


def write_ledger(data: dict[str, Any]) -> None:
    RUNTIME.mkdir(mode=0o700, parents=True, exist_ok=True)
    temp = LEDGER.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.chmod(temp, 0o600)
    temp.replace(LEDGER)


def proc_identity(pid: int) -> dict[str, Any] | None:
    proc = Path("/proc") / str(pid)
    try:
        raw_stat = (proc / "stat").read_text(encoding="utf-8")
        end_comm = raw_stat.rfind(")")
        fields = raw_stat[end_comm + 2 :].split()
        return {
            "pid": pid,
            "pgid": int(fields[2]),
            "start_ticks": int(fields[19]),
            "cwd": str((proc / "cwd").resolve()),
            "command": (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip(),
        }
    except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError):
        return None


def identity_matches(record: dict[str, Any]) -> bool:
    current = proc_identity(int(record["pid"]))
    if current is None:
        return False
    return all(current.get(key) == record.get(key) for key in ("pid", "pgid", "start_ticks", "cwd", "command"))


def reconcile_process_identity(record: dict[str, Any]) -> bool:
    current = proc_identity(int(record["pid"]))
    if current is None or record.get("checkout") != str(ROOT):
        return False
    stable_fields = ("pid", "pgid", "start_ticks")
    if not all(current.get(key) == record.get(key) for key in stable_fields):
        return False
    if int(current["pgid"]) != int(record["pid"]) or not Path(current["cwd"]).is_relative_to(ROOT):
        return False
    name = record.get("name", "")
    command = current["command"]
    if name in ("backend", "test_backend"):
        expected_command = "uvicorn" in command and "app.main:app" in command
    elif name in ("frontend", "test_frontend"):
        expected_command = "npm" in command or "vite" in command
    else:
        expected_command = False
    if not expected_command:
        return False
    record.update(current)
    return True


def owned_group_members(pgid: int, *, verify_checkout: bool = True) -> list[int] | None:
    """Return members only when the session and every member remain in this checkout."""
    members = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            raw_stat = (entry / "stat").read_text(encoding="utf-8")
            fields = raw_stat[raw_stat.rfind(")") + 2 :].split()
            process_group, session_id = int(fields[2]), int(fields[3])
            if process_group != pgid or session_id != pgid or fields[0] in {"Z", "X"}:
                continue
            if not verify_checkout:
                members.append(int(entry.name))
                continue
            try:
                cwd = (entry / "cwd").resolve(strict=True)
            except (FileNotFoundError, ProcessLookupError):
                # The process can exit after the first stat read, before cwd is read.
                latest = (entry / "stat").read_text(encoding="utf-8")
                if latest[latest.rfind(")") + 2] in {"Z", "X"}:
                    continue
                return None
            except PermissionError:
                return None
            if not cwd.is_relative_to(ROOT):
                return None
            members.append(int(entry.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError):
            continue
    return members


def session_quiescent(session: int) -> bool:
    """Prove no live member of this session or its main process group remains."""
    try:
        for entry in Path("/proc").iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                info = (entry / "stat").read_bytes()
            except (FileNotFoundError, ProcessLookupError):
                continue  # Exited between directory enumeration and stat.
            end = info.rfind(b")")
            if end < 0:
                return False
            fields = info[end + 2:].split()
            if (int(fields[2]) == session or int(fields[3]) == session) and fields[0] not in {b"Z", b"X"}:
                return False
    except (OSError, ValueError, IndexError):
        return False
    return True


def require_recorded_process(record: dict[str, Any]) -> None:
    if not identity_matches(record) and not reconcile_process_identity(record):
        raise LifecycleError(
            f"refusing to signal PID {record.get('pid')}: live process identity no longer matches the ownership ledger"
        )
    if record.get("checkout") != str(ROOT):
        raise LifecycleError(f"refusing to signal PID {record.get('pid')}: checkout identity mismatch")
    if int(record["pgid"]) != int(record["pid"]):
        raise LifecycleError(f"refusing to signal PID {record.get('pid')}: process group identity mismatch")


def check_port(port: int, host: str) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((host, port))
        except OSError as exc:
            details = run(["ss", "-H", "-ltnp", f"sport = :{port}"], check=False, capture=True).stdout.strip()
            suffix = f"\nListener: {details}" if details else "\nListener ownership was not available from ss."
            raise LifecycleError(f"fixed port {port} on {host} is unavailable; no fallback port will be used.{suffix}") from exc
        listeners = run(["ss", "-H", "-ltn", f"sport = :{port}"], check=False, capture=True).stdout.strip()
        if listeners:
            raise LifecycleError(f"fixed port {port} on {host} is unavailable; no fallback port will be used.\nListener: {listeners}")


def frontend_host() -> str:
    scope = os.environ.get("KS_RAG_PREVIEW_SCOPE", "trusted-lan")
    if scope == "local":
        return "127.0.0.1"
    if scope == "trusted-lan":
        return "0.0.0.0"
    raise LifecycleError("KS_RAG_PREVIEW_SCOPE must be local or trusted-lan")


def check_ports(names: list[str]) -> None:
    for name in names:
        host = frontend_host() if name in ("frontend", "test_frontend") else "127.0.0.1"
        check_port(PORTS[name], host)


def compose(project: str, *extra: str) -> list[str]:
    args = ["docker", "compose", "--env-file", str(RUNTIME / f"{project}-db.env")]
    args += ["-p", project, "-f", "compose.yaml"]
    if project == TEST_PROJECT:
        args += ["-f", "compose.test.yaml"]
    args.extend(extra)
    return args


def container_labels(row: dict[str, Any]) -> dict[str, str]:
    raw = row.get("Labels", "")
    if isinstance(raw, dict):
        return {str(key): str(value) for key, value in raw.items()}
    labels = {}
    for pair in str(raw).split(","):
        key, separator, value = pair.partition("=")
        if separator:
            labels[key] = value
    return labels


def compose_snapshot(project: str) -> list[dict[str, Any]]:
    result = run(
        [
            "docker", "ps", "--all", "--no-trunc", "--filter", f"label=com.docker.compose.project={project}",
            "--format", "json",
        ],
        check=False,
        capture=True,
    )
    if result.returncode:
        raise LifecycleError(f"cannot inspect Compose project {project}; Docker CLI returned {result.returncode}")
    rows = []
    for line in result.stdout.splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise LifecycleError(f"Docker returned malformed container status for {project}") from exc
    if rows:
        inspected = run(
            ["docker", "inspect", "--format", "{{json .Id}} {{json .Config.Labels}}",
             *(str(row["ID"]) for row in rows)],
            check=False,
            capture=True,
        )
        if inspected.returncode:
            raise LifecycleError(f"cannot inspect Compose labels for project {project}")
        try:
            labels_by_id = {
                json.loads(container_id): json.loads(labels)
                for container_id, labels in (line.split(" ", 1) for line in inspected.stdout.splitlines())
            }
        except (ValueError, TypeError) as exc:
            raise LifecycleError(f"Docker returned malformed Compose labels for {project}") from exc
        for row in rows:
            if row["ID"] not in labels_by_id:
                raise LifecycleError(f"Docker inspect omitted container {row['ID']} for {project}")
            row["Labels"] = labels_by_id[row["ID"]]
    return rows


def validate_project_ownership(project: str, rows: list[dict[str, Any]]) -> None:
    names = ("compose.yaml", "compose.test.yaml") if project == TEST_PROJECT else ("compose.yaml",)
    expected_files = ",".join(str(ROOT / name) for name in names)
    for row in rows:
        labels = container_labels(row)
        # Labels must record the physical checkout at creation. Resolving a
        # historical alias now would let a retargeted link transfer ownership.
        if (
            labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.project.working_dir") != str(ROOT)
            or labels.get("com.docker.compose.project.config_files") != expected_files
        ):
            raise LifecycleError(
                f"refusing to manage container {row.get('Names', row.get('ID', 'unknown'))}: "
                "Compose project labels do not prove ownership by this checkout"
            )


def verify_postgres_volume(project: str) -> None:
    result = run([
        "docker", "volume", "inspect", "--format", "{{.Driver}} {{.Scope}} {{json .Options}} {{json .Labels}}",
        f"{project}-pgdata",
    ], capture=True, check=False)
    try:
        driver, scope, options, labels = result.stdout.strip().split(" ", 3)
        labels = json.loads(labels)
        if (
            result.returncode or (driver, scope) != ("local", "local") or json.loads(options)
            or labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.volume") != "pgdata"
        ):
            raise ValueError
    except (ValueError, AttributeError):
        raise LifecycleError(f"could not verify PostgreSQL volume ownership and storage for {project}") from None


def managed_postgres(project: str) -> tuple[str, str]:
    if project not in {DEV_PROJECT, TEST_PROJECT}:
        raise LifecycleError("unknown managed PostgreSQL project")
    rows = compose_snapshot(project)
    validate_project_ownership(project, rows)
    postgres = [row for row in rows if container_labels(row).get("com.docker.compose.service") == "postgres"]
    if len(postgres) != 1 or postgres[0].get("State") != "running":
        raise LifecycleError(f"expected one running PostgreSQL container in {project}")
    container_id = postgres[0]["ID"]
    result = run(
        ["docker", "inspect", "--format", "{{json .NetworkSettings.Networks}} {{json .Mounts}}", container_id],
        capture=True, check=False,
    )
    try:
        if result.returncode:
            raise ValueError
        decoder = json.JSONDecoder()
        networks, offset = decoder.raw_decode(result.stdout)
        mounts = json.loads(result.stdout[offset:])
        network_name = f"{project}_default"
        if set(networks) != {network_name}:
            raise ValueError
        data_mounts = [mount for mount in mounts if mount.get("Destination", "").startswith("/var/lib/postgresql")]
        if len(data_mounts) != 1 or any(data_mounts[0].get(key) != value for key, value in {
            "Type": "volume", "Name": f"{project}-pgdata", "Destination": "/var/lib/postgresql", "RW": True,
        }.items()):
            raise ValueError
        verify_postgres_volume(project)
        network_id = networks[network_name]["NetworkID"]
        details = run(
            ["docker", "network", "inspect", "--format", "{{.Id}} {{.Name}} {{.Internal}} {{json .Labels}}", network_id],
            capture=True, check=False,
        )
        identity, name, internal, labels = details.stdout.strip().split(" ", 3)
        labels = json.loads(labels)
        if (
            details.returncode or (identity, name, internal) != (network_id, network_name, "true")
            or labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.network") != "default"
        ):
            raise ValueError
        return container_id, str(ipaddress.IPv4Address(networks[network_name]["IPAddress"]))
    except (ValueError, KeyError, TypeError):
        raise LifecycleError(f"could not verify the PostgreSQL network and data mount for {project}") from None


@contextlib.contextmanager
def isolated_postgres():
    """Provision one disposable database in the verified, serial test slot."""
    target = managed_postgres(TEST_PROJECT)
    token = secrets.token_hex(16)
    name = f"s012_{token}"
    profile = f"ks-rag-test-app-{token}.env"
    path = RUNTIME / profile
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        try:
            provision_test_postgres(target[0], fd, name)
        except (LifecycleError, OSError, subprocess.SubprocessError):
            # SQL on stdin includes the disposable password.
            raise LifecycleError("could not provision the isolated PostgreSQL fixture") from None
        yield target, profile
    finally:
        drop_test_postgres_profile(target[0], path)


def provision_test_postgres(container: str, fd: int, name: str) -> None:
    password = secrets.token_hex(32)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        file.write(f"POSTGRES_USER={name}\nPOSTGRES_DB={name}\nPOSTGRES_PASSWORD={password}\n")
    # Only the caller's generated identifier and a hex password enter these statements.
    test_postgres_sql(container, (
        f'CREATE ROLE "{name}" LOGIN PASSWORD \'{password}\';\n'
        f'CREATE DATABASE "{name}" OWNER "{name}" TEMPLATE template0;\n'
    ))


def test_postgres_sql(container: str, sql: str) -> None:
    result = run([
        "docker", "exec", "-i", container, "sh", "-c",
        'exec psql -X -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1',
    ], capture=True, check=False, timeout=30, input=sql)
    if result.returncode:
        raise LifecycleError("isolated PostgreSQL fixture SQL failed")


def drop_test_postgres_profile(container: str, path: Path) -> None:
    match = re.fullmatch(r"ks-rag-test-app-([0-9a-f]{32})\.env", path.name)
    if match is None:
        raise LifecycleError("unrecognized isolated PostgreSQL fixture profile")
    name = f"s012_{match[1]}"
    test_postgres_sql(container, (
        f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE);\n'
        f'DROP ROLE IF EXISTS "{name}";\n'
    ))
    path.unlink(missing_ok=True)


def project_health(project: str, rows: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    validate_project_ownership(project, rows)
    required = {"postgres", "arcadedb", "clickhouse"}
    services = {container_labels(row).get("com.docker.compose.service", "") for row in rows}
    if "valkey" in services:
        required.add("valkey")
    problems = []
    for service in sorted(required):
        matching = [row for row in rows if container_labels(row).get("com.docker.compose.service") == service]
        if not matching:
            problems.append(f"{service}: missing")
            continue
        for row in matching:
            health = row.get("HealthStatus", "")
            state = row.get("State", "")
            name = row.get("Names", service)
            if state != "running" or health != "healthy":
                problems.append(f"{service} ({name}): state={state or 'unknown'}, health={health or 'none'}")
            if "->" in row.get("Ports", ""):
                problems.append(f"{service} ({name}): unexpected published port {row.get('Ports')}")
    return not problems, problems


def project_record(project: str, rows: list[dict[str, Any]], *, valkey_opt_in: bool = False) -> dict[str, Any]:
    validate_project_ownership(project, rows)
    containers = []
    for row in rows:
        labels = container_labels(row)
        containers.append(
            {
                "id": row.get("ID"),
                "name": row.get("Names"),
                "service": labels.get("com.docker.compose.service"),
                "image": row.get("Image"),
                "platform": row.get("Platform"),
                "state": row.get("State"),
                "health": row.get("HealthStatus"),
                "ports": row.get("Ports", ""),
                "checkout": labels.get("com.docker.compose.project.working_dir"),
                "config_files": labels.get("com.docker.compose.project.config_files"),
            }
        )
    return {
        "checkout": str(ROOT),
        "commit": git_commit(),
        "managed": True,
        "queue_candidate_opt_in": valkey_opt_in or any(row.get("service") == "valkey" for row in containers),
        "containers": containers,
        "updated_at": int(time.time()),
    }


def ensure_service_env(project: str) -> Path:
    """Keep per-project database credentials local, stable across runs, and private."""
    if project not in (DEV_PROJECT, TEST_PROJECT):
        raise LifecycleError(f"unknown Compose project: {project}")
    RUNTIME.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(RUNTIME, 0o700)
    env_file = RUNTIME / f"{project}-db.env"
    try:
        info = env_file.lstat()
    except FileNotFoundError:
        volumes = run(["docker", "volume", "ls", "--format", "{{.Name}}"], check=False, capture=True)
        if volumes.returncode:
            raise LifecycleError(f"could not check retained volumes before provisioning credentials for {project}")
        retained = {f"{project}-{volume}" for volume in ("pgdata", "arcadedb-config", "clickhouse-data")}
        if retained.intersection(volumes.stdout.splitlines()):
            raise LifecycleError(
                f"credential file is missing for {project} with retained data; recover the paired credentials"
            )
        user = "rag_test" if project == TEST_PROJECT else "rag"
        database = "rag_test" if project == TEST_PROJECT else "rag"
        values = {
            "POSTGRES_USER": user,
            "POSTGRES_DB": database,
            "POSTGRES_PASSWORD": secrets.token_urlsafe(32),
            "ARCADEDB_ROOT_PASSWORD": secrets.token_urlsafe(32),
            "CLICKHOUSE_USER": user,
            "CLICKHOUSE_DB": database,
            "CLICKHOUSE_PASSWORD": secrets.token_urlsafe(32),
        }
        content = "".join(f"{key}={value}\n" for key, value in values.items())
        fd = os.open(env_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(content)
    else:
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
            raise LifecycleError(f"credential file for {project} must be an owner-only regular file")
    return env_file


def compose_up(project: str, *, valkey: bool = False) -> list[dict[str, Any]]:
    ensure_service_env(project)
    volumes = run(["docker", "volume", "ls", "--format", "{{.Name}}"], check=False, capture=True)
    if volumes.returncode:
        raise LifecycleError(f"could not check PostgreSQL storage before starting {project}")
    if f"{project}-pgdata" in volumes.stdout.splitlines():
        verify_postgres_volume(project)
    before = compose_snapshot(project)
    validate_project_ownership(project, before)
    profile = ["--profile", "queue-candidate"] if valkey else []
    command = compose(project, *profile, "up", "--detach", "--wait", "--wait-timeout", "180")
    print(f"Starting Compose project {project} and waiting for service health...")
    run(command)
    rows = compose_snapshot(project)
    healthy, problems = project_health(project, rows)
    if not healthy:
        raise LifecycleError(f"Compose project {project} did not reach service readiness: {'; '.join(problems)}")
    data = read_ledger()
    data.setdefault("projects", {})[project] = project_record(project, rows, valkey_opt_in=valkey)
    data["updated_at"] = int(time.time())
    write_ledger(data)
    return rows


def write_process_log(name: str) -> Path:
    log = RUNTIME / "logs" / f"{name}.log"
    log.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(log.parent, 0o700)
    return log


def start_process(name: str, command: list[str], env: dict[str, str], cwd: Path) -> dict[str, Any]:
    log_path = write_process_log(name)
    process = None
    try:
        with log_path.open("ab", buffering=0) as log_file:
            os.fchmod(log_file.fileno(), 0o600)
            process = subprocess.Popen(
                command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=log_file,
                stderr=subprocess.STDOUT, start_new_session=True, close_fds=True,
            )
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            record = proc_identity(process.pid)
            if record:
                record.update({
                    "name": name, "checkout": str(ROOT), "log": str(log_path), "launch": command, "port": PORTS[name],
                })
                return record
            if process.poll() is not None:
                break
            time.sleep(0.05)
        raise LifecycleError(f"{name} exited before its managed process identity could be recorded; see {log_path}")
    except BaseException:
        if process is not None and process.returncode is None:
            # The child has its own new session and has not been reaped.
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=2)
        raise


def wait_http(url: str, *, timeout: float = 90) -> None:
    deadline = time.monotonic() + timeout
    last_error = "no response"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if 200 <= response.status < 300:
                    return
                last_error = f"HTTP {response.status}"
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = str(exc)
        time.sleep(0.5)
    raise LifecycleError(f"readiness check failed for {url}: {last_error}")


def api_health_ok(port: int, *, timeout: float = 2) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/healthz", timeout=timeout) as response:
            if response.status != 200 or "application/json" not in response.headers.get("Content-Type", ""):
                return False
            payload = json.loads(response.read())
            return isinstance(payload, dict) and payload.get("status") == "ok"
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return False


def wait_api_health(port: int, *, timeout: float = 90) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if api_health_ok(port):
            return
        time.sleep(0.5)
    raise LifecycleError(f"JSON API readiness check failed on fixed port {port}")


def local_origin_ip() -> str:
    result = run(["ip", "-4", "route", "get", "1.1.1.1"], check=False, capture=True)
    words = result.stdout.split()
    if "src" in words:
        return words[words.index("src") + 1]
    candidates = run(["hostname", "-I"], check=False, capture=True).stdout.split()
    for candidate in candidates:
        if not candidate.startswith("127.") and ":" not in candidate:
            return candidate
    raise LifecycleError("could not determine the development machine's LAN IPv4 address")


def git_commit() -> str:
    return run(["git", "rev-parse", "HEAD"], capture=True).stdout.strip()


def app_environment(test: bool) -> dict[str, str]:
    # App servers need no inherited provider credentials or arbitrary VITE_* values.
    runtime_environment = {
        "PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "TZ", "TMPDIR", "TMP", "TEMP", "TERM",
        "NO_COLOR", "FORCE_COLOR",
    }
    env = {
        key: value
        for key, value in os.environ.items()
        if key in runtime_environment
    }
    env["RAG_DEV_MODE"] = "1"
    env["RAG_TEST_MODE"] = "1" if test else "0"
    env["RAG_BACKEND_PORT"] = str(PORTS["test_backend" if test else "backend"])
    env["RAG_FRONTEND_PORT"] = str(PORTS["test_frontend" if test else "frontend"])
    return env


def postgres_environment(test: bool, target: tuple[str, str], profile: str | None = None) -> dict[str, str]:
    env = {**app_environment(test), "RAG_POSTGRES_HOST": target[1]}
    if profile is not None:
        env["RAG_TEST_POSTGRES_PROFILE"] = profile
    return env


def identity_environment(test: bool) -> dict[str, str]:
    enabled = os.environ.get("KS_RAG_ENABLE_MANAGED_IDENTITY", "0")
    if enabled == "0" or os.environ.get("RAG_IDENTITY_QUARANTINE", "0") != "0":
        return {}
    if enabled != "1":
        raise LifecycleError("invalid managed identity opt-in")
    host = frontend_host()
    host = host if host == "127.0.0.1" else local_origin_ip()
    port = PORTS["test_frontend" if test else "frontend"]
    return {
        "RAG_IDENTITY_PROFILE": "managed-test" if test else "managed-dev",
        "RAG_IDENTITY_ORIGIN": f"http://{host}:{port}",
        "RAG_IDENTITY_QUARANTINE": "0",
    }


def preview_custody_environment() -> dict[str, str]:
    """Load only the preview's explicitly provisioned key ID and file locator."""
    path = RUNTIME / "preview-provider-custody.json"
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return {}
    except OSError:
        raise LifecycleError("preview provider custody configuration is unavailable") from None
    try:
        with os.fdopen(fd, "rb") as file:
            info = os.fstat(file.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
                raise ValueError
            data = json.loads(file.read(4096))
        if set(data) != {"key_id", "key_file"} or str(uuid.UUID(data["key_id"])) != data["key_id"]:
            raise ValueError
        key_file = Path(data["key_file"])
        if (not key_file.is_absolute() or key_file.parent.resolve().is_relative_to(ROOT)
                or key_file.is_symlink()):
            raise ValueError
        info = key_file.stat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_size != 32
                or stat.S_IMODE(info.st_mode) not in {0o400, 0o600}):
            raise ValueError
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise LifecycleError("preview provider custody configuration or key file is invalid") from None
    return {"KS_RAG_CREDENTIAL_ACTIVE_KEY": data["key_id"],
            "KS_RAG_CREDENTIAL_KEY_FILES": json.dumps({data["key_id"]: str(key_file)})}


def start_backend(name: str, target: tuple[str, str], profile: str | None = None, *,
                  fixture_keys: dict[str, str] | None = None,
                  serving_probe: tuple[Path, str] | None = None) -> dict[str, Any]:
    api_command = [
        "uv", "run", "--locked", "--directory", "backend", "uvicorn", "app.main:app",
        "--host", "127.0.0.1", "--port", str(PORTS[name]),
        "--no-proxy-headers", "--no-access-log",
    ]
    test = name == "test_backend"
    identity = identity_environment(test)
    custody = (fixture_keys or {}) if test else preview_custody_environment() if identity else {}
    env = {**postgres_environment(test, target, profile), **identity, **custody}
    if serving_probe is not None:
        if test or not identity:
            raise LifecycleError("the one-shot serving check requires the existing managed preview")
        directory, fingerprint = serving_probe
        env.update(RAG_R1_SERVING_CHECK=str(directory), RAG_R1_SERVING_FINGERPRINT=fingerprint)
    else:
        api_command.append("--reload")
    record = start_process(name, api_command, env, ROOT)
    if not test and custody:
        record["preview_custody"] = custody
    record["postgres_target"] = list(target)
    record["identity_origin"] = identity.get("RAG_IDENTITY_ORIGIN")
    return record


def start_app_processes(*, test: bool = False, on_start: Any = None, profile: str | None = None,
                        fixture_keys: dict[str, str] | None = None) -> dict[str, dict[str, Any]]:
    backend_name = "test_backend" if test else "backend"
    frontend_name = "test_frontend" if test else "frontend"
    backend_port = PORTS[backend_name]
    frontend_port = PORTS[frontend_name]
    check_ports([backend_name, frontend_name])
    frontend_script = "dev:test" if test else "dev"
    frontend_command = [
        "npm", "run", frontend_script, "--", "--host", frontend_host(), "--strictPort", "--port", str(frontend_port),
    ]
    target = managed_postgres(TEST_PROJECT if test else DEV_PROJECT)
    records: dict[str, dict[str, Any]] = {}
    try:
        fixture_options = {key: value for key, value in (('fixture_keys', fixture_keys),) if value}
        records[backend_name] = start_backend(backend_name, target, profile, **fixture_options)
        if on_start:
            on_start(backend_name, records[backend_name])
        records[frontend_name] = start_process(frontend_name, frontend_command, app_environment(test), ROOT)
        records[frontend_name]["frontend_host"] = frontend_host()
        if on_start:
            on_start(frontend_name, records[frontend_name])
        wait_api_health(backend_port)
        wait_api_health(frontend_port)
        if frontend_host() == "127.0.0.1" and not owns_frontend_listener(records[frontend_name], host="127.0.0.1"):
            raise LifecycleError("new frontend listener is not verified as loopback-only")
        for name, record in records.items():
            if not reconcile_process_identity(record):
                raise LifecycleError(f"cannot verify the live {name} process identity after readiness")
            if on_start:
                on_start(name, record)
    except BaseException:
        for record in records.values():
            with contextlib.suppress(LifecycleError):
                stop_process(record)
        raise
    return records


def stop_process(record: dict[str, Any], timeout: float | None = None) -> None:
    if timeout is None:
        timeout = 15 if record.get("name") in {"backend", "test_backend"} else 8
    current = proc_identity(int(record["pid"]))
    if current is None:
        members = owned_group_members(int(record["pgid"]))
        if members is None:
            raise LifecycleError(f"refusing to signal process group {record.get('pgid')}: checkout ownership is uncertain")
        if not members:
            return
        raise LifecycleError(
            f"refusing to signal process group {record.get('pgid')}: leader identity is unavailable"
        )
    elif not identity_matches(record) and not reconcile_process_identity(record):
        members = owned_group_members(int(record["pgid"]))
        if members is None:
            raise LifecycleError(f"refusing to signal process group {record.get('pgid')}: checkout ownership is uncertain")
        if not members:
            return
        raise LifecycleError(
            f"refusing to signal process group {record.get('pgid')}: leader identity changed"
        )
    else:
        require_recorded_process(record)
    os.killpg(int(record["pgid"]), signal.SIGTERM)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        members = owned_group_members(int(record["pgid"]))
        if members == []:
            return
        # An exiting child can lose its cwd before /proc reports it dead.
        # Observe until the grace deadline; do not signal on uncertain ownership.
        time.sleep(0.1)
    members = owned_group_members(int(record["pgid"]))
    if members is None:
        raise LifecycleError(f"refusing to signal process group {record.get('pgid')}: checkout ownership changed")
    if not members:
        return
    with contextlib.suppress(ProcessLookupError):
        os.killpg(int(record["pgid"]), signal.SIGKILL)
    deadline = time.monotonic() + 2
    while True:
        members = owned_group_members(int(record["pgid"]))
        if members == []:
            return
        if members is None or time.monotonic() >= deadline:
            raise LifecycleError("could not prove the owned process group is quiescent")
        time.sleep(0.05)


def process_health(record: dict[str, Any]) -> str:
    if not identity_matches(record) and not reconcile_process_identity(record):
        return "stopped or identity changed"
    return "healthy" if api_health_ok(int(record["port"])) else "process up, endpoint unhealthy"


def owns_frontend_listener(record: dict[str, Any], *, host: str | None = None) -> bool:
    owners = owned_group_members(int(record["pgid"]))
    listeners = run(["ss", "-H", "-ltnp", f"sport = :{record['port']}"], check=False, capture=True)
    if not owners or listeners.returncode or not listeners.stdout.strip():
        return False
    for listener in listeners.stdout.splitlines():
        if host is not None and listener.split(maxsplit=4)[3:4] != [f"{host}:{record['port']}"]:
            return False
        pids = {int(pid) for pid in re.findall(r"\bpid=(\d+)", listener)}
        if not pids or not pids.issubset(owners):
            return False
    return True


def frontend_is_live(record: dict[str, Any]) -> bool:
    if not identity_matches(record) and not reconcile_process_identity(record):
        return False
    if not owns_frontend_listener(record):
        return False
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{record['port']}/", timeout=2) as response:
            if response.status != 200 or response.headers.get_content_type() != "text/html":
                return False
    except OSError:
        return False
    return identity_matches(record) and owns_frontend_listener(record)


def dev_processes_healthy(processes: dict[str, dict[str, Any]]) -> bool:
    expected = {"backend", "frontend"}
    return set(processes) == expected and all(process_health(record) == "healthy" for record in processes.values())


def dev_up(args: argparse.Namespace) -> None:
    data = read_ledger()
    if data.get("backend_maintenance"):
        raise LifecycleError("the owned backend is in maintenance; use backend-start")
    processes = data.setdefault("processes", {})
    previous_project = data.get("projects", {}).get(DEV_PROJECT, {})
    use_valkey = args.with_valkey or previous_project.get("queue_candidate_opt_in", False)
    active = {key: value for key, value in processes.items() if not key.startswith("test_")}
    host = frontend_host()
    if "frontend" in active:
        recorded_host = active["frontend"].get("frontend_host", "0.0.0.0")
        if recorded_host != host:
            raise LifecycleError("recorded preview scope differs; use managed dev-down before switching")
        if host == "127.0.0.1" and api_health_ok(PORTS["frontend"]) and not owns_frontend_listener(active["frontend"], host=host):
            raise LifecycleError("live preview is not verified as loopback-only")
    frontend_only = set(active) == {"frontend"} and frontend_is_live(active["frontend"])
    if dev_processes_healthy(active) or frontend_only:
        rows = compose_snapshot(DEV_PROJECT)
        healthy, problems = project_health(DEV_PROJECT, rows)
        if not healthy:
            print(f"Refreshing development services: {'; '.join(problems)}")
            compose_up(DEV_PROJECT, valkey=use_valkey)
            data = read_ledger()
        else:
            data.setdefault("projects", {})[DEV_PROJECT] = project_record(
                DEV_PROJECT, rows, valkey_opt_in=use_valkey
            )
        target = managed_postgres(DEV_PROJECT)
        backend = data["processes"].get("backend")
        desired_identity = identity_environment(False).get("RAG_IDENTITY_ORIGIN")
        desired_custody = preview_custody_environment() if desired_identity else {}
        if (backend is None or backend.get("postgres_target") != list(target)
                or backend.get("identity_origin") != desired_identity
                or backend.get("preview_custody", {}) != desired_custody):
            print("Refreshing the owned development backend for its runtime configuration.")
            if backend is not None:
                stop_process(backend)
            check_port(PORTS["backend"], "127.0.0.1")
            data["processes"].pop("backend", None)
            write_ledger(data)
            backend = start_backend("backend", target)
            data["processes"]["backend"] = backend
            try:
                write_ledger(data)
                wait_api_health(PORTS["backend"])
                if not reconcile_process_identity(backend):
                    raise LifecycleError("cannot verify the live backend process identity after readiness")
            except BaseException:
                stop_process(backend)
                check_port(PORTS["backend"], "127.0.0.1")
                data["processes"].pop("backend")
                write_ledger(data)
                raise
        if host == "127.0.0.1" or not data.get("origin"):
            origin_host = host if host == "127.0.0.1" else local_origin_ip()
            data["origin"] = f"http://{origin_host}:{PORTS['frontend']}"
        data["commit"] = git_commit()
        data["updated_at"] = int(time.time())
        write_ledger(data)
        print("Development preview and services are live.")
        dev_status(args)
        return
    if active:
        print("Recovering recorded development processes before restart.")
        for name, record in active.items():
            stop_process(record)
            check_port(PORTS[name], "0.0.0.0" if name == "frontend" else "127.0.0.1")
            processes.pop(name, None)
        write_ledger(data)
    check_ports(["frontend", "backend"])
    try:
        compose_up(DEV_PROJECT, valkey=use_valkey)
        data = read_ledger()
        processes = data.setdefault("processes", {})
        def persist_process(name: str, record: dict[str, Any]) -> None:
            processes[name] = record
            data["commit"] = git_commit()
            write_ledger(data)

        start_app_processes(on_start=persist_process)
        data["commit"] = git_commit()
        origin_host = host if host != "0.0.0.0" else local_origin_ip()
        data["origin"] = f"http://{origin_host}:{PORTS['frontend']}"
        data["updated_at"] = int(time.time())
        write_ledger(data)
    except BaseException:
        for name in ("frontend", "backend"):
            record = processes.get(name)
            if record and not identity_matches(record):
                processes.pop(name, None)
        write_ledger(data)
        raise
    print(f"Preview ready: {data['origin']}")
    dev_status(args)


def dev_status(_: argparse.Namespace) -> None:
    data = read_ledger()
    print(f"Checkout: {ROOT}")
    print(f"Commit:   {git_commit()}")
    print(f"Preview:  {data.get('origin', 'not recorded')}")
    for name, record in data.get("processes", {}).items():
        print(f"{name:14} PID {record['pid']:<7} port {record['port']:<5} {process_health(record)}")
    for project in (DEV_PROJECT,):
        rows = compose_snapshot(project)
        healthy, problems = project_health(project, rows) if rows else (False, ["not running"])
        print(f"Compose {project}: {'healthy' if healthy else '; '.join(problems)}")
        for row in rows:
            labels = container_labels(row)
            service = labels.get("com.docker.compose.service", "unknown")
            print(
                f"  {service:12} ID {row.get('ID', '?')[:12]} "
                f"{row.get('State', 'unknown')}/{row.get('HealthStatus') or 'no health'} "
                f"{row.get('Platform', 'unknown')}"
            )


def dev_logs(args: argparse.Namespace) -> None:
    validate_project_ownership(DEV_PROJECT, compose_snapshot(DEV_PROJECT))
    data = read_ledger()
    if args.follow:
        run(compose(DEV_PROJECT, "logs", "--follow", "--tail", str(args.tail)))
        return
    for name, record in data.get("processes", {}).items():
        if name.startswith("test_"):
            continue
        path = Path(record["log"])
        if path.exists():
            print(f"\n--- {name}: {path} ---")
            run(["tail", "-n", str(args.tail), str(path)], check=False)
    run(compose(DEV_PROJECT, "logs", "--tail", str(args.tail)), check=False)


def dev_down(_: argparse.Namespace) -> None:
    data = read_ledger()
    if data.get("backend_maintenance"):
        raise LifecycleError("the owned backend is in maintenance; preserve the preview services")
    rows = compose_snapshot(DEV_PROJECT)
    validate_project_ownership(DEV_PROJECT, rows)
    errors = []
    processes = data.get("processes", {})
    for name in ("frontend", "backend"):
        record = processes.get(name)
        if record:
            try:
                stop_process(record)
                check_port(PORTS[name], "0.0.0.0" if name == "frontend" else "127.0.0.1")
                processes.pop(name, None)
            except LifecycleError as exc:
                errors.append(str(exc))
    if errors:
        raise LifecycleError("preview shutdown stopped before Compose changes: " + "; ".join(errors))
    result = run(compose(DEV_PROJECT, "down"), check=False)
    if result.returncode:
        raise LifecycleError(f"Compose project shutdown failed with exit status {result.returncode}")
    data.get("projects", {}).pop(DEV_PROJECT, None)
    data.pop("origin", None)
    data["updated_at"] = int(time.time())
    write_ledger(data)
    print("Development processes stopped; named development volumes are preserved.")


def run_test_command(command: list[str], env: dict[str, str], lock_fd: int) -> int:
    # Keep the slot locked while the suite runs, even if the launcher dies.
    supervisor = [
        sys.executable, "-c",
        "import signal, subprocess, sys; "
        "signal.signal(signal.SIGTERM, lambda *_: None); "
        "sys.exit(subprocess.call(sys.argv[1:]))",
    ]
    with subprocess.Popen(
        [*supervisor, *command], cwd=ROOT, env=env, pass_fds=(lock_fd,), start_new_session=True,
    ) as process:
        try:
            return process.wait()
        except BaseException:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGTERM)
            deadline = time.monotonic() + 5
            while owned_group_members(process.pid, verify_checkout=False):
                if time.monotonic() >= deadline:
                    break
                time.sleep(0.05)
            if owned_group_members(process.pid, verify_checkout=False):
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=2)
            raise


def run_test_slot(command: list[str], *, browser: bool, lock_fd: int, postgres_acceptance: bool = False,
                  fixture_keys: dict[str, str] | None = None) -> None:
    data = read_ledger()
    processes = data.setdefault("processes", {})
    test_names = ["test_frontend", "test_backend"]
    # The outer lifecycle lock excludes another managed owner of this slot.
    for name in reversed(test_names):
        if name in processes:
            stop_process(processes[name])
            processes.pop(name)
            write_ledger(data)
    check_ports(test_names)
    ensure_service_env(TEST_PROJECT)
    started: dict[str, dict[str, Any]] = {}
    fixtures = contextlib.ExitStack()
    try:
        compose_up(TEST_PROJECT)
        profiles = sorted(
            path for path in RUNTIME.glob("ks-rag-test-app-*.env")
            if re.fullmatch(r"ks-rag-test-app-[0-9a-f]{32}\.env", path.name)
        )
        if profiles:
            container, _ = managed_postgres(TEST_PROJECT)
            for path in profiles:
                drop_test_postgres_profile(container, path)
        data = read_ledger()
        processes = data.setdefault("processes", {})
        def persist_test_process(name: str, record: dict[str, Any]) -> None:
            started[name] = record
            processes[name] = record
            write_ledger(data)

        if browser:
            target, profile = fixtures.enter_context(isolated_postgres())
            status = run_test_command(
                ["uv", "run", "--locked", "python", "-m", "backend.app.migrate"],
                postgres_environment(True, target, profile),
                lock_fd,
            )
            if status:
                raise LifecycleError(f"test PostgreSQL migration failed with exit status {status}")
            fixture_options = {key: value for key, value in (('fixture_keys', fixture_keys),) if value}
            started = start_app_processes(test=True, on_start=persist_test_process, profile=profile, **fixture_options)
        data.setdefault("projects", {})[TEST_PROJECT] = project_record(
            TEST_PROJECT, compose_snapshot(TEST_PROJECT)
        )
        write_ledger(data)
        if browser:
            wait_api_health(5174)
        env = {**os.environ, "KS_RAG_RUN_S012": "1" if postgres_acceptance else "0"}
        if browser:
            env = {**postgres_environment(True, target, profile), **identity_environment(True)}
        status = run_test_command(command, env, lock_fd)
        if status:
            raise LifecycleError(f"test command failed with exit status {status}: {shlex.join(command)}")
    finally:
        stop_errors = []
        for name in reversed(test_names):
            record = started.get(name)
            if record:
                try:
                    stop_process(record)
                    check_port(PORTS[name], "0.0.0.0" if name == "test_frontend" else "127.0.0.1")
                    processes.pop(name, None)
                except LifecycleError as exc:
                    stop_errors.append(str(exc))
        cleanup_error = None
        try:
            fixtures.close()
        except (LifecycleError, OSError, subprocess.SubprocessError) as exc:
            cleanup_error = exc
        try:
            if not stop_errors:
                validate_project_ownership(TEST_PROJECT, compose_snapshot(TEST_PROJECT))
                compose_result = run(compose(TEST_PROJECT, "down"), check=False)
            else:
                compose_result = subprocess.CompletedProcess([], 1)
        except LifecycleError as exc:
            stop_errors.append(str(exc))
            compose_result = subprocess.CompletedProcess([], 1)
        if compose_result.returncode == 0:
            data.get("projects", {}).pop(TEST_PROJECT, None)
        else:
            data.setdefault("projects", {})[TEST_PROJECT] = project_record(
                TEST_PROJECT, compose_snapshot(TEST_PROJECT)
            )
        write_ledger(data)
        if stop_errors:
            raise LifecycleError("test cleanup refused unsafe process termination: " + "; ".join(stop_errors))
        if compose_result.returncode:
            raise LifecycleError("test Compose cleanup failed; test volumes were not removed")
        if cleanup_error:
            raise LifecycleError("test PostgreSQL fixture cleanup failed") from cleanup_error


def test_integration(args: argparse.Namespace) -> None:
    command = ["uv", "run", "--locked", "pytest"]
    run_test_slot(command, browser=False, lock_fd=args.lifecycle_fd, postgres_acceptance=True)


def r1_fingerprint() -> str:
    path = RUNTIME / "s04-r0-live-inventory.fingerprint"
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as handle:
            info = os.fstat(handle.fileno())
            if not (stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o600):
                raise LifecycleError("invalid frozen preview inventory file")
            fingerprint = handle.read(65)
    except OSError:
        raise LifecycleError("frozen preview inventory is not accessible") from None
    if re.fullmatch(rb"[0-9a-f]{64}", fingerprint) is None:
        raise LifecycleError("invalid frozen preview inventory fingerprint")
    return fingerprint.decode("ascii")


def maintenance_backend(data: dict[str, Any], target: tuple[str, str]) -> dict[str, Any]:
    maintenance = data.get("backend_maintenance")
    if not maintenance or "backend" in data.get("processes", {}) or maintenance.get("postgres_target") != list(target):
        raise LifecycleError("owned backend is not stopped for maintenance on the verified database")
    frontend = data.get("processes", {}).get("frontend")
    if not frontend or not frontend_is_live(frontend) or maintenance.get("identity_origin") != data.get("origin"):
        raise LifecycleError("owned preview frontend or origin changed")
    check_port(PORTS["backend"], "127.0.0.1")
    return maintenance


def backend_stop(_: argparse.Namespace) -> None:
    data = read_ledger()
    target = managed_postgres(DEV_PROJECT)
    backend = data.get("processes", {}).get("backend")
    frontend = data.get("processes", {}).get("frontend")
    if (data.get("backend_maintenance") or not backend or not frontend or not frontend_is_live(frontend)
            or backend.get("postgres_target") != list(target) or not data.get("origin")
            or backend.get("identity_origin") != data["origin"]):
        raise LifecycleError("could not verify the owned preview backend, frontend and database")
    # Refuse before stopping anything if the fixed proof has been lost.
    r1_fingerprint()
    custody = preview_custody_environment()
    if (identity_environment(False).get("RAG_IDENTITY_ORIGIN") != backend["identity_origin"]
            or custody != backend.get("preview_custody", {})):
        raise LifecycleError("current identity or provider custody setup differs from the owned backend")
    if (identity_matches(backend) or reconcile_process_identity(backend)) and owns_frontend_listener(backend, host="127.0.0.1"):
        stop_process(backend)
    elif not (
        # A previous owned shutdown may have exited before recording the fence.
        # Adopt quiescence only: this branch never signals a process.
        backend.get("name") == "backend" and backend.get("checkout") == str(ROOT)
        and backend.get("port") == PORTS["backend"] and type(backend.get("pid")) is int
        and backend["pid"] > 1 and backend["pid"] == backend.get("pgid")
        and proc_identity(backend["pid"]) is None
    ):
        raise LifecycleError("could not verify the owned preview backend or prove it quiescent")
    if not session_quiescent(backend["pgid"]):
        raise LifecycleError("could not prove the owned preview backend session is quiescent")
    check_port(PORTS["backend"], "127.0.0.1")
    data["backend_maintenance"] = {"postgres_target": backend["postgres_target"],
        "identity_origin": backend["identity_origin"], "preview_custody": custody, "stage": "stopped"}
    data["processes"].pop("backend")
    write_ledger(data)
    print("Only the owned preview backend stopped; frontend and database are unchanged.")


def backend_start(_: argparse.Namespace) -> None:
    data = read_ledger()
    target = managed_postgres(DEV_PROJECT)
    maintenance = maintenance_backend(data, target)
    if maintenance.get("stage") != "live-verified":
        raise LifecycleError("managed migration and maintenance live verification have not completed")
    if (identity_environment(False).get("RAG_IDENTITY_ORIGIN") != maintenance["identity_origin"]
            or preview_custody_environment() != maintenance["preview_custody"]):
        raise LifecycleError("backend identity or provider custody setup differs from the verified preview")
    fingerprint = r1_fingerprint()
    with tempfile.TemporaryDirectory(prefix="r1-serving-", dir=RUNTIME) as directory:
        result_file = Path(directory) / "result.json"
        backend = start_backend("backend", target, serving_probe=(Path(directory), fingerprint))
        try:
            deadline = time.monotonic() + 135
            while not result_file.exists():
                if time.monotonic() >= deadline or not owned_group_members(int(backend["pgid"])):
                    raise LifecycleError("owned worker did not report its managed route check")
                time.sleep(0.1)
            with result_file.open(encoding="utf-8") as file:
                evidence = json.loads(file.read(8192))
            for row in evidence["routes"]:
                print(json.dumps(row), flush=True)
            if not evidence["verified"] or len(evidence["routes"]) != 6:
                raise LifecycleError("managed route check failed in the serving worker")
            wait_api_health(PORTS["backend"], timeout=15)
            if (not reconcile_process_identity(backend) or not owns_frontend_listener(backend, host="127.0.0.1")
                    or evidence["pid"] not in (owned_group_members(int(backend["pgid"])) or ())):
                raise LifecycleError("cannot verify the replacement backend process identity")
            with urllib.request.urlopen(f"http://127.0.0.1:{PORTS['backend']}/api/readyz", timeout=3) as response:
                if response.status != 200 or json.loads(response.read()) != {"status": "ready"}:
                    raise LifecycleError("replacement backend schema is not ready")
            data["processes"]["backend"] = backend
            data["r1_serving_check"] = evidence
            data.pop("backend_maintenance")
            data["commit"] = git_commit()
            data["updated_at"] = int(time.time())
            write_ledger(data)
        except BaseException as error:
            stop_process(backend)
            if isinstance(error, (OSError, ValueError, KeyError, TypeError)):
                raise LifecycleError("replacement backend readiness check failed") from None
            raise
    print("Owned preview backend restarted and ready; frontend and database are unchanged.")


def db_upgrade(args: argparse.Namespace) -> None:
    target = managed_postgres(DEV_PROJECT)
    env = postgres_environment(False, target)
    command = ["uv", "run", "--locked", "python", "-m", "backend.app.migrate", "--managed-preview"]
    data = read_ledger()
    if args.r1_preview_cutover:
        maintenance = maintenance_backend(data, target)
        if maintenance.get("stage") != "stopped":
            raise LifecycleError("managed preview migration is not at the stopped predecessor stage")
        env["RAG_R1_PREVIEW_FINGERPRINT"] = r1_fingerprint()
        command.append("--r1-preview-cutover")
    elif data.get("backend_maintenance"):
        raise LifecycleError("maintained preview migration requires --r1-preview-cutover")
    run(command, env=env)
    if args.r1_preview_cutover:
        maintenance["stage"] = "migrated"
        write_ledger(data)


def identity_operator(args: argparse.Namespace) -> None:
    if os.environ.get("RAG_IDENTITY_QUARANTINE", "0") != "0":
        raise LifecycleError("managed identity is quarantined; operator action refused")
    identity = identity_environment(False)
    if not identity:
        raise LifecycleError("set KS_RAG_ENABLE_MANAGED_IDENTITY=1 for the verified development installation")
    if args.operation_action == "repair-admin":
        backend = read_ledger().get("processes", {}).get("backend")
        if backend is None:
            check_port(PORTS["backend"], "127.0.0.1")
        elif (backend.get("identity_origin") is not None or not (
                identity_matches(backend) or reconcile_process_identity(backend))):
            raise LifecycleError("repair requires the verified development backend stopped or identity disabled")
    target = managed_postgres(DEV_PROJECT)
    command = ["uv", "run", "--locked", "python", "-m", "backend.app.identity.operator", args.operation_action]
    for key in ("operation", "installation", "reason", "account"):
        value = getattr(args, key, None)
        if value is not None:
            command.extend((f"--{key}", value))
    run(command, env={**postgres_environment(False, target), **identity})


def test_s011(args: argparse.Namespace) -> None:
    command = ["uv", "run", "--locked", "python", "scripts/s01_1_postgres_probe.py"]
    run_test_slot(command, browser=False, lock_fd=args.lifecycle_fd)


def test_e2e(args: argparse.Namespace) -> None:
    if os.environ.get("RAG_IDENTITY_QUARANTINE", "0") != "0":
        raise LifecycleError("managed identity is quarantined; Workbench browser tests not run")
    # This command owns the isolated test slot only; do not enable or change the preview.
    os.environ.update(KS_RAG_ENABLE_MANAGED_IDENTITY="1", KS_RAG_PREVIEW_SCOPE="local")
    command = ["uv", "run", "--locked", "python", "tests/s022_workbench_fixture.py"]
    if args.links_only:
        command.append("--links-only")
    if args.pools_only:
        command.append("--pools-only")
    if args.models_only:
        command.append("--models-only")
    if not args.endpoints_only:
        run_test_slot(command, browser=True, lock_fd=args.lifecycle_fd)
        return
    command.append("--endpoints-only")
    with tempfile.TemporaryDirectory(prefix="ks-rag-synthetic-custody-", dir="/tmp") as directory:
        path = Path(directory) / "key"
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as key:
            key.write(secrets.token_bytes(32))
        key_id = str(uuid.uuid4())
        run_test_slot(command, browser=True, lock_fd=args.lifecycle_fd, fixture_keys={
            "KS_RAG_CREDENTIAL_ACTIVE_KEY": key_id,
            "KS_RAG_CREDENTIAL_KEY_FILES": json.dumps({key_id: str(path)}),
        })


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    up = commands.add_parser("up")
    up.add_argument("--with-valkey", action="store_true", help="start the isolated queue candidate profile")
    commands.add_parser("status")
    logs = commands.add_parser("logs")
    logs.add_argument("--follow", action="store_true")
    logs.add_argument("--tail", type=int, default=100)
    commands.add_parser("down")
    commands.add_parser("test-integration")
    commands.add_parser("test-s011")
    e2e = commands.add_parser("test-e2e").add_mutually_exclusive_group()
    e2e.add_argument("--links-only", action="store_true", help="run setup and the S03.3 browser journey")
    e2e.add_argument("--endpoints-only", action="store_true", help="run setup and the S04.2b browser journey")
    e2e.add_argument("--models-only", action="store_true", help="run setup and the S04.3 browser journey")
    e2e.add_argument("--pools-only", action="store_true", help="run setup and the S04.2a browser journey")
    commands.add_parser("backend-stop", help="fence only the verified preview backend for R1 maintenance")
    commands.add_parser("backend-start", help="restart only the verified preview backend after R1 maintenance")
    commands.add_parser("db-upgrade").add_argument("--r1-preview-cutover", action="store_true")
    operator = commands.add_parser("identity").add_subparsers(dest="operation_action", required=True)
    operator.add_parser("status").add_argument("--operation")
    arm = operator.add_parser("arm")
    arm.add_argument("--installation", required=True)
    arm.add_argument("--operation", required=True)
    arm.add_argument("--reason", choices=("initial-setup", "replace-proof"), required=True)
    for name in ("admins", "prune"):
        operator.add_parser(name).add_argument("--installation", required=True)
    for name, reasons in (("recover-admin", ("credential-lost", "credential-compromised")),
                          ("repair-admin", ("no-eligible-admin",))):
        sub = operator.add_parser(name)
        sub.add_argument("--installation", required=True)
        sub.add_argument("--operation", required=True)
        sub.add_argument("--reason", choices=reasons, required=True)
        if name == "recover-admin":
            sub.add_argument("--account", required=True)
    args = parser.parse_args()
    action = {
        "up": dev_up,
        "status": dev_status,
        "logs": dev_logs,
        "down": dev_down,
        "test-integration": test_integration,
        "test-s011": test_s011,
        "test-e2e": test_e2e,
        "db-upgrade": db_upgrade,
        "backend-stop": backend_stop,
        "backend-start": backend_start,
        "identity": identity_operator,
    }[args.action]
    def interrupt_on_term(_signum, _frame):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt_on_term)
    try:
        with lifecycle_lock() as args.lifecycle_fd:
            action(args)
    except KeyboardInterrupt:
        print("Interrupted managed lifecycle command.", file=sys.stderr)
        return 130
    except (LifecycleError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
