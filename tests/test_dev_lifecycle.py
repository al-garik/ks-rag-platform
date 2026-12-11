import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest import mock

import pytest


MODULE_PATH = Path(__file__).resolve().parents[1] / "scripts" / "dev.py"
SPEC = importlib.util.spec_from_file_location("dev_lifecycle", MODULE_PATH)
dev = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dev)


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
    inspected = json.dumps([{"Id": "container-id", "Config": {"Labels": labels}}])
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
    with mock.patch.dict("os.environ", {"RAG_CHAT_API_KEY": "must-not-pass", "VITE_SECRET": "must-not-pass"}), mock.patch.object(
        dev, "check_ports"
    ), mock.patch.object(dev, "start_process", side_effect=[{"pid": 1}, {"pid": 2}]) as start, mock.patch.object(
        dev, "wait_api_health"
    ), mock.patch.object(dev, "reconcile_process_identity", return_value=True):
        dev.start_app_processes(test=True)
    _, api_command, api_env, _ = start.call_args_list[0].args
    _, web_command, web_env, _ = start.call_args_list[1].args
    assert "8081" in api_command and "5174" in web_command
    assert "dev:test" in web_command and "5174" in web_command
    assert api_env["RAG_TEST_MODE"] == "1"
    assert "RAG_CHAT_API_KEY" not in api_env and "VITE_SECRET" not in web_env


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


def test_service_credentials_are_project_isolated_stable_and_private(tmp_path, monkeypatch):
    runtime = tmp_path / ".runtime"
    monkeypatch.setattr(dev, "RUNTIME", runtime)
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
