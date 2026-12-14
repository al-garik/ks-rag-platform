#!/usr/bin/env python3
"""Manage the fixed-port development preview and its isolated test slot."""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import secrets
import shlex
import signal
import socket
import subprocess
import sys
import time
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
        yield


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


def owned_group_members(pgid: int) -> list[int] | None:
    """Return members only when the session and every member remain in this checkout."""
    members = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal():
            continue
        try:
            raw_stat = (entry / "stat").read_text(encoding="utf-8")
            fields = raw_stat[raw_stat.rfind(")") + 2 :].split()
            process_group, session_id = int(fields[2]), int(fields[3])
            if process_group != pgid or session_id != pgid:
                continue
            cwd = (entry / "cwd").resolve()
            if not cwd.is_relative_to(ROOT):
                return None
            members.append(int(entry.name))
        except (FileNotFoundError, ProcessLookupError, PermissionError, ValueError, IndexError):
            continue
    return members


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


def check_ports(names: list[str]) -> None:
    for name in names:
        host = "0.0.0.0" if name in ("frontend", "test_frontend") else "127.0.0.1"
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
            ["docker", "inspect", *(str(row["ID"]) for row in rows)],
            check=False,
            capture=True,
        )
        if inspected.returncode:
            raise LifecycleError(f"cannot inspect Compose labels for project {project}")
        try:
            details = json.loads(inspected.stdout)
            labels_by_id = {item["Id"]: item.get("Config", {}).get("Labels", {}) for item in details}
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise LifecycleError(f"Docker returned malformed Compose labels for {project}") from exc
        for row in rows:
            if row["ID"] not in labels_by_id:
                raise LifecycleError(f"Docker inspect omitted container {row['ID']} for {project}")
            row["Labels"] = labels_by_id[row["ID"]]
    return rows


def validate_project_ownership(project: str, rows: list[dict[str, Any]]) -> None:
    expected_files = [str(ROOT / "compose.yaml")]
    if project == TEST_PROJECT:
        expected_files.append(str(ROOT / "compose.test.yaml"))
    expected_config_files = ",".join(expected_files)
    for row in rows:
        labels = container_labels(row)
        if (
            labels.get("com.docker.compose.project") != project
            or labels.get("com.docker.compose.project.working_dir") != str(ROOT)
            or labels.get("com.docker.compose.project.config_files") != expected_config_files
        ):
            raise LifecycleError(
                f"refusing to manage container {row.get('Names', row.get('ID', 'unknown'))}: "
                "Compose project labels do not prove ownership by this checkout"
            )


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
    if not env_file.exists():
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
    os.chmod(env_file, 0o600)
    return env_file


def compose_up(project: str, *, valkey: bool = False) -> list[dict[str, Any]]:
    ensure_service_env(project)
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
    log_file = log_path.open("ab", buffering=0)
    os.chmod(log_path, 0o600)
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        close_fds=True,
    )
    log_file.close()
    deadline = time.monotonic() + 5
    record = None
    while time.monotonic() < deadline:
        record = proc_identity(process.pid)
        if record:
            break
        if process.poll() is not None:
            break
        time.sleep(0.05)
    if not record:
        raise LifecycleError(f"{name} exited before its managed process identity could be recorded; see {log_path}")
    record.update({"name": name, "checkout": str(ROOT), "log": str(log_path), "launch": command, "port": PORTS[name]})
    return record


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


def start_app_processes(*, test: bool = False, on_start: Any = None) -> dict[str, dict[str, Any]]:
    backend_name = "test_backend" if test else "backend"
    frontend_name = "test_frontend" if test else "frontend"
    backend_port = PORTS[backend_name]
    frontend_port = PORTS[frontend_name]
    check_ports([backend_name, frontend_name])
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
    env["RAG_BACKEND_PORT"] = str(backend_port)
    env["RAG_FRONTEND_PORT"] = str(frontend_port)
    api_command = [
        "uv", "run", "--locked", "--directory", "backend", "uvicorn", "app.main:app",
        "--host", "127.0.0.1", "--port", str(backend_port), "--reload",
    ]
    frontend_script = "dev:test" if test else "dev"
    frontend_command = [
        "npm", "run", frontend_script, "--", "--host", "0.0.0.0", "--strictPort", "--port", str(frontend_port),
    ]
    records: dict[str, dict[str, Any]] = {}
    try:
        records[backend_name] = start_process(backend_name, api_command, env, ROOT)
        if on_start:
            on_start(backend_name, records[backend_name])
        records[frontend_name] = start_process(frontend_name, frontend_command, env, ROOT)
        if on_start:
            on_start(frontend_name, records[frontend_name])
        wait_api_health(backend_port)
        wait_api_health(frontend_port)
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


def stop_process(record: dict[str, Any], timeout: float = 8) -> None:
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
        if members is None:
            raise LifecycleError(f"refusing to signal process group {record.get('pgid')}: checkout ownership changed")
        if not members:
            return
        time.sleep(0.1)
    members = owned_group_members(int(record["pgid"]))
    if members is None:
        raise LifecycleError(f"refusing to signal process group {record.get('pgid')}: checkout ownership changed")
    os.killpg(int(record["pgid"]), signal.SIGKILL)


def process_health(record: dict[str, Any]) -> str:
    if not identity_matches(record) and not reconcile_process_identity(record):
        return "stopped or identity changed"
    return "healthy" if api_health_ok(int(record["port"])) else "process up, endpoint unhealthy"


def dev_processes_healthy(processes: dict[str, dict[str, Any]]) -> bool:
    expected = {"backend", "frontend"}
    return set(processes) == expected and all(process_health(record) == "healthy" for record in processes.values())


def dev_up(args: argparse.Namespace) -> None:
    data = read_ledger()
    processes = data.setdefault("processes", {})
    previous_project = data.get("projects", {}).get(DEV_PROJECT, {})
    use_valkey = args.with_valkey or previous_project.get("queue_candidate_opt_in", False)
    active = {key: value for key, value in processes.items() if not key.startswith("test_")}
    if dev_processes_healthy(active):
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
        data["origin"] = data.get("origin") or f"http://{local_origin_ip()}:{PORTS['frontend']}"
        data["commit"] = git_commit()
        data["updated_at"] = int(time.time())
        write_ledger(data)
        print("Development preview and services are healthy; reusing the owned processes.")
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

        records = start_app_processes(on_start=persist_process)
        data["commit"] = git_commit()
        data["origin"] = f"http://{local_origin_ip()}:{PORTS['frontend']}"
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


def run_test_slot(command: list[str], *, browser: bool) -> None:
    data = read_ledger()
    processes = data.setdefault("processes", {})
    test_names = ["test_frontend", "test_backend"]
    if any(name in processes for name in test_names):
        raise LifecycleError("the fixed test slot is already recorded as active")
    check_ports(test_names)
    ensure_service_env(TEST_PROJECT)
    started: dict[str, dict[str, Any]] = {}
    try:
        compose_up(TEST_PROJECT)
        data = read_ledger()
        processes = data.setdefault("processes", {})
        def persist_test_process(name: str, record: dict[str, Any]) -> None:
            started[name] = record
            processes[name] = record
            write_ledger(data)

        if browser:
            started = start_app_processes(test=True, on_start=persist_test_process)
        data.setdefault("projects", {})[TEST_PROJECT] = project_record(
            TEST_PROJECT, compose_snapshot(TEST_PROJECT)
        )
        write_ledger(data)
        if browser:
            wait_api_health(5174)
        result = run(command, check=False)
        if result.returncode:
            raise LifecycleError(f"test command failed with exit status {result.returncode}: {shlex.join(command)}")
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


def test_integration(args: argparse.Namespace) -> None:
    command = ["uv", "run", "--locked", "pytest"]
    run_test_slot(command, browser=False)


def test_s011(args: argparse.Namespace) -> None:
    command = ["uv", "run", "--locked", "python", "scripts/s01_1_postgres_probe.py"]
    run_test_slot(command, browser=False)


def test_e2e(args: argparse.Namespace) -> None:
    command = ["npm", "run", "test:e2e"]
    run_test_slot(command, browser=True)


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
    commands.add_parser("test-e2e")
    args = parser.parse_args()
    action = {
        "up": dev_up,
        "status": dev_status,
        "logs": dev_logs,
        "down": dev_down,
        "test-integration": test_integration,
        "test-s011": test_s011,
        "test-e2e": test_e2e,
    }[args.action]
    try:
        with lifecycle_lock():
            action(args)
    except (LifecycleError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
