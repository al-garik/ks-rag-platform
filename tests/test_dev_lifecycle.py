import importlib.util
import json
import subprocess
import sys
import tempfile
import time
import traceback
from argparse import Namespace
from pathlib import Path
from unittest import mock

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "dev.py"
SPEC = importlib.util.spec_from_file_location("dev_lifecycle", MODULE_PATH)
dev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dev)


def test_disposable_postgres_provisioning_failure_hides_credential_sql(tmp_path, monkeypatch):
    sentinel = "synthetic_fixture_sql_password"
    monkeypatch.setattr(dev, "RUNTIME", tmp_path)
    monkeypatch.setattr(dev, "managed_postgres", lambda _: ("test-container", "172.20.0.2"))
    monkeypatch.setattr(dev.secrets, "token_hex", lambda size: sentinel if size == 32 else "a" * 32)

    def failing_sql(container, sql):
        if sql.startswith("CREATE"):
            raise dev.LifecycleError(sql)

    monkeypatch.setattr(dev, "test_postgres_sql", failing_sql)
    with pytest.raises(dev.LifecycleError, match="could not provision") as failure:
        with dev.isolated_postgres():
            pytest.fail("provisioning should have failed")
    assert sentinel not in "".join(traceback.format_exception(failure.value))


def test_fixed_port_conflict_reports_listener_and_never_chooses_fallback():
    with mock.patch.object(dev.socket, "socket") as socket_factory, mock.patch.object(
        dev, "run", return_value=mock.Mock(stdout="LISTEN 0 128 0.0.0.0:5173 users:(pid=42,fd=8)")
    ):
        socket_factory.return_value.__enter__.return_value.bind.side_effect = OSError("address in use")
        with pytest.raises(dev.LifecycleError, match="fixed port 5173") as error:
            dev.check_port(5173, "0.0.0.0")
    assert "pid=42" in str(error.value)
    socket_factory.assert_called_once()


def test_process_identity_mismatch_is_refused_before_any_signal():
    record = {"pid": 42, "pgid": 42, "start_ticks": 100, "cwd": str(dev.ROOT), "command": "python app"}
    with mock.patch.object(dev, "proc_identity", return_value={**record, "start_ticks": 101}), mock.patch.object(
        dev.os, "killpg"
    ) as killpg, mock.patch.object(dev, "owned_group_members", return_value=[99]):
        with pytest.raises(dev.LifecycleError, match="leader identity changed"):
            dev.stop_process(record)
    killpg.assert_not_called()


def test_fixed_port_probe_refuses_an_existing_listener():
    listener = dev.socket.socket(dev.socket.AF_INET, dev.socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    port = listener.getsockname()[1]
    try:
        with mock.patch.object(dev, "run", return_value=mock.Mock(stdout="LISTEN existing")):
            with pytest.raises(dev.LifecycleError, match="unavailable"):
                dev.check_port(port, "127.0.0.1")
    finally:
        listener.close()


def test_missing_group_leader_cannot_authorize_signaling_matching_checkout_members():
    record = {
        "pid": 42,
        "pgid": 42,
        "start_ticks": 100,
        "cwd": str(dev.ROOT),
        "command": "python app",
        "checkout": str(dev.ROOT),
    }
    with mock.patch.object(dev, "proc_identity", return_value=None), mock.patch.object(
        dev, "owned_group_members", return_value=[99]
    ), mock.patch.object(dev.os, "killpg") as killpg:
        with pytest.raises(dev.LifecycleError, match="leader identity is unavailable"):
            dev.stop_process(record)
    killpg.assert_not_called()


def test_partial_development_ledger_is_not_a_healthy_preview():
    processes = {"backend": {"port": dev.PORTS["backend"]}}
    with mock.patch.object(dev, "process_health", return_value="healthy"):
        assert not dev.dev_processes_healthy(processes)


@pytest.mark.parametrize("interrupt", [False, True])
def test_dev_up_refreshes_only_the_backend_after_postgres_target_changes(monkeypatch, interrupt):
    monkeypatch.delenv("KS_RAG_PREVIEW_SCOPE", raising=False)
    old_backend = {"name": "backend", "postgres_target": ["old-container", "172.20.0.2"]}
    frontend = {"name": "frontend", "port": 5173, "pgid": 50}
    new_backend = {"name": "backend", "postgres_target": ["new-container", "172.20.0.3"]}
    data = {"processes": {"backend": old_backend, "frontend": frontend}, "origin": "http://preview:5173"}
    target = ("new-container", "172.20.0.3")
    stop = mock.Mock()
    start = mock.Mock(return_value=new_backend)
    monkeypatch.setattr(dev, "read_ledger", lambda: data)
    monkeypatch.setattr(dev, "dev_processes_healthy", lambda _: True)
    monkeypatch.setattr(dev, "compose_snapshot", lambda _: [])
    monkeypatch.setattr(dev, "project_health", lambda *_: (True, []))
    monkeypatch.setattr(dev, "managed_postgres", lambda _: target)
    for name in ("write_ledger", "check_port", "wait_api_health", "dev_status"):
        monkeypatch.setattr(dev, name, mock.Mock())
    monkeypatch.setattr(dev, "reconcile_process_identity", lambda _: True)
    monkeypatch.setattr(dev, "git_commit", lambda: "baseline")
    monkeypatch.setattr(dev, "stop_process", stop)
    monkeypatch.setattr(dev, "start_backend", start)

    if interrupt:
        dev.wait_api_health.side_effect = KeyboardInterrupt
        with pytest.raises(KeyboardInterrupt):
            dev.dev_up(Namespace(with_valkey=False))
        assert stop.call_args_list == [mock.call(old_backend), mock.call(new_backend)]
        assert data["processes"] == {"frontend": frontend}
        stop.reset_mock()
        start.reset_mock()
        dev.wait_api_health.side_effect = None
        monkeypatch.setattr(dev, "dev_processes_healthy", lambda _: False)
        monkeypatch.setattr(dev, "process_health", lambda _: "process up, endpoint unhealthy")
        monkeypatch.setattr(dev, "identity_matches", lambda _: True)
        monkeypatch.setattr(dev, "owned_group_members", lambda _: [50, 51])
        monkeypatch.setattr(dev, "run", lambda *args, **kwargs: mock.Mock(
            returncode=0, stdout='LISTEN 0 128 0.0.0.0:5173 0.0.0.0:* users:(("node",pid=51,fd=8))\n',
        ))
        frontend_response = mock.MagicMock()
        frontend_response.__enter__.return_value.status = 200
        frontend_response.__enter__.return_value.headers.get_content_type.return_value = "text/html"
        request = mock.Mock(return_value=frontend_response)
        monkeypatch.setattr(dev.urllib.request, "urlopen", request)
        dev.dev_up(Namespace(with_valkey=False))
        request.assert_called_once_with("http://127.0.0.1:5173/", timeout=2)
        stop.assert_not_called()
        assert data["processes"] == {"backend": new_backend, "frontend": frontend}
    else:
        dev.dev_up(Namespace(with_valkey=False))
        stop.assert_called_once_with(old_backend)
        assert data["processes"] == {"backend": new_backend, "frontend": frontend}

    start.assert_called_once_with("backend", target)


@pytest.mark.parametrize("swapped_after_probe", [False, True])
def test_frontend_recovery_rejects_a_foreign_listener(monkeypatch, swapped_after_probe):
    monkeypatch.setattr(dev, "identity_matches", lambda _: True)
    monkeypatch.setattr(dev, "owned_group_members", lambda _: [50, 51])
    pids = iter([51, 77] if swapped_after_probe else [77])
    monkeypatch.setattr(dev, "run", lambda *args, **kwargs: mock.Mock(
        returncode=0, stdout=f'LISTEN 0 128 0.0.0.0:5173 0.0.0.0:* users:(("node",pid={next(pids)},fd=8))\n',
    ))
    response = mock.MagicMock()
    response.__enter__.return_value.status = 200
    response.__enter__.return_value.headers.get_content_type.return_value = "text/html"
    request = mock.Mock(return_value=response)
    monkeypatch.setattr(dev.urllib.request, "urlopen", request)
    assert not dev.frontend_is_live({"port": 5173, "pgid": 50})
    assert request.call_count == int(swapped_after_probe)


@pytest.mark.parametrize("controlled_exit", [False, True])
def test_test_runner_retains_the_slot_while_its_runner_is_live(tmp_path, monkeypatch, controlled_exit):
    runtime = tmp_path / "runtime"
    lock = runtime / "lifecycle.lock"
    started = tmp_path / "started"
    release = tmp_path / "release"
    terminating = tmp_path / "terminating"
    monkeypatch.setattr(dev, "RUNTIME", runtime)
    monkeypatch.setattr(dev, "LOCK_PATH", lock)
    runner = """
import signal, sys, time
from pathlib import Path
started, release, terminating = map(Path, sys.argv[1:])
signal.signal(signal.SIGTERM, lambda *_: terminating.touch())
started.touch()
deadline = time.monotonic() + 8
while not release.exists() and time.monotonic() < deadline:
    time.sleep(0.01)
"""
    launcher = """
import os, signal, sys
from pathlib import Path
from scripts import dev
dev.RUNTIME = Path(sys.argv[1])
dev.LOCK_PATH = dev.RUNTIME / "lifecycle.lock"
def stop(*_):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, stop)
try:
    with dev.lifecycle_lock() as fd:
        dev.run_test_command([sys.executable, "-c", *sys.argv[2:]], dict(os.environ), fd)
except KeyboardInterrupt:
    pass
"""
    process = subprocess.Popen(
        [sys.executable, "-c", launcher, str(runtime), runner, str(started), str(release), str(terminating)],
        cwd=dev.ROOT,
    )
    try:
        deadline = time.monotonic() + 3
        while not started.exists():
            assert time.monotonic() < deadline
            time.sleep(0.01)
        if controlled_exit:
            process.terminate()
            deadline = time.monotonic() + 3
            while not terminating.exists():
                assert time.monotonic() < deadline
                time.sleep(0.01)
            time.sleep(0.15)
            assert process.poll() is None
        else:
            process.kill()
            process.wait(timeout=2)
        with pytest.raises(dev.LifecycleError, match="another lifecycle command"):
            with dev.lifecycle_lock():
                pytest.fail("the live runner lost ownership of the slot")
    finally:
        release.touch()
        if process.poll() is None:
            process.wait(timeout=2)
    deadline = time.monotonic() + 3
    while True:
        try:
            with dev.lifecycle_lock():
                break
        except dev.LifecycleError:
            assert time.monotonic() < deadline
            time.sleep(0.01)


def test_ledger_from_another_checkout_is_rejected():
    with tempfile.TemporaryDirectory() as temp_dir:
        ledger_path = Path(temp_dir) / "ownership.json"
        ledger_path.write_text('{"version":1,"checkout":"/other/checkout"}', encoding="utf-8")
        with mock.patch.object(dev, "LEDGER", ledger_path):
            with pytest.raises(dev.LifecycleError, match="different checkout"):
                dev.read_ledger()


def test_compose_projects_are_separate_and_test_overlay_is_explicit():
    assert dev.compose(dev.DEV_PROJECT) == [
        "docker", "compose", "--env-file", str(dev.RUNTIME / "ks-rag-dev-db.env"), "-p", "ks-rag-dev", "-f", "compose.yaml"
    ]


def test_compose_snapshot_preserves_commas_inside_compose_file_label():
    labels = {
        "com.docker.compose.project": "ks-rag-test",
        "com.docker.compose.project.config_files": "/repo/compose.yaml,/repo/compose.test.yaml",
    }
    ps_rows = '{"ID":"container-id","Names":"ks-rag-test-postgres-1","Labels":"short-labels"}\n'
    inspected = f'{json.dumps("container-id")} {json.dumps(labels)}\n'
    with mock.patch.object(
        dev,
        "run",
        side_effect=[mock.Mock(returncode=0, stdout=ps_rows), mock.Mock(returncode=0, stdout=inspected)],
    ):
        rows = dev.compose_snapshot(dev.TEST_PROJECT)
    assert rows[0]["Labels"] == labels
    assert dev.compose(dev.TEST_PROJECT) == [
        "docker", "compose", "--env-file", str(dev.RUNTIME / "ks-rag-test-db.env"), "-p", "ks-rag-test",
        "-f", "compose.yaml", "-f", "compose.test.yaml"
    ]


def test_development_shutdown_preserves_volumes():
    data = {"version": 1, "checkout": str(dev.ROOT), "processes": {}, "projects": {}}
    with mock.patch.object(dev, "read_ledger", return_value=data), mock.patch.object(
        dev, "compose_snapshot", return_value=[]
    ), mock.patch.object(dev, "validate_project_ownership"), mock.patch.object(
        dev, "run", return_value=mock.Mock(returncode=0)
    ) as run, mock.patch.object(dev, "write_ledger") as write_ledger:
        dev.dev_down(None)
    command = run.call_args.args[0]
    assert command[-1] == "down"
    assert "-v" not in command and "--volumes" not in command
    write_ledger.assert_called_once_with(data)


def test_shutdown_retains_ledger_and_services_if_owned_port_does_not_release():
    process = {"pid": 42, "pgid": 42, "port": 5173}
    data = {"version": 1, "checkout": str(dev.ROOT), "processes": {"frontend": process}, "projects": {}}
    with mock.patch.object(dev, "read_ledger", return_value=data), mock.patch.object(
        dev, "compose_snapshot", return_value=[]
    ), mock.patch.object(dev, "validate_project_ownership"), mock.patch.object(
        dev, "stop_process"
    ), mock.patch.object(dev, "check_port", side_effect=dev.LifecycleError("still listening")), mock.patch.object(
        dev, "run"
    ) as run:
        with pytest.raises(dev.LifecycleError, match="still listening"):
            dev.dev_down(None)
    assert data["processes"]["frontend"] is process
    run.assert_not_called()


def test_test_slot_uses_test_vite_mode_and_drops_inherited_secrets():
    with mock.patch.dict("os.environ", {"RAG_CHAT_API_KEY": "must-not-pass", "VITE_SECRET": "must-not-pass",
                                        "KS_RAG_PREVIEW_SCOPE": "trusted-lan"}), mock.patch.object(
        dev, "check_ports"
    ), mock.patch.object(dev, "start_process", side_effect=[{"pid": 1}, {"pid": 2}]) as start, mock.patch.object(
        dev, "wait_api_health"
    ), mock.patch.object(dev, "reconcile_process_identity", return_value=True), mock.patch.object(
        dev, "managed_postgres", return_value=("test-postgres", "172.20.0.2")
    ) as postgres:
        dev.start_app_processes(test=True)
    postgres.assert_called_once_with(dev.TEST_PROJECT)
    _, api_command, api_env, _ = start.call_args_list[0].args
    _, web_command, web_env, _ = start.call_args_list[1].args
    assert "8081" in api_command and "5174" in web_command
    assert "dev:test" in web_command and "5174" in web_command
    assert api_env["RAG_TEST_MODE"] == "1"
    assert api_env["RAG_POSTGRES_HOST"] == "172.20.0.2" and "RAG_POSTGRES_HOST" not in web_env
    assert "RAG_CHAT_API_KEY" not in api_env and "VITE_SECRET" not in web_env


def test_postgres_upgrade_targets_only_the_verified_development_service(monkeypatch):
    monkeypatch.setenv("RAG_TEST_MODE", "1")
    monkeypatch.setenv("RAG_POSTGRES_HOST", "192.0.2.1")
    monkeypatch.setenv("POSTGRES_PASSWORD", "synthetic-foreign-password")
    with mock.patch.object(dev, "managed_postgres", return_value=("dev-postgres", "172.20.0.2")) as target:
        with mock.patch.object(dev, "run") as run, mock.patch.object(dev, "read_ledger", return_value={}):
            dev.db_upgrade(Namespace(r1_preview_cutover=False))
    target.assert_called_once_with(dev.DEV_PROJECT)
    command, = run.call_args.args
    environment = run.call_args.kwargs["env"]
    assert command == ["uv", "run", "--locked", "python", "-m", "backend.app.migrate", "--managed-preview"]
    assert environment["RAG_TEST_MODE"] == "0" and environment["RAG_POSTGRES_HOST"] == "172.20.0.2"
    assert "POSTGRES_PASSWORD" not in environment


def test_owned_process_group_stops_gracefully():
    process = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)"], cwd=dev.ROOT, start_new_session=True
    )
    try:
        identity = None
        for _ in range(50):
            identity = dev.proc_identity(process.pid)
            if identity:
                break
            time.sleep(0.01)
        assert identity is not None
        identity["checkout"] = str(dev.ROOT)
        dev.stop_process(identity, timeout=1)
        process.wait(timeout=2)
        assert dev.proc_identity(process.pid) is None
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=2)


def test_group_scan_ignores_exited_members_but_rejects_an_unverified_live_member(tmp_path, monkeypatch):
    child = tmp_path / "42"
    child.mkdir()
    monkeypatch.setattr(dev, "Path", lambda path: tmp_path if path == "/proc" else Path(path))
    (child / "stat").write_text("42 (child) Z 1 40 40", encoding="utf-8")
    assert dev.owned_group_members(40) == []
    (child / "stat").write_text("42 (child) S 1 40 40", encoding="utf-8")
    assert dev.owned_group_members(40) is None


def test_service_credentials_are_project_isolated_stable_and_private(tmp_path, monkeypatch):
    runtime = tmp_path / ".runtime"
    monkeypatch.setattr(dev, "RUNTIME", runtime)
    monkeypatch.setattr(dev, "run", lambda *args, **kwargs: mock.Mock(returncode=0, stdout=""))
    dev_file = dev.ensure_service_env(dev.DEV_PROJECT)
    test_file = dev.ensure_service_env(dev.TEST_PROJECT)
    dev_values = dict(line.split("=", 1) for line in dev_file.read_text(encoding="utf-8").splitlines())
    test_values = dict(line.split("=", 1) for line in test_file.read_text(encoding="utf-8").splitlines())
    repeated = dev.ensure_service_env(dev.DEV_PROJECT).read_text(encoding="utf-8")
    assert dev_values["POSTGRES_DB"] == "rag"
    assert test_values["POSTGRES_DB"] == "rag_test"
    assert dev_values["POSTGRES_PASSWORD"] != test_values["POSTGRES_PASSWORD"]
    assert dev_values["ARCADEDB_ROOT_PASSWORD"] != test_values["ARCADEDB_ROOT_PASSWORD"]
    assert repeated == dev_file.read_text(encoding="utf-8")
    assert dev_file.stat().st_mode & 0o077 == 0
    assert test_file.stat().st_mode & 0o077 == 0
    assert runtime.stat().st_mode & 0o077 == 0


def test_missing_credentials_never_regenerate_for_retained_data(tmp_path, monkeypatch):
    monkeypatch.setattr(dev, "RUNTIME", tmp_path)
    monkeypatch.setattr(dev, "run", lambda *args, **kwargs: mock.Mock(returncode=0, stdout="ks-rag-test-pgdata\n"))
    with pytest.raises(dev.LifecycleError, match="recover the paired credentials"):
        dev.ensure_service_env(dev.TEST_PROJECT)
    assert not (tmp_path / "ks-rag-test-db.env").exists()


def test_interrupt_before_process_is_recorded_terminates_the_spawned_child(tmp_path, monkeypatch):
    monkeypatch.setattr(dev, "RUNTIME", tmp_path)
    spawn = subprocess.Popen
    children = []

    def track_child(*args, **kwargs):
        child = spawn(*args, **kwargs)
        children.append(child)
        return child

    monkeypatch.setattr(dev.subprocess, "Popen", track_child)
    with mock.patch.object(dev, "proc_identity", side_effect=KeyboardInterrupt):
        with pytest.raises(KeyboardInterrupt):
            dev.start_process("backend", [sys.executable, "-c", "import time; time.sleep(20)"], {}, dev.ROOT)
    assert len(children) == 1
    assert children[0].returncode is not None


@pytest.mark.parametrize("wrong", ["mount", "network", "volume"])
def test_postgres_target_rejects_mismatched_runtime_attachments(wrong):
    row = {"ID": "test-postgres", "State": "running", "Labels": {"com.docker.compose.service": "postgres"}}
    project = dev.TEST_PROJECT
    network_name = f"{project}_default"
    network = {network_name: {"NetworkID": "expected-id", "IPAddress": "172.20.0.2"}}
    mount = {
        "Type": "volume", "Name": f"{dev.DEV_PROJECT if wrong == 'mount' else project}-pgdata",
        "Destination": "/var/lib/postgresql", "RW": True,
    }
    labels = {"com.docker.compose.project": project, "com.docker.compose.network": "default"}
    volume_labels = {
        "com.docker.compose.project": dev.DEV_PROJECT if wrong == "volume" else project,
        "com.docker.compose.volume": "pgdata",
    }
    network_id = "wrong-id" if wrong == "network" else "expected-id"
    with mock.patch.object(dev, "compose_snapshot", return_value=[row]), mock.patch.object(
        dev, "validate_project_ownership"
    ), mock.patch.object(dev, "run", side_effect=[
        mock.Mock(returncode=0, stdout=f"{json.dumps(network)} {json.dumps([mount])}"),
        mock.Mock(returncode=0, stdout=f"local local null {json.dumps(volume_labels)}"),
        mock.Mock(returncode=0, stdout=f"{network_id} {network_name} true {json.dumps(labels)}"),
    ]):
        with pytest.raises(dev.LifecycleError, match="could not verify PostgreSQL volume|network and data mount"):
            dev.managed_postgres(project)


def test_process_identity_reconciliation_requires_same_pid_group_and_start():
    record = {
        "pid": 42,
        "pgid": 42,
        "start_ticks": 100,
        "cwd": str(dev.ROOT),
        "command": "uv run uvicorn",
        "checkout": str(dev.ROOT),
        "name": "backend",
        "launch": ["uv", "run", "uvicorn", "app.main:app"],
    }
    current = {
        "pid": 42,
        "pgid": 42,
        "start_ticks": 100,
        "cwd": str(dev.ROOT / "backend"),
        "command": "uv run uvicorn app.main:app",
    }
    with mock.patch.object(dev, "proc_identity", return_value=current):
        assert dev.reconcile_process_identity(record)
    assert record["cwd"] == current["cwd"]
    assert record["command"] == current["command"]


def test_owned_process_group_shutdown_stops_all_descendants(tmp_path):
    pid_file = tmp_path / "child.pid"
    child_code = "import subprocess,time; child=subprocess.Popen(['sleep','30']); open(%r,'w').write(str(child.pid)); time.sleep(30)" % str(pid_file)
    process = subprocess.Popen([sys.executable, "-c", child_code], cwd=dev.ROOT, start_new_session=True)
    try:
        for _ in range(100):
            if pid_file.exists():
                break
            time.sleep(0.01)
        assert pid_file.exists()
        child_pid = int(pid_file.read_text(encoding="utf-8"))
        identity = dev.proc_identity(process.pid)
        assert identity is not None
        identity["checkout"] = str(dev.ROOT)
        dev.stop_process(identity, timeout=1)
        process.wait(timeout=2)
        assert dev.proc_identity(child_pid) is None
    finally:
        if process.poll() is None:
            current = dev.proc_identity(process.pid)
            if current and current["pgid"] == process.pid:
                __import__("os").killpg(process.pid, __import__("signal").SIGKILL)
            process.wait(timeout=2)


def test_api_health_rejects_vite_html_fallback():
    response = mock.MagicMock()
    response.status = 200
    response.headers = {"Content-Type": "text/html"}
    response.read.return_value = b"<!doctype html>"
    with mock.patch.object(dev.urllib.request, "urlopen") as urlopen:
        urlopen.return_value.__enter__.return_value = response
        assert not dev.api_health_ok(5173)


def test_local_preview_scope_never_reuses_previous_lan_preview(monkeypatch):
    monkeypatch.setenv("KS_RAG_PREVIEW_SCOPE", "local")
    monkeypatch.setattr(dev, "read_ledger", lambda: {"processes": {"frontend": {}}})
    with pytest.raises(dev.LifecycleError, match="scope differs"):
        dev.dev_up(Namespace(with_valkey=False))


@pytest.mark.parametrize("address,expected", [("127.0.0.1", True), ("0.0.0.0", False)])
def test_local_preview_requires_an_owned_loopback_listener(monkeypatch, address, expected):
    monkeypatch.setattr(dev, "owned_group_members", lambda _: [51])
    monkeypatch.setattr(dev, "run", lambda *a, **k: mock.Mock(
        returncode=0, stdout=f'LISTEN 0 128 {address}:5173 0.0.0.0:* users:(("node",pid=51,fd=8))\n',
    ))
    assert dev.owns_frontend_listener({"pgid": 50, "port": 5173}, host="127.0.0.1") is expected


def test_preview_scope_rejects_typo(monkeypatch):
    monkeypatch.setenv("KS_RAG_PREVIEW_SCOPE", "locl")
    with pytest.raises(dev.LifecycleError, match="must be local or trusted-lan"):
        dev.frontend_host()


def test_compose_uses_physical_pwd(monkeypatch):
    monkeypatch.setenv("PWD", "/logical/alias")
    with mock.patch.object(dev.subprocess, "run") as subprocess_run:
        dev.run(["docker", "compose", "ps"])
    assert subprocess_run.call_args.kwargs["env"]["PWD"] == str(dev.ROOT)


def test_compose_ownership_accepts_only_exact_files_in_same_checkout(tmp_path, monkeypatch):
    checkout = tmp_path / "real,checkout"
    checkout.mkdir()
    alias = tmp_path / "symlink"
    alias.symlink_to(checkout, target_is_directory=True)
    foreign = tmp_path / "foreign"
    foreign.mkdir()
    monkeypatch.setattr(dev, "ROOT", checkout)
    project = dev.TEST_PROJECT

    def validate(working_dir, files):
        dev.validate_project_ownership(project, [{"Labels": {
            "com.docker.compose.project": project,
            "com.docker.compose.project.working_dir": str(working_dir),
            "com.docker.compose.project.config_files": ",".join(map(str, files)),
        }}])

    validate(checkout, [checkout / "compose.yaml", checkout / "compose.test.yaml"])
    for folder, paths in (
        (foreign, [foreign / "compose.yaml", foreign / "compose.test.yaml"]),
        (alias, [alias / "compose.yaml", alias / "compose.test.yaml"]),
        (alias, [checkout / "compose.yaml", checkout / "compose.test.yaml"]),
        (checkout, [alias / "compose.yaml", alias / "compose.test.yaml"]),
        (checkout, [checkout / "compose.test.yaml", checkout / "compose.yaml"]),
        (checkout, [checkout / "compose.yaml", foreign / "compose.test.yaml"]),
    ):
        with pytest.raises(dev.LifecycleError, match="labels do not prove ownership"):
            validate(folder, paths)


@pytest.mark.parametrize("action", [dev.dev_down, dev.dev_logs])
def test_retargeted_compose_alias_cannot_authorize_operations_from_another_checkout(tmp_path, monkeypatch, action):
    owner, foreign = tmp_path / "checkout-a", tmp_path / "checkout-b"
    owner.mkdir()
    foreign.mkdir()
    (owner / "compose.yaml").touch()
    (foreign / "compose.yaml").touch()
    alias = tmp_path / "entry-point"
    alias.symlink_to(owner, target_is_directory=True)
    project = dev.DEV_PROJECT
    rows = [{"Labels": {
        "com.docker.compose.project": project,
        "com.docker.compose.project.working_dir": str(alias),
        "com.docker.compose.project.config_files": str(alias / "compose.yaml"),
    }}]
    alias.unlink()
    alias.symlink_to(foreign, target_is_directory=True)
    monkeypatch.setattr(dev, "ROOT", foreign)
    monkeypatch.setattr(dev, "read_ledger", lambda: {"processes": {}, "projects": {}})
    monkeypatch.setattr(dev, "compose_snapshot", lambda _: rows)
    commands = mock.Mock()
    monkeypatch.setattr(dev, "run", commands)
    monkeypatch.setattr(dev, "write_ledger", mock.Mock())
    with pytest.raises(dev.LifecycleError, match="labels do not prove ownership"):
        action(Namespace(follow=True, tail=20))
    commands.assert_not_called()


def test_quarantine_wins_over_opt_in_and_reconciles_an_enabled_backend(monkeypatch):
    monkeypatch.setenv('KS_RAG_ENABLE_MANAGED_IDENTITY', '1')
    monkeypatch.setenv('RAG_IDENTITY_QUARANTINE', '1')
    monkeypatch.delenv('KS_RAG_PREVIEW_SCOPE', raising=False)
    target = ('same-container', '172.20.0.2')
    enabled_backend = {'name': 'backend', 'postgres_target': list(target), 'identity_origin': 'http://preview:5173'}
    quarantined_backend = {'name': 'backend', 'postgres_target': list(target), 'identity_origin': None}
    frontend = {'name': 'frontend', 'port': 5173, 'pgid': 50}
    data = {'processes': {'backend': enabled_backend, 'frontend': frontend}, 'origin': 'http://preview:5173'}
    monkeypatch.setattr(dev, 'read_ledger', lambda: data)
    monkeypatch.setattr(dev, 'dev_processes_healthy', lambda _: True)
    monkeypatch.setattr(dev, 'compose_snapshot', lambda _: [])
    monkeypatch.setattr(dev, 'project_health', lambda *_: (True, []))
    monkeypatch.setattr(dev, 'managed_postgres', mock.Mock(return_value=target))
    for name in ('write_ledger', 'check_port', 'wait_api_health', 'dev_status', 'stop_process'):
        monkeypatch.setattr(dev, name, mock.Mock())
    monkeypatch.setattr(dev, 'reconcile_process_identity', lambda _: True)
    monkeypatch.setattr(dev, 'git_commit', lambda: 'baseline')
    monkeypatch.setattr(dev, 'start_backend', mock.Mock(return_value=quarantined_backend))
    assert dev.identity_environment(False) == {}
    with pytest.raises(dev.LifecycleError, match='quarantined'):
        dev.identity_operator(Namespace(operation_action='arm'))
    dev.managed_postgres.assert_not_called()
    dev.dev_up(Namespace(with_valkey=False))
    dev.stop_process.assert_called_once_with(enabled_backend)
    dev.start_backend.assert_called_once_with('backend', target)
    assert data['processes'] == {'backend': quarantined_backend, 'frontend': frontend}


def test_local_repair_refuses_before_target_access_if_live_identity_is_enabled(monkeypatch):
    monkeypatch.setenv('KS_RAG_ENABLE_MANAGED_IDENTITY', '1')
    monkeypatch.delenv('RAG_IDENTITY_QUARANTINE', raising=False)
    monkeypatch.setenv('KS_RAG_PREVIEW_SCOPE', 'local')
    monkeypatch.setattr(dev, 'read_ledger', lambda: {
        'processes': {'backend': {'identity_origin': 'http://127.0.0.1:5173'}},
    })
    monkeypatch.setattr(dev, 'managed_postgres', mock.Mock())
    with pytest.raises(dev.LifecycleError, match='stopped or identity disabled'):
        dev.identity_operator(Namespace(operation_action='repair-admin'))
    dev.managed_postgres.assert_not_called()


def test_preview_provider_custody_is_backend_only_and_explicit(monkeypatch, tmp_path):
    runtime = tmp_path / 'runtime'
    runtime.mkdir()
    root = tmp_path / 'checkout'
    root.mkdir()
    key = tmp_path / 'synthetic-key'
    key.write_bytes(bytes(32))
    key.chmod(0o600)
    monkeypatch.setattr(dev, 'RUNTIME', runtime)
    monkeypatch.setattr(dev, 'ROOT', root)
    monkeypatch.setattr(dev, 'identity_environment', lambda test: {'RAG_IDENTITY_ORIGIN': 'synthetic'})
    launch = mock.Mock(side_effect=lambda *args: {})
    monkeypatch.setattr(dev, 'start_process', launch)
    assert dev.preview_custody_environment() == {}
    config = runtime / 'preview-provider-custody.json'
    key_id = 'e535aba6-d679-4910-a46f-cc4ea56753e0'
    config.write_text(json.dumps({'key_id': key_id, 'key_file': str(key)}))
    config.chmod(0o600)
    desired = dev.preview_custody_environment()
    assert desired['KS_RAG_CREDENTIAL_ACTIVE_KEY'] == key_id
    assert json.loads(desired['KS_RAG_CREDENTIAL_KEY_FILES']) == {key_id: str(key)}
    target = ('container', '172.20.0.3')
    assert dev.start_backend('backend', target)['preview_custody'] == desired
    assert desired.items() <= launch.call_args.args[2].items()
    assert '--reload' in launch.call_args.args[1]
    dev.start_backend('backend', target, serving_probe=(runtime, 'a' * 64))
    assert '--reload' not in launch.call_args.args[1]
    assert launch.call_args.args[2]['RAG_R1_SERVING_CHECK'] == str(runtime)
    assert 'preview_custody' not in dev.start_backend('test_backend', target)
    assert not set(desired).intersection(launch.call_args.args[2])
    assert not set(desired).intersection(dev.app_environment(False))
    key.chmod(0o644)
    with pytest.raises(dev.LifecycleError, match='key file is invalid'):
        dev.preview_custody_environment()



def test_preview_backend_stop_fences_only_verified_backend(monkeypatch):
    target = ("dev-postgres", "172.20.0.2")
    origin = "http://192.0.2.11:5173"
    backend = {"name": "backend", "port": 8080, "pgid": 42, "postgres_target": list(target), "identity_origin": origin}
    frontend = {"name": "frontend", "port": 5173}
    data = {"origin": origin, "processes": {"frontend": frontend, "backend": backend}, "projects": {"keep": object()}}
    persisted, stop, port = mock.Mock(), mock.Mock(), mock.Mock()
    for key, value in dict(read_ledger=lambda: data, managed_postgres=lambda _: target, frontend_is_live=lambda _: True,
                           owns_frontend_listener=lambda record, **_: record is backend, identity_matches=lambda _: True,
                           write_ledger=persisted, stop_process=stop, check_port=port, session_quiescent=lambda _: True,
                           identity_environment=lambda _: {"RAG_IDENTITY_ORIGIN": origin},
                           preview_custody_environment=lambda: {}).items():
        monkeypatch.setattr(dev, key, value)
    proof = mock.Mock(side_effect=dev.LifecycleError("missing fingerprint"))
    monkeypatch.setattr(dev, "r1_fingerprint", proof)
    with pytest.raises(dev.LifecycleError, match="missing fingerprint"):
        dev.backend_stop(Namespace())
    stop.assert_not_called()
    assert data["processes"] == {"backend": backend, "frontend": frontend}
    proof.side_effect = None
    proof.return_value = "a" * 64
    dev.backend_stop(Namespace())
    stop.assert_called_once_with(backend)
    port.assert_called_once_with(8080, "127.0.0.1")
    persisted.assert_called_once_with(data)
    assert data["processes"] == {"frontend": frontend} and set(data["projects"]) == {"keep"}
    assert data["backend_maintenance"] == {"identity_origin": origin, "postgres_target": list(target),
                                           "preview_custody": {}, "stage": "stopped"}


def test_preview_upgrade_requires_fence_and_passes_local_fingerprint(monkeypatch, tmp_path):
    target = ("dev-postgres", "172.20.0.2")
    origin = "http://192.0.2.11:5173"
    data = {"origin": origin, "processes": {"frontend": {"pid": 1}}}
    run, port = mock.Mock(), mock.Mock()
    for key, value in dict(RUNTIME=tmp_path, read_ledger=lambda: data, managed_postgres=lambda _: target,
                           frontend_is_live=lambda _: True, check_port=port, run=run, write_ledger=mock.Mock()).items():
        monkeypatch.setattr(dev, key, value)
    args = Namespace(r1_preview_cutover=True)
    with pytest.raises(dev.LifecycleError, match="not stopped"):
        dev.db_upgrade(args)
    maintenance = {"postgres_target": list(target), "identity_origin": origin, "stage": "stopped"}
    data["backend_maintenance"] = maintenance
    with pytest.raises(dev.LifecycleError, match="not accessible"):
        dev.db_upgrade(args)
    with pytest.raises(dev.LifecycleError, match="requires --r1-preview-cutover"):
        dev.db_upgrade(Namespace(r1_preview_cutover=False))
    run.assert_not_called()
    fingerprint = tmp_path / "s04-r0-live-inventory.fingerprint"
    fingerprint.write_text("a" * 64)
    fingerprint.chmod(0o644)
    with pytest.raises(dev.LifecycleError, match="invalid frozen preview inventory file"):
        dev.db_upgrade(args)
    fingerprint.chmod(0o600)
    dev.db_upgrade(args)
    command, = run.call_args.args
    assert command == ["uv", "run", "--locked", "python", "-m", "backend.app.migrate", "--managed-preview", "--r1-preview-cutover"]
    assert run.call_args.kwargs["env"]["RAG_R1_PREVIEW_FINGERPRINT"] == "a" * 64
    assert run.call_args.kwargs["env"]["RAG_POSTGRES_HOST"] == target[1]

    assert maintenance["stage"] == "migrated"


@pytest.mark.parametrize("verified,pid,start_recorded", [(True, 123, True), (False, 123, False), (True, 789, False)])
def test_preview_restart_requires_serving_check_and_worker_ownership(tmp_path, monkeypatch, verified, pid, start_recorded):
    origin, target = "http://192.0.2.11:5173", ("dev-postgres", "172.20.0.2")
    maintenance = {"identity_origin": origin, "stage": "live-verified", "preview_custody": {}}
    data = {"backend_maintenance": maintenance, "processes": {"frontend": {}}}
    backend = {"pgid": 88}
    stop, persist = mock.Mock(), mock.Mock()

    def launch(name, database, *, serving_probe):
        assert (name, database) == ("backend", target)
        directory, fingerprint = serving_probe
        assert fingerprint == "a" * 64
        result = {"pid": pid, "routes": [{"result": "verified"}] * 6, "verified": verified}
        (directory / "result.json").write_text(json.dumps(result))
        return backend

    from io import BytesIO
    class Ready(BytesIO):
        status = 200

    for name, value in dict(RUNTIME=tmp_path, read_ledger=lambda: data, managed_postgres=lambda _: target,
                           maintenance_backend=lambda *args: maintenance, preview_custody_environment=lambda: {},
                           identity_environment=lambda _: {"RAG_IDENTITY_ORIGIN": origin},
                           r1_fingerprint=lambda: "a" * 64, start_backend=launch, wait_api_health=lambda *a, **k: None,
                           reconcile_process_identity=lambda _: True, owns_frontend_listener=lambda *a, **k: True,
                           owned_group_members=lambda _: [123], stop_process=stop, write_ledger=persist,
                           git_commit=lambda: "fixture").items():
        monkeypatch.setattr(dev, name, value)
    monkeypatch.setattr(dev.urllib.request, "urlopen", lambda *a, **kw: Ready(b'{"status":"ready"}'))
    if start_recorded:
        dev.backend_start(Namespace())
        assert data["processes"]["backend"] is backend and "backend_maintenance" not in data
        persist.assert_called_once()
        stop.assert_not_called()
    else:
        with pytest.raises(dev.LifecycleError):
            dev.backend_start(Namespace())
        assert "backend" not in data["processes"] and data["backend_maintenance"] is maintenance
        persist.assert_not_called()
        stop.assert_called_once_with(backend)


def test_owned_shutdown_waits_for_exiting_group_without_a_second_signal(monkeypatch):
    record = {"name": "backend", "pid": 42, "pgid": 42, "checkout": str(dev.ROOT)}
    monkeypatch.setattr(dev, "proc_identity", lambda _: record)
    monkeypatch.setattr(dev, "identity_matches", lambda _: True)
    signal = mock.Mock()
    monkeypatch.setattr(dev.os, "killpg", signal)
    monkeypatch.setattr(dev, "owned_group_members", mock.Mock(side_effect=[None, []]))
    dev.stop_process(record, timeout=1)
    signal.assert_called_once_with(42, dev.signal.SIGTERM)


@pytest.mark.parametrize("quiescent,port_busy,fenced", [(True, False, True), (False, False, False), (True, True, False)])
def test_resume_backend_stop_only_adopts_proven_quiescence(monkeypatch, quiescent, port_busy, fenced):
    target = ("dev-postgres", "172.20.0.2")
    origin = "http://192.0.2.11:5173"
    backend = {"name": "backend", "port": 8080, "pid": 42, "pgid": 42,
               "checkout": str(dev.ROOT), "postgres_target": list(target), "identity_origin": origin}
    data = {"origin": origin, "processes": {"frontend": {"pid": 41}, "backend": backend}}
    port = mock.Mock(side_effect=dev.LifecycleError("port busy") if port_busy else None)
    write, stop, session = mock.Mock(), mock.Mock(), mock.Mock(return_value=quiescent)
    for key, value in dict(read_ledger=lambda: data, managed_postgres=lambda _: target,
                           frontend_is_live=lambda _: True, identity_matches=lambda _: False,
                           reconcile_process_identity=lambda _: False, proc_identity=lambda _: None,
                           session_quiescent=session, r1_fingerprint=lambda: 'a' * 64,
                           write_ledger=write, stop_process=stop, check_port=port,
                           identity_environment=lambda _: {"RAG_IDENTITY_ORIGIN": origin},
                           preview_custody_environment=lambda: {}).items():
        monkeypatch.setattr(dev, key, value)
    if fenced:
        dev.backend_stop(Namespace())
        assert data["backend_maintenance"]["stage"] == "stopped"
        write.assert_called_once_with(data)
    else:
        with pytest.raises(dev.LifecycleError):
            dev.backend_stop(Namespace())
        assert data["processes"]["backend"] is backend and "backend_maintenance" not in data
        write.assert_not_called()
    stop.assert_not_called()
    session.assert_called_once_with(42)


@pytest.mark.parametrize("stat,expected", [
    (b"42 (child) Z 1 43 40", True),
    (b"42 (child) S 1 43 40", False),
    (b"42 (child) S 1 40 41", False),
    (b"42 (child) S 1 41 41", True),
    (b"42 (child) S 1", False),
    (None, False),
])
def test_session_quiescence_checks_every_process_group_and_unreadable_entries(tmp_path, monkeypatch, stat, expected):
    child = tmp_path / "42"
    child.mkdir()
    monkeypatch.setattr(dev, "Path", lambda path: tmp_path if path == "/proc" else Path(path))
    if stat is None:
        (child / "stat").mkdir()  # Unreadable as a process stat file.
    else:
        (child / "stat").write_bytes(stat)
    assert dev.session_quiescent(40) is expected
